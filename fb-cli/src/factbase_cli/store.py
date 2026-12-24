import hashlib
import json
import os
import re
import sqlite3
import subprocess
import tempfile
from contextlib import closing, contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple, NotRequired, TypedDict
from uuid import uuid4

from .application import Application
from .reasoning import ontology
from .records import dump, instant, require

SCHEMA = """
create table revisions(seq integer primary key, id text not null, rev integer not null, at text not null, payload text not null, path text, unique(id,rev));
create view entities as
select id, rev, seq, path, json_extract(payload,'$.name') as name,
       json_extract(payload,'$.type') as type, json_extract(payload,'$.type_rev') as type_rev,
       json_extract(payload,'$.value_type') as value_type, json_extract(payload,'$.format') as format,
       json_extract(payload,'$.sha256') as sha256, json_extract(payload,'$.deleted') as deleted
from revisions as r where rev=(select max(rev) from revisions where id=r.id);
create index revision_time on revisions(at);
create index document_paths on revisions(path,seq) where path is not null;
create trigger immutable before update on revisions begin select raise(abort,'immutable'); end;
create trigger permanent before delete on revisions begin select raise(abort,'immutable'); end;
create table snapshots(name text primary key, cutoff integer not null);
create table commits(token text primary key);
pragma user_version=5;
"""
ID = r"[\w:-]+"


def content(path):
    require(not path.is_symlink(), "symlink rejected")
    return path.read_bytes().decode() if path.exists() else None


def replace(path, before, after):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = None
    try:
        if after is not None:
            with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
                temp = Path(f.name)
                f.write(after.encode())
                f.flush()
                os.fsync(f.fileno())
            if before is not None:
                temp.chmod(path.stat().st_mode & 0o777)
        require(content(path) == before, f"concurrent edit: {path}")
        if after is None:
            path.unlink()
        else:
            assert temp is not None
            if before is None:
                os.link(temp, path)
            else:
                os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def markdown(row):
    return row["header"] + row["body"]


class Node(TypedDict):
    components: NotRequired[dict]
    reason: NotRequired[str | None]
    name: str
    type: str
    type_rev: int
    parents: dict
    sha256: str | None
    format: str | None
    value_type: str
    id: str
    data: dict
    path: str | None
    header: str
    meta: dict
    body: str | None
    deleted: bool


class Revision(Node):
    rev: int
    seq: int
    at: str
    actor: str


class Planned(NamedTuple):
    """A write the Store has accepted; `Store.commit` performs it."""

    item: Node
    old: dict
    rev: int
    external: str | None
    implicit: "Planned | None" = None


class Store:
    RUNTIME_DIRS = ("templates/input", "templates/output", "templates/context")
    safe: bool = False
    app: Application
    handlers: dict
    operations: dict
    reason: str | None
    connector_registry: object
    policy_hooks: object

    def __init__(self, root, actor):
        self.root = Path(root).resolve()
        self.folder = self.root / ".factbase"
        self.actor = actor
        self.file = self.folder / "facts.sqlite"

    def initialize(self):
        self.folder.mkdir(parents=True, exist_ok=True)
        for relative in self.RUNTIME_DIRS:
            (self.folder / relative).mkdir(parents=True, exist_ok=True)
        new = not self.file.exists()
        with closing(sqlite3.connect(self.file)) as db:
            if new:
                db.executescript(SCHEMA)
            from .persistence.index import create

            create(db)
        return str(self.folder)

    def record_event(self, operation, **fields):
        event = {
            "at": datetime.now(UTC).isoformat(timespec="microseconds"),
            "operation": operation,
            **fields,
        }
        try:
            with (self.folder / "activity.jsonl").open(
                "a", encoding="utf-8"
            ) as stream:
                stream.write(dump(event) + "\n")
        except OSError:
            return False
        return True

    def initialize_git(self, folder):
        result = {
            "requested": True,
            "initialized": False,
        }
        try:
            completed = subprocess.run(
                ["git", "init"],
                cwd=self.root,
                capture_output=True,
                check=False,
                text=True,
            )
        except OSError as exc:
            result.update(error=str(exc))
        else:
            result.update(
                initialized=completed.returncode == 0,
                returncode=completed.returncode,
            )
            if completed.stdout.strip():
                result["stdout"] = completed.stdout.strip()
            if completed.stderr.strip():
                result["stderr"] = completed.stderr.strip()
            if completed.returncode:
                result["error"] = "git init failed"
        self.record_event("git-init", **result)
        return {"folder": folder, "git": result}

    def local(self, name):
        p = Path(name)
        require(
            not p.is_absolute()
            and p.parts
            and ".factbase" not in p.parts
            and ".git" not in p.parts
            and ".." not in p.parts,
            "unsafe path",
        )
        path = self.root / p
        require(path.resolve() == path, "unsafe symlink")
        return path

    def source_path(self, file):
        path = Path(file).resolve()
        return (
            path.relative_to(self.root).as_posix()
            if path.is_relative_to(self.root)
            else str(path)
        )

    def asset(self, name):
        path = Path(name)
        if path.is_absolute():
            require(
                path.resolve() == path and not path.is_relative_to(self.root),
                "unsafe source",
            )
            return path
        return self.local(name)

    def stage(self, name, before, after):
        require(name not in self.changes, "duplicate destination")
        require(content(self.local(name)) == before, "changed or occupied: " + name)
        if before != after:
            self.changes[name] = [before, after]
        else:
            self.unchanged[name] = before

    def reconcile(self):
        journal = self.folder / "pending.json"
        if not journal.exists():
            return
        token, changes = json.loads(content(journal))
        done = self.db.execute(
            "select 1 from commits where token=?", (token,)
        ).fetchone()
        for name, (a, b) in changes.items():
            require(name.endswith(".md"), "invalid journal path")
            expected, target = (a, b) if done else (b, a)
            path = self.local(name)
            if content(path) != target:
                replace(path, expected, target)
        journal.unlink()

    @contextmanager
    def session(self, write, as_of=None):
        self.historical = as_of is not None
        self.snapshot_versions = None
        require(
            self.file.is_file() and self.file.resolve() == self.file, "invalid project"
        )
        with closing(
            sqlite3.connect(self.file.as_uri() + "?mode=rw", uri=True, timeout=30)
        ) as db:
            self.db = db
            self.catalog_state = None
            self.changes = {}
            self.unchanged = {}
            db.execute("pragma trusted_schema=off")
            require(
                db.execute("pragma user_version").fetchone() == (5,), "invalid schema"
            )
            if not write:
                db.execute("pragma query_only=on")
            db.execute("begin immediate" if write else "begin")
            journal = self.folder / "pending.json"
            if write:
                self.reconcile()
            elif journal.exists():
                # Reads never repair files; a committed view can still serve history.
                pending = content(journal)
                token, _ = json.loads(pending) if pending else (None, None)
                require(
                    token is None
                    or db.execute(
                        "select 1 from commits where token=?", (token,)
                    ).fetchone(),
                    "interrupted write; retry a write first",
                )
            cutoff = db.execute(
                "select coalesce(max(seq),0) from revisions"
            ).fetchone()[0]
            if as_of is not None:
                snap = db.execute(
                    "select cutoff from snapshots where name=?", (as_of,)
                ).fetchone()
                if (
                    snap
                    and db.execute(
                        "select 1 from sqlite_master where type='table' and name='snapshot_components'"
                    ).fetchone()
                ):
                    manifest = db.execute(
                        "select versions from snapshot_components where name=?",
                        (as_of,),
                    ).fetchone()
                    if manifest:
                        self.snapshot_versions = json.loads(manifest[0])
                cutoff = (
                    snap[0]
                    if snap
                    else db.execute(
                        "select coalesce(max(seq),0) from revisions where at<=?",
                        (instant(as_of),),
                    ).fetchone()[0]
                )
            self.cutoff = cutoff
            self.rows = {}
            self.pending = {}
            self.log = {}
            self.timestamp = datetime.now(UTC).isoformat(timespec="microseconds")
            for seq, key, payload in db.execute(
                "select seq,id,payload from revisions where seq<=? order by seq",
                (cutoff,),
            ):
                row = json.loads(payload)
                row["seq"] = seq
                self.rows[key] = row
                self.log.setdefault(key, []).append(row)
            if write:
                self.baseline = {key: row["rev"] for key, row in self.rows.items()}
            yield self
            if not write:
                return
            try:
                if self.changes:
                    token = uuid4().hex
                    db.execute("insert into commits values(?)", (token,))
                    replace(journal, None, dump([token, self.changes]))
                    for name, (before, after) in self.changes.items():
                        replace(self.local(name), before, after)
                for name, expected in self.unchanged.items():
                    require(
                        content(self.local(name)) == expected,
                        "concurrent edit: " + name,
                    )
                db.commit()
            finally:
                if self.changes:
                    db.rollback()
                    db.execute("begin immediate")
                    self.reconcile()

    def get(self, key, rev=None, deleted=False) -> Revision:
        if key.startswith("auto:"):
            from .reasoning.graph import automatic

            return automatic(self, key, rev)
        row = self.rows.get(key)
        if row is None:
            raise ValueError("missing: " + key)
        if rev is not None:
            require(
                type(rev) is int and 1 <= rev <= row["rev"], "missing revision: " + key
            )
            row = self.log[key][rev - 1]
        require(deleted or not row["deleted"], "deleted: " + key)
        return row

    def history(self, key):
        if not key.startswith("auto:"):
            return self.log[key][: self.rows[key]["rev"]]
        owner = key[5:].rpartition(":")[0]
        require(owner in self.rows, "missing: " + key)
        result = []
        for row in self.history(owner):
            if not row["deleted"]:
                try:
                    result.append(self.get(key, row["rev"]))
                except ValueError as exc:
                    if str(exc) != "missing: " + key:
                        raise
        require(result, "missing: " + key)
        return result

    def versions(self, row=None):
        if not self.historical:
            return None
        if self.snapshot_versions is not None:
            return self.snapshot_versions
        if row is None:
            row = max(self.rows.values(), key=lambda r: r["seq"], default={})
        return row.get("components", {})

    def freeze(self, row):
        """Limit resolution, including aliases, to the revision boundary."""
        self.historical = True
        self.snapshot_versions = row.get("components", {})
        self.cutoff = row["seq"]
        self.rows = {
            key: next(r for r in reversed(history) if r["seq"] <= self.cutoff)
            for key, history in self.log.items()
            if history[0]["seq"] <= self.cutoff
        }

    def bind(self, key, fields, rev):
        kind = fields.get("type", fields.get("kind", "entity"))
        require(
            isinstance(kind, str)
            and re.fullmatch(ID, kind)
            and not kind.startswith("auto:"),
            "invalid type",
        )
        if key == kind == "type":
            return kind, rev + 1
        if "_ends" in fields and self.rows.get(kind, {}).get("type") == "predicate":
            return kind, self.get(kind)["rev"]
        if kind == key or kind in self.rows and self.rows[kind]["type"] != "type":
            require("type" not in fields, "expected type: " + kind)
            kind = "type:" + kind
        if kind not in self.rows:
            # An implicit type is planned with the write that goes on, together
            # with the root type: neither may share this object's ID.
            require(key not in (kind, "type"), f"reserved ID: {key}")
            return kind, None
        rule = self.get(kind)
        require(rule["type"] == "type", "expected type: " + kind)
        return kind, rule["rev"]

    def owner(self, path):
        """The ID holding a path in this transaction: planned and not yet
        committed first, then the rows this session holds."""
        return next((k for k, p in self.pending.items() if p == path), None) or next(
            (k for k, r in self.rows.items() if r["path"] == path and not r["deleted"]),
            None,
        )

    def resource(self, row):
        if row["body"] is not None:
            return markdown(row).encode()

        def locations():
            yield row["path"]
            for (path,) in self.db.execute(
                "select distinct path from revisions where id=? and path<>?",
                (row["id"], row["path"]),
            ):
                yield path

        for name in locations():
            candidate = self.asset(name)
            if candidate.is_file():
                raw = candidate.read_bytes()
                if hashlib.sha256(raw).hexdigest() == row["sha256"]:
                    return raw
        raise ValueError(f"resource revision unavailable: {row['id']}#{row['rev']}")

    def plan(
        self,
        key,
        data,
        body=None,
        path=None,
        deleted=False,
        expected=None,
        external=None,
        header="",
        meta=None,
        resource=None,
        binding=None,
        *,
        defer=(),
    ):
        """Check a write against the rows this session holds and build its revision.
        `defer` names fields a caller supplies after planning and holds the row to."""
        require(isinstance(key, str) and re.fullmatch(ID, key), "invalid object ID")
        require(isinstance(data, dict), "expected object data")
        require(not key.startswith("auto:"), "automatic relations are read-only")
        old = self.rows.get(key, {})
        require(
            not old or ("_ends" in old["data"]) == ("_ends" in data),
            "object kind conflict",
        )
        rev = old.get("rev", 0)
        if expected is None:
            # Unpinned writes compare against the revisions locked by BEGIN IMMEDIATE.
            expected = self.baseline.get(key, 0)
        require(type(expected) is int and expected == rev, "revision conflict")
        fields = (meta or {}) | data
        require(
            not old
            or (old["type"] == "type")
            == (fields.get("type", fields.get("kind")) == "type"),
            "type identity conflict",
        )
        if (
            external is not None
            and old
            and all(
                old[k] == v
                for k, v in {
                    "path": path,
                    "data": data,
                    "body": body,
                    "header": header,
                }.items()
            )
        ):
            binding = old
        if binding:
            kind, pin, parents = (
                binding["type"],
                binding["type_rev"],
                binding["parents"],
            )
        else:
            kind, pin = self.bind(key, fields, rev)
            parents = {}
            if kind == "type":
                bases = fields.get("extends", [])
                require(isinstance(bases, list), "invalid extends")
                for base in bases:
                    parent = self.get(base)
                    require(parent["type"] == "type", "invalid parent")
                    parents[base] = parent["rev"]
        digest = None
        fmt = data.get("content_format")
        if body is not None:
            digest = hashlib.sha256((header + body).encode()).hexdigest()
            fmt = "markdown"
        elif path:
            require(resource, "expected resource metadata")
            digest, fmt = resource["sha256"], resource["format"]
        value_type = data.get(
            "value_type",
            "text"
            if body is not None
            else "bytes"
            if path
            else "decimal"
            if "expression" in data
            else "record",
        )
        item = Node(
            name=next(
                (
                    value
                    for value in (data.get("title"), fields.get("name"))
                    if isinstance(value, str) and value.strip()
                ),
                key,
            ),
            type=kind,
            type_rev=pin,
            parents=parents,
            sha256=digest,
            format=fmt,
            value_type=value_type,
            id=key,
            data=data,
            body=body,
            path=path,
            deleted=deleted,
            header=header,
            meta=meta or {},
        )
        if path and not deleted:
            require(self.owner(path) in (None, key), "path already registered")
        if path and body is not None:
            require(
                isinstance(body, str)
                and path.endswith(".md")
                and str(Path(path)) == path,
                "invalid Markdown",
            )
        if not deleted:
            ontology.check(self, item, defer)
        # The claim is recorded last, so a plan that fails holds no path.
        implicit = (
            self.plan(
                kind,
                {
                    "kind": "type",
                    "title": kind.removeprefix("type:"),
                    "implicit": True,
                },
            )
            if pin is None
            else None
        )
        if path and not deleted:
            self.pending[key] = path
        return Planned(item, old, rev, external, implicit)

    def commit(self, planned):
        """Perform a planned write, creating its implicit type first when it is new."""
        item, old, rev, external, implicit = planned
        key, path, deleted, body = item["id"], item["path"], item["deleted"], item["body"]
        self.pending.pop(key, None)
        # A nested write may have revised this object since it was planned.
        require(self.rows.get(key, {}).get("rev", 0) == rev, "revision conflict")
        prev = None if old.get("deleted") else old.get("path")
        dest = None if deleted else path
        if (
            external is None
            and prev
            and old["body"] is not None
            and old["data"].get("kind") != "okf"
            and prev != dest
        ):
            self.stage(prev, markdown(old), None)
        if dest and (body is None or item["data"].get("kind") == "okf"):
            require(
                self.asset(dest).is_file()
                and hashlib.sha256(self.asset(dest).read_bytes()).hexdigest()
                == item["sha256"],
                "resource revision unavailable: " + key,
            )
        elif dest and body is not None:
            if external is None:
                before = markdown(old) if prev == dest else None
            else:
                before = external
            self.stage(dest, before, markdown(item))
        if old and all(dump(old[k]) == dump(v) for k, v in item.items()):
            return old
        if item["type_rev"] is None:
            # A type a nested write created since planning is reused, and the row
            # is held to that definition; its relations were settled by `plan`.
            created = self.rows.get(item["type"])
            require(
                created is None or created["type"] == "type",
                "expected type: " + item["type"],
            )
            item["type_rev"] = self.commit(implicit)["rev"] if created is None else created["rev"]
            if created is not None:
                ontology.hold(self, item)
        if not deleted:
            from copy import deepcopy

            data, kind, fields = item["data"], item["type"], item["meta"] | item["data"]
            codec = self.app.entries["codec"].get(item["value_type"])
            if codec and hasattr(codec.fn, "validate"):
                codec.fn.validate(deepcopy(data.get("value")))
            rule = self.app.entries["type"].get(kind)
            if rule:
                rule.fn(deepcopy(fields))
            for validator in self.app.entries["validator"].values():
                validator.fn(kind, deepcopy(fields))
        at = self.timestamp
        item["components"] = self.app.versions()
        item["reason"] = self.reason
        item = {**item, "rev": rev + 1, "at": at, "actor": self.actor}
        cursor = self.db.execute(
            "insert into revisions(id,rev,at,payload,path) values(?,?,?,?,?)",
            (key, rev + 1, at, dump(item), path),
        )
        item["seq"] = cursor.lastrowid
        self.rows[key] = item
        self.log.setdefault(key, []).append(item)
        return item

    def append(
        self,
        key,
        data,
        body=None,
        path=None,
        deleted=False,
        expected=None,
        external=None,
        header="",
        meta=None,
        resource=None,
        binding=None,
    ):
        """Plan a write and perform it."""
        return self.commit(
            self.plan(
                key,
                data,
                body,
                path,
                deleted,
                expected,
                external,
                header,
                meta,
                resource,
                binding,
            )
        )
