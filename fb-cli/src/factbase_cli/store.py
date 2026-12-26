import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unicodedata
from collections.abc import Callable
from contextlib import closing, contextmanager, suppress
from copy import copy, deepcopy
from datetime import UTC, datetime
from graphlib import TopologicalSorter
from itertools import chain
from pathlib import Path
from typing import NamedTuple, NotRequired, TypedDict
from uuid import uuid4

from rdflib import Graph

from .application import Application
from .persistence import index, references, triples
from .reasoning import ontology
from .records import dump, instant, integer_in, is_id, require
from .skill import local_only
from .vocabulary import Vocabulary

SCHEMA_VERSION = 10
SCHEMA = (
    index.SCHEMA
    + triples.SCHEMA
    + references.SCHEMA
    + """
create table project(base text primary key);
insert into project values('https://factbase.local/project/' || lower(hex(randomblob(16))) || '/');
create table namespaces(prefix text primary key, namespace text unique);
create table revisions(seq integer primary key, id text not null, rev integer not null, at text not null, payload text not null, path text, unique(id,rev));
create view entities as
select id, rev, seq, path, json_extract(payload,'$.rdfs:label') as name,
       json_extract(payload,'$.rdf:type') as type, json_extract(payload,'$.type_rev') as type_rev,
       json_extract(payload,'$.value_type') as value_type, json_extract(payload,'$.format') as format,
       json_extract(payload,'$.sha256') as sha256, json_extract(payload,'$.deleted') as deleted
from revisions as r where seq in (select seq from nodes);
create index revision_time on revisions(at);
create index document_paths on revisions(path,seq) where path is not null;
create trigger immutable before update on revisions begin select raise(abort,'immutable'); end;
create trigger permanent before delete on revisions begin select raise(abort,'immutable'); end;
create table snapshots(name text primary key, cutoff integer not null);
create table commits(token text primary key);
"""
)


def _existing(path):
    while not path.exists():
        path = path.parent
    return path


def _disk_path(path):
    """Use the filesystem's spelling, including existing parents of a new file."""
    if sys.platform not in ("darwin", "linux"):
        return path
    existing = _existing(path)
    fd = os.open(existing, os.O_EVTONLY if sys.platform == "darwin" else os.O_PATH)
    try:
        if sys.platform == "darwin":
            import fcntl

            name = os.fsdecode(fcntl.fcntl(fd, fcntl.F_GETPATH, bytes(1024)).split(b"\0", 1)[0])
        else:
            try:
                name = os.readlink(f"/proc/self/fd/{fd}")
            except FileNotFoundError:  # Linux without procfs
                return path
        return Path(name) / path.relative_to(existing)
    finally:
        os.close(fd)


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
            if before is None:
                os.link(temp, path)
            else:
                os.replace(temp, path)
    finally:
        if temp:
            temp.unlink(missing_ok=True)


def markdown(row):
    return row["header"] + row["body"]


Node = TypedDict("Node", {
    "components": NotRequired[dict],
    "reason": NotRequired[str | None],
    "rdfs:label": str,
    "rdf:type": str,
    "type_rev": int,
    "parents": dict,
    "sha256": str | None,
    "format": str | None,
    "value_type": str,
    "id": str,
    "data": dict,
    "path": str | None,
    "header": str,
    "meta": dict,
    "body": str | None,
    "deleted": bool,
})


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
    external: bytes | None
    implicit: "Planned | None" = None
    handler: Callable | None = None


class Store:
    RUNTIME_DIRS = ("templates/output", "templates/context")
    safe: bool = False
    app: Application
    handlers: dict
    operations: dict
    reason: str | None
    policy_hooks: object
    embedding_provider = None

    def __init__(self, root, actor):
        self.root = Path(root).resolve()
        self.folder = self.root / ".factbase"
        self.actor = actor
        self.file = self.folder / "facts.sqlite"

    def _check_schema(self):
        # Even a regular read-only connection can create WAL side files.
        with closing(sqlite3.connect(self.file.as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
            version = db.execute("pragma user_version").fetchone()[0]
            require(
                version == SCHEMA_VERSION,
                f"unsupported project schema {version}; this Factbase reads {SCHEMA_VERSION}."
                " Preserve the database and migrate the project with scripts/migrate_references.py",
            )

    def initialize(self):
        require(self.file.resolve() == self.file, "unsafe project database")
        if not self.file.exists():
            self.folder.mkdir(parents=True, exist_ok=True)
            with closing(sqlite3.connect(self.file)) as db:
                db.executescript(f"begin immediate;{SCHEMA}pragma user_version={SCHEMA_VERSION};")
                index.create(db)
                db.commit()
        for relative in self.RUNTIME_DIRS:
            (self.folder / relative).mkdir(parents=True, exist_ok=True)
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

    def initialize_git(self):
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
        return result

    def fill(self, source):
        """Populate missing template paths without replacing project files or following links."""
        added = []
        for base, dirs, files in os.walk(source):
            base = Path(base)
            target = self.root / base.relative_to(source)
            if target.is_symlink() or target.exists() and not target.is_dir():
                dirs.clear()
                continue
            target.mkdir(exist_ok=True)
            dirs[:] = [name for name in dirs if not local_only(base / name)]
            for name in files:
                path = base / name
                dest = target / name
                if local_only(path) or os.path.lexists(dest):
                    continue
                temp = target / f".{uuid4().hex}.tmp"
                out = temp.open("xb")
                try:
                    with out, path.open("rb") as src:
                        shutil.copyfileobj(src, out)
                    with suppress(FileExistsError):
                        os.link(temp, dest)
                        added.append(path.relative_to(source).as_posix())
                finally:
                    temp.unlink(missing_ok=True)
        return sorted(added)

    def local(self, name, *, directory=False, binding=False):
        p = Path(name)
        require(
            not p.is_absolute() and (p.parts or directory and name) and ".." not in p.parts,
            "unsafe path",
        )
        path = self.root / p
        resolved = path.resolve()
        require(resolved == path, "unsafe symlink")
        if binding:
            require(str(p) == name, "invalid resource path")
            p = Path(*_disk_path(resolved).parts[len(self.root.parts) :])
        require(".factbase" not in p.parts and ".git" not in p.parts, "unsafe path")
        return self.root / p

    def registration_paths(self, name, recursive):
        excluded = {".factbase", ".git", ".venv", "venv", "__pycache__", ".tox", ".pytest_cache", ".mypy_cache", ".ruff_cache", "node_modules"}
        path = self.local(name, directory=True, binding=True)
        require(not excluded.intersection(path.relative_to(self.root).parts), "unsafe path")
        if path.is_file():
            return [path], False
        require(path.is_dir(), "missing file or directory: " + name)
        require(recursive, "directory registration requires --recursive")

        def scan(folder):
            for child in sorted(folder.iterdir()):
                if child.name in excluded or child.is_symlink():
                    continue
                if child.is_dir():
                    yield from scan(child)
                elif child.suffix in (".md", ".py") and child.is_file():
                    yield child

        return scan(path), True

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

    def stage(self, name, before, after, *, owner=None):
        require(name not in self.changes, "duplicate destination")
        path = self.local(name, binding=owner is not None)
        if owner is not None:
            require(self.owner(path.relative_to(self.root).as_posix()) == owner, "path collision: " + name)
        require(content(path) == before, "changed or occupied: " + name)
        if before != after:
            self.unchanged.pop(name, None)
            self.changes[name] = [before, after]
        elif before is not None:
            self.unchanged[name] = before.encode()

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

    def _view(self, cutoff, historical):
        """Select heads and graph together, including when freezing a shallow copy."""
        self.cutoff = cutoff
        self.historical = historical
        self.rows = index.Heads(self.db, cutoff if historical else None)
        self.graph = Graph(store=triples.SQLite(self.db, self.terms, historical=historical), bind_namespaces="none")

    @contextmanager
    def session(self, write, as_of=None):
        require(not write or as_of is None, "historical transaction is read-only")
        self.snapshot_versions = None
        require(
            self.file.is_file() and self.file.resolve() == self.file, "invalid project"
        )
        self._check_schema()
        with closing(sqlite3.connect(self.file.as_uri() + ("?mode=rw" if write else "?mode=ro"), uri=True, timeout=30)) as db:
            self.db = db
            self.catalog_state = None
            self.to_embed = {}
            self.changes = {}
            self.unchanged = {}
            db.execute("pragma trusted_schema=off")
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
            self.terms = Vocabulary(self.root, db, write)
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
            self._view(cutoff, as_of is not None)
            self.pending = {}
            self.case_sensitive = {}
            self.written = {}
            self.timestamp = datetime.now(UTC).isoformat(timespec="microseconds")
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
                        self.local(name).read_bytes() == expected,
                        "concurrent edit: " + name,
                    )
                db.commit()
            finally:
                if self.changes:
                    db.rollback()
                    db.execute("begin immediate")
                    self.reconcile()

    def get(self, key, rev=None, deleted=False) -> Revision:
        if rev is None:
            row = self.rows.get(key)
            require(row is not None, "missing: " + key)
        else:
            require(integer_in(rev, 1), "missing revision: " + key)
            row = self.rows.pins.get((key, rev)) or self.rows.cache.get(key)
            if row is None or row["rev"] != rev:
                record = self.db.execute("select seq,payload from revisions where id=? and rev=?", (key, rev)).fetchone()
                require(record and (not self.historical or record[0] <= self.cutoff), "missing revision: " + key)
                self.rows.pins[key, rev] = row = index.revision(record)
        require(deleted or not row["deleted"], "deleted: " + key)
        return row

    def history(self, key):
        rows = self.db.execute(
            "select seq,payload from revisions where id=? and rev<=? order by rev",
            (key, self.get(key, deleted=True)["rev"]),
        )
        return list(map(index.revision, rows))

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
        self.snapshot_versions = row.get("components", {})
        self._view(row["seq"], historical=True)

    def bind(self, key, kind, rev):
        require(is_id(kind), "invalid type")
        if key == kind == "owl:Class":
            return rev + 1
        require(kind != key, "expected type: " + kind)
        rule = self.rows.get(kind)
        if rule is None:
            require(key != "owl:Class", f"reserved ID: {key}")
            return None
        require(not rule["deleted"], "deleted: " + kind)
        require(rule["rdf:type"] == "owl:Class", "expected type: " + kind)
        return rule["rev"]

    def _path_key(self, path):
        """Index equivalent spellings together, preserving the real path on the revision."""
        if sys.platform != "darwin":
            return os.path.normcase(path)
        folder = (self.root / path).parent
        if folder not in self.case_sensitive:
            # Darwin's _PC_CASE_SENSITIVE is not named in Python's pathconf_names.
            self.case_sensitive[folder] = os.pathconf(_existing(folder), 11)
        return path if self.case_sensitive[folder] else unicodedata.normalize("NFC", path.casefold())

    def owner(self, path):
        """A path claim lasts through planning, including nested writes."""
        key = self._path_key(path)
        if self.historical:
            owners = self.db.execute(
                """select id from revision_paths join revisions r using(seq) where path_key=? and seq<=?
                    and seq=(select max(seq) from revisions where id=r.id and seq<=?)
                    and not json_extract(payload,'$.deleted')""",
                (key, self.cutoff, self.cutoff),
            )
        else:
            if key in self.pending:
                return self.pending[key]
            owners = self.db.execute("select id from nodes where path=?", (key,))
        row = owners.fetchone()
        return row[0] if row else None

    def previous_owners(self, path):
        return [key for (key,) in self.db.execute(
            """select distinct id from revision_paths join revisions using(seq)
               where path_key=? and seq<=? limit 2""",
            (self._path_key(path), self.cutoff),
        )]

    def registrations(self, paths, rev, alias=None):
        """Resolve file paths and optional namespace aliases in the selected revisions."""
        if rev is None:
            ids = {key for path in set(paths) if (key := self.owner(path))}
        else:
            placeholders = ",".join("?" for _ in paths)
            ids = {
                key
                for (key,) in self.db.execute(
                    f"""select id from revision_paths join revisions using(seq) where path_key in ({placeholders}) and rev=? and seq<=?
                        and not json_extract(payload,'$.deleted')""",
                    (*(self._path_key(path) for path in paths), rev, self.cutoff),
                )
            }
        if ids or alias is None:
            return ids
        if rev is None and not self.historical:
            ids.update(key for (key,) in self.db.execute("select id from aliases where name=?", (alias,)))
            if alias in self.rows and not self.rows[alias]["deleted"]:
                ids.add(alias)
            return ids
        rows = (
            self.rows.values()
            if rev is None
            else map(
                index.revision,
                self.db.execute("select seq,payload from revisions where rev=? and seq<=?", (rev, self.cutoff)),
            )
        )
        return {row["id"] for row in rows if not row["deleted"] and (row["id"] == alias or alias in ontology.aliases(row))}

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

    def plan_batch(self, files):
        """Hold a batch to the definitions it supplies, independent of path order."""
        inputs = {}
        types = TopologicalSorter()
        for item in files:
            if item is None:
                continue
            key = item["key"]
            require(key not in inputs, "duplicate resource ID: " + key)
            inputs[key] = item
            fields = ontology.properties(item)
            if fields.get("rdf:type") == "owl:Class":
                parents = fields.get("rdfs:subClassOf", [])
                require(isinstance(parents, list), "invalid extends")
                types.add(key, *parents)
                if key != "owl:Class":
                    types.add(key, "owl:Class")

        # Plan definitions and the owner of the default type ID before dependants.
        # Hooks and nested calls still see only committed plans.
        preview = copy(self)
        preview.rows = copy(self.rows)
        preview.rows.cache = self.rows.cache.copy()
        implicit = {}
        plans = []
        for key in chain(types.static_order(), ("entity",)):
            if key in inputs:
                plan = preview.plan(**inputs.pop(key), implicit_types=implicit)
                plans.append(plan)
                preview.rows.cache[key] = plan.item | {"rev": plan.rev + 1}
        plans.extend(preview.plan(**item, implicit_types=implicit) for item in inputs.values())
        collisions = inputs.keys() & implicit.keys()
        if collisions:
            raise ValueError("reserved ID: " + min(collisions))
        return plans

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
        implicit_types=None,
        registration=False,
    ):
        """Settle the node and defer only the field produced by its file handler."""
        require(is_id(key), "invalid object ID")
        require(isinstance(data, dict), "expected object data")
        old = self.rows.get(key, {})
        rev = old.get("rev", 0)
        if expected is None:
            # An unpinned registration owns the version locked by BEGIN IMMEDIATE.
            require(key not in self.written, "revision conflict")
        else:
            require(type(expected) is int and expected == rev, "revision conflict")
        fields = (meta or {}) | data
        if "rdf:type" in fields:
            kind = fields["rdf:type"]
        elif data.get("kind") == "okf":
            kind = "okf"
        else:
            entity = self.rows.get("entity")
            kind = "type:entity" if key == "entity" or entity and entity["rdf:type"] != "owl:Class" else "entity"
        require(not old or (old["rdf:type"] == "owl:Class") == (kind == "owl:Class"), "type identity conflict")
        if external is not None and old and old["sha256"] == resource["sha256"] and old["rdf:type"] == kind:
            # Passing back the resolved ID must not change the stored override.
            if registration:
                if "rdf:type" in old["data"]:
                    data["rdf:type"] = kind
                else:
                    data.pop("rdf:type", None)
            if old["data"] == data:
                binding = old
        elif registration and kind == meta.get("rdf:type", "entity"):
            data.pop("rdf:type", None)
        if binding:
            kind, pin, parents = (
                binding["rdf:type"],
                binding["type_rev"],
                binding["parents"],
            )
        else:
            pin = self.bind(key, kind, rev)
            parents = {}
            if kind == "owl:Class":
                bases = fields.get("rdfs:subClassOf", [])
                require(isinstance(bases, list), "invalid extends")
                for base in bases:
                    parent = self.get(base)
                    require(parent["rdf:type"] == "owl:Class", "invalid parent")
                    parents[base] = parent["rev"]
        digest = None
        fmt = data.get("content_format")
        if resource:
            digest, fmt = resource["sha256"], resource["format"]
        elif body is not None:
            digest = hashlib.sha256((header + body).encode()).hexdigest()
            fmt = "markdown"
        value_type = data.get(
            "value_type",
            "text" if body is not None else "bytes" if path else "record",
        )
        if path and body is not None and external is None and not deleted:
            path = self.local(path, binding=True).relative_to(self.root).as_posix()
        label = fields.get("rdfs:label")
        item: Node = {
            "rdfs:label": label.strip() if isinstance(label, str) and label.strip() else key,
            "rdf:type": kind,
            "type_rev": pin,
            "parents": parents,
            "sha256": digest,
            "format": fmt,
            "value_type": value_type,
            "id": key,
            "data": data,
            "body": body,
            "path": path,
            "deleted": deleted,
            "header": header,
            "meta": meta or {},
        }
        if path and not deleted and external is None:
            require(self.owner(path) in (None, key), "path collision: " + path)
        if path and body is not None:
            require(isinstance(body, str) and path.endswith(".md"), "invalid Markdown")
        handler = self.handlers.get(fmt) if external is not None else None
        if not deleted:
            ontology.check(self, item, (ontology.PRODUCED,) if handler else ())
        # The claim is recorded last, so a plan that fails holds no path.
        implicit = None
        if pin is None:
            if implicit_types is None:
                implicit_types = {}
            if kind not in implicit_types:
                implicit_types[kind] = self.plan(
                    kind,
                    {"rdf:type": "owl:Class", "rdfs:label": kind, "implicit": True},
                    implicit_types=implicit_types,
                )
            implicit = implicit_types[kind]
        if path and not deleted:
            self.pending[self._path_key(path)] = key
        return Planned(item, old, rev, external, implicit, handler)

    def commit_batch(self, plans):
        """Bind dependent rows to the actual revisions of the preceding definitions."""
        unchanged = {}
        for registration in plans:
            # A definition can keep its old revision after extraction. Replace
            # only provisional pins, preserving older explicit bindings.
            item = registration.item
            kind = item["rdf:type"]
            if kind in unchanged and item["type_rev"] == unchanged[kind] + 1:
                item["type_rev"] = unchanged[kind]
            for parent, pin in item["parents"].items():
                if parent in unchanged and pin == unchanged[parent] + 1:
                    item["parents"][parent] = unchanged[parent]
            row = self.commit(registration)
            if kind == "owl:Class" and row is registration.old:
                unchanged[row["id"]] = row["rev"]
            yield row

    def commit(self, planned):
        """Perform a planned write, creating its implicit type first when it is new."""
        item, old, rev, external, implicit, handler = planned
        if handler:
            item["data"][ontology.PRODUCED] = handler(external)
            ontology.produced(self, item)
        key, path, deleted, body = item["id"], item["path"], item["deleted"], item["body"]
        path_key = self._path_key(path) if path else None
        self.pending.pop(path_key, None)
        # A nested write may have revised this object since it was planned.
        require(key not in self.written or self.written[key][1]["rev"] == rev, "revision conflict")
        prev = None if old.get("deleted") else old.get("path")
        dest = None if deleted else path
        if external is None and prev and old["body"] is not None and old["data"].get("kind") != "okf" and prev != dest:
            self.stage(prev, markdown(old), None, owner=key)
        if dest and external is not None:
            self.unchanged[dest] = external
        elif dest and (body is None or item["data"].get("kind") == "okf"):
            require(
                self.asset(dest).is_file() and hashlib.sha256(self.asset(dest).read_bytes()).hexdigest() == item["sha256"],
                "resource revision unavailable: " + key,
            )
        elif dest:
            self.stage(dest, markdown(old) if prev == dest else None, markdown(item))
        if old and all(dump(old[k]) == dump(v) for k, v in item.items()):
            return old
        if item["type_rev"] is None:
            # A nested write can replace the planned implicit type with a
            # definition containing actual requirements.
            created = self.rows.get(item["rdf:type"])
            require(
                created is None or created["rdf:type"] == "owl:Class" and not created["deleted"],
                "expected type: " + item["rdf:type"],
            )
            item["type_rev"] = self.commit(implicit)["rev"] if created is None else created["rev"]
            if created is not None and created["data"] is not implicit.item["data"]:
                ontology.hold(self, item)
        if not deleted:
            data, kind, fields = item["data"], item["rdf:type"], item["meta"] | item["data"]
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
        seq, payload = self.db.execute(
            "insert into revisions(id,rev,at,payload,path) values(?,?,?,?,?) returning seq,payload",
            (key, rev + 1, at, dump(item), path),
        ).fetchone()
        require(json.loads(payload) == item, "readback mismatch")
        item["seq"] = seq
        self.rows.project(item, path_key)
        references.project(self.db, item, path_key)
        self.written[key] = (self.written[key][0] if key in self.written else old, item)
        from .projections import catalog

        catalog.refresh(self, item, previous=old)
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
