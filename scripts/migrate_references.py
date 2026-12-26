"""Migrate a closed project into a new directory. The source remains untouched.

Usage: python scripts/migrate_references.py SOURCE DESTINATION
"""

import ast
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from factbase_cli.application import Application
from factbase_cli.integrations.okf import assignment, metadata, split
from factbase_cli.persistence import references
from factbase_cli.persistence.index import revision
from factbase_cli.projections import catalog
from factbase_cli.records import dump, require
from factbase_cli.store import Store

COPIED = ("snapshots", "snapshot_components", "commits")


def evidence(row):
    """Revision data as the current core stores it, and the references it carries.
    Only a citation node's stored evidence list and pinned source convert; a
    property named source on any other node stays."""
    data = dict(row["data"])
    where = f"{row['id']}#{row['rev']}"
    require("references" not in data, f"{where}: references is a stored field now; rename the property before migrating")
    refs = []
    if "evidence" in data:
        ids, pins = data.pop("evidence"), data.pop("evidence_revs", {})
        refs += [{"id": key, "rev": pins.get(key)} for key in ids]
    if data.get("kind") == "evidence":
        if "source" in data:
            refs.append({"id": data.pop("source"), "rev": data.pop("source_rev")})
        # The kind was the node's type unless it declared one.
        data.setdefault("type", data.pop("kind"))
    if refs:
        data["references"] = [{k: v for k, v in ref.items() if v is not None} for ref in refs]
    return data


KEYS = {"type": "rdf:type", "name": "rdfs:label", "description": "rdfs:comment", "extends": "rdfs:subClassOf", "references": "dcterms:references"}
TYPES = {"type": "owl:Class", "predicate": "owl:ObjectProperty"}


def fields(data, mapping):
    result = {}
    for name, value in data.items():
        target = mapping.get(name, name)
        require(target not in result, "conflicting keys: " + target)
        result[target] = TYPES.get(value, value) if name == "type" else value
    return result


def convert(row, version):
    data = evidence(row) if version == 8 else row["data"]
    mapping = KEYS.copy()
    if row["type"] == "predicate":
        mapping.update(domain="rdfs:domain", range="rdfs:range")
        data = {k: v for k, v in data.items() if k not in ("domain", "range") or v is not None}
    if data.get("kind") in TYPES:
        data.setdefault("type", data.pop("kind"))
    row["data"] = fields(data, mapping | {"title": "rdfs:label"})
    row["meta"] = fields(row["meta"], mapping)
    row["rdfs:label"] = row.pop("name")
    kind = row.pop("type")
    row["rdf:type"] = TYPES.get(kind, kind)
    if row["header"]:
        def rename(match):
            name, value = match.groups()
            if name == "type" and row["meta"].get("rdf:type") in TYPES.values():
                value = re.sub(r"\b(type|predicate)\b", lambda m: TYPES[m[0]], value, count=1)
            return mapping.get(name, name) + ":" + value
        row["header"] = re.sub(r"^([a-z_]+):(.*)$", rename, row["header"], flags=re.M)
        require(metadata(split(row["header"])[1]) == row["meta"], "unsupported header: " + row["id"])
    return row


def python_file(raw, kind):
    node = assignment(ast.parse(raw))
    require(node and isinstance(node.value, ast.Dict), "expected literal Python declaration")
    mapping = KEYS | ({"domain": "rdfs:domain", "range": "rdfs:range"} if kind == "owl:ObjectProperty" else {})
    lines = raw.splitlines(keepends=True)
    for name, value in reversed(list(zip(node.value.keys, node.value.values))):
        if name.value not in mapping:
            continue
        parts = [(name, mapping[name.value])]
        if name.value == "type" and value.value in TYPES:
            parts.append((value, TYPES[value.value]))
        for part, target in reversed(parts):
            line = lines[part.lineno - 1]
            lines[part.lineno - 1] = line[:part.col_offset] + repr(target).encode() + line[part.end_col_offset:]
    return b"".join(lines)


def migrate(source, destination):
    root, target = Path(source).resolve(), Path(destination).resolve()
    require(not target.is_relative_to(root) and not target.exists(), "expected a new destination outside the source")
    folder = root / ".factbase"
    require(not any((folder / name).exists() for name in ("pending.json", "facts.sqlite-journal", "facts.sqlite-wal")), "close all writers and finish interrupted writes first")
    shutil.copytree(root, target, symlinks=True)
    try:
        file = target / ".factbase" / "facts.sqlite"
        require(file.resolve() == file, "unsafe database path")
        old_file = file.with_name("migration-input.sqlite")
        require(not old_file.exists(), "migration input already exists")
        file.rename(old_file)
        with closing(sqlite3.connect(old_file.as_uri() + "?mode=ro", uri=True)) as old:
            report = rebuild(old, target)
        old_file.unlink()
        return report
    except BaseException:
        shutil.rmtree(target)
        raise


def rebuild(old, root):
    version = old.execute("pragma user_version").fetchone()[0]
    require(version in (8, 9), "expected schema 8 or 9")
    rows = [convert(revision(record), version) for record in old.execute("select seq,payload from revisions order by seq")]
    known = {(row["id"], row["rev"]) for row in rows}
    refs = [ref for row in rows for ref in row["data"].get("dcterms:references", [])]
    for ref in refs:
        require((ref["id"], ref.get("rev", 1)) in known, "missing reference target: " + ref["id"])
    store = Store(root, "migration")
    store.app = Application()
    store.initialize()
    with store.session(True):
        # Preserve historical mentions verbatim, including syntax absent from the current parser.
        tables = COPIED + (("body_references", "node_references") if version == 9 else ())
        for table in tables:
            definition = old.execute("select sql from sqlite_master where name=?", (table,)).fetchone()
            if definition:
                if not store.db.execute("select 1 from sqlite_master where name=?", (table,)).fetchone():
                    store.db.execute(definition[0])
                columns = list(old.execute(f"pragma table_info({table})"))
                store.db.executemany(f"insert into {table} values({','.join('?' for _ in columns)})", old.execute(f"select * from {table}"))
        for triple in old.execute("select subject,predicate,object from triples"):
            store.graph.add(store.terms.pattern(*(term.removeprefix("https://factbase.local/id/") for term in triple)))
        # Preserve every historical ID, including the old vocabulary nodes. New metaclasses precede every original snapshot.
        kinds = {row["rdf:type"] for row in rows}
        bootstrap = []
        for seq, kind in enumerate(TYPES.values(), -2):
            if kind in kinds and (kind, 1) not in known:
                item = store.plan(kind, {"rdf:type": "owl:Class", "implicit": True}).item
                item.update(type_rev=1, seq=seq, rev=1, actor=store.actor, at=rows[0]["at"], components={})
                bootstrap.append(item)
        heads = {row["id"]: row for row in rows}
        for row in heads.values():
            if row["deleted"] or not row["path"]:
                continue
            if row["body"] is None and row["data"].get("provider") != "python":
                continue
            path = store.local(row["path"])
            raw = path.read_bytes()
            require(hashlib.sha256(raw).hexdigest() == row["sha256"], "file drift: " + row["path"])
            if row["body"] is not None:
                raw = (row["header"] + row["body"]).encode()
            else:
                raw = python_file(raw, row["rdf:type"])
                row["sha256"] = hashlib.sha256(raw).hexdigest()
            path.write_bytes(raw)
        for row in bootstrap + rows:
            if row["body"] is not None:
                row["sha256"] = hashlib.sha256((row["header"] + row["body"]).encode()).hexdigest()
            store.db.execute("insert into revisions(seq,id,rev,at,payload,path) values(?,?,?,?,?,?)", (row["seq"], row["id"], row["rev"], row["at"], dump(row), row["path"]))
            path_key = store._path_key(row["path"]) if row["path"] else None
            if version == 9:
                store.db.execute("insert into revision_paths values(?,?)", (row["seq"], path_key))
            else:
                references.project(store.db, row, path_key)
            if row["seq"] < 0 or heads[row["id"]] is row:
                store.rows.project(row, path_key)
                catalog.refresh(store, row)
        return {"revisions": len(rows), "classes": len(bootstrap), "references": len(refs), "triples": len(store.graph)}


def main():
    if len(sys.argv) != 3:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        report = migrate(*sys.argv[1:])
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(dump({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
