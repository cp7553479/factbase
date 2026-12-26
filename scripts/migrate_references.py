"""Carry the evidence fields of a schema 8 project into whole-node references.

Usage: python scripts/migrate_references.py PROJECT_ROOT

Every revision is written to a new database with its sequence, revision,
timestamp, actor and file unchanged. A stored evidence list and the pinned
source of a citation node become whole-node references; the citation node
takes evidence as its type; every other property stays. Vectors of a revised payload are dropped and are embedded again by the
next index rebuild. A missing target, a field named references or an evidence
field of another shape stops the migration before anything is replaced. The
previous database stays beside the new one as facts.v8.sqlite until it is
deleted by hand.
"""

import json
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from factbase_cli.application import Application
from factbase_cli.persistence import index, references
from factbase_cli.persistence.index import revision
from factbase_cli.projections import catalog
from factbase_cli.records import dump, is_id, require
from factbase_cli.store import SCHEMA, SCHEMA_VERSION, Store

OLD_VERSION = 8
COPIED = ("triples", "snapshots", "snapshot_components", "commits", "catalog_chunks")


def convert(row):
    """Revision data as the current core stores it, and the references it carries.
    Only a citation node's stored evidence list and pinned source convert; a
    property named source on any other node stays."""
    data = dict(row["data"])
    where = f"{row['id']}#{row['rev']}"
    require("references" not in data, f"{where}: references is a stored field now; rename the property before migrating")
    refs = []
    if "evidence" in data:
        ids, pins = data.pop("evidence"), data.pop("evidence_revs", {})
        require(isinstance(ids, list) and all(is_id(key) for key in ids) and isinstance(pins, dict), f"{where}: evidence is not a stored reference list; rename the property before migrating")
        refs += [{"id": key, "rev": pins.get(key)} for key in ids]
    if data.get("kind") == "evidence":
        if "source" in data:
            refs.append({"id": data.pop("source"), "rev": data.pop("source_rev")})
        # The kind was the node's type unless it declared one.
        data.setdefault("type", data.pop("kind"))
    if refs:
        data["references"] = [{k: v for k, v in ref.items() if v is not None} for ref in refs]
    return data, refs


def migrate(root):
    folder = Path(root).resolve() / ".factbase"
    source, target, backup = (folder / name for name in ("facts.sqlite", "facts.sqlite.new", f"facts.v{OLD_VERSION}.sqlite"))
    side = [folder / name for name in ("pending.json", "facts.sqlite-journal", "facts.sqlite-wal")]
    require(source.is_file() and not target.exists() and not backup.exists(), f"expected only facts.sqlite in {folder}")
    require(not any(path.exists() for path in side), "close all writers and finish interrupted writes first")
    carried = 0
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as old, closing(sqlite3.connect(target)) as db:
            require(old.execute("pragma user_version").fetchone() == (OLD_VERSION,), f"expected project schema {OLD_VERSION}")
            db.executescript(f"begin immediate;{SCHEMA}pragma user_version={SCHEMA_VERSION};")
            index.create(db)
            db.commit()
            # Settle every revision before any row is projected.
            rows, converted, carried = [], [], 0
            for record in old.execute("select seq,payload from revisions order by seq"):
                row = revision(record)
                before, row["data"], refs = row["data"], *convert(row)
                carried += len(refs)
                if row["data"] != before:
                    converted.append(row["seq"])
                rows.append(row)
            known = {row["id"] for row in rows}
            revisions = {(row["id"], row["rev"]) for row in rows}
            for row in rows:
                for ref in row["data"].get("references", []):
                    require(ref["id"] in known and (ref.get("rev") is None or (ref["id"], ref["rev"]) in revisions), f"{row['id']}#{row['rev']}: missing reference target {ref['id']}#{ref.get('rev')}; restore it before migrating")
            # A table the core creates on first use keeps the definition it had.
            tables = {row[0]: row[1] for row in old.execute("select name, sql from sqlite_master where type='table'")}
            store = Store(root, "migration")
            store.app = Application()
            store.file = target
            with store.session(True):
                for table in COPIED:
                    if table in tables:
                        if not store.db.execute("select 1 from sqlite_master where name=?", (table,)).fetchone():
                            store.db.execute(tables[table])
                        columns = ",".join(row[1] for row in old.execute(f"pragma table_info({table})"))
                        # A vector belongs to the text of one revision. A converted payload embeds again.
                        where, args = (" where seq not in (select value from json_each(?))", (dump(converted),)) if table == "catalog_chunks" else ("", ())
                        store.db.executemany(
                            f"insert into {table}({columns}) values({','.join('?' for _ in columns.split(','))})",
                            old.execute(f"select {columns} from {table}{where}", args).fetchall(),
                        )
                heads = {}
                for row in rows:
                    store.db.execute(
                        "insert into revisions(seq,id,rev,at,payload,path) values(?,?,?,?,?,?)",
                        (row["seq"], row["id"], row["rev"], row["at"], dump(row), row["path"]),
                    )
                    path_key = store._path_key(row["path"]) if row["path"] else None
                    store.rows.project(row, path_key)
                    references.project(store.db, row, path_key)
                    catalog.refresh(store, row, previous=heads.get(row["id"]))
                    heads[row["id"]] = row
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    os.link(source, backup)
    os.replace(target, source)
    return {"revisions": len(rows), "references": carried, "previous": str(backup)}


def main():
    if len(sys.argv) != 2:
        print(__doc__.strip(), file=sys.stderr)
        return 2
    try:
        report = migrate(sys.argv[1])
    except (ValueError, OSError, sqlite3.Error) as exc:
        print(dump({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
