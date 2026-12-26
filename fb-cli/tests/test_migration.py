"""A schema 8 project carries its evidence fields into whole-node references."""

import json
import sqlite3
from contextlib import closing
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import pytest
from factbase_cli import Factbase

ROOT = Path(__file__).resolve().parents[2]
SPEC = spec_from_file_location("migrate_references", ROOT / "scripts" / "migrate_references.py")
MIGRATION = module_from_spec(SPEC)
SPEC.loader.exec_module(MIGRATION)
COPIED = ("triples", "snapshots", "snapshot_components", "commits", "catalog_chunks")


@pytest.fixture
def project(tmp_path):
    kb = Factbase(tmp_path / "kb")
    kb.init()
    kb.write({"value": "# Report\n\nRain fell.\n"}, id="doc", rdfs_label="Report", rdf_type="document")
    kb.write({"path": "note.md", "value": "[[cite:doc]] repeats it."}, id="margin", rdfs_label="Margin", rdf_type="note")
    kb.write(
        {"value": {"quote": "Rain fell.", "locator": {"line": 3, "quote": "Rain fell."}}},
        id="proof",
        rdfs_label="Rain",
        rdf_type="evidence",
        dcterms_references=[{"id": "doc", "rev": 1}],
    )
    kb.write(
        {"value": {"rain": 20}},
        id="claim",
        rdfs_label="Rain claim",
        rdf_type="observation",
        dcterms_references=[{"id": "proof", "rev": 1}, {"id": "doc"}],
    )
    kb.add("claim", "draws_on", "doc")
    kb.write({}, id="gone", rdfs_label="Gone", rdf_type="note")
    kb.delete("gone", expected=1)
    kb.snapshot("before")
    kb.write({"value": {"rain": 21}}, id="claim", expected=1)
    return kb


def schema8(kb, *evidence):
    """Store the project the way schema 8 did: evidence fields instead of
    references, no reference index and no immutability triggers."""
    folder = kb.root / ".factbase"
    file, old = folder / "facts.sqlite", folder / "v8.sqlite"
    with closing(sqlite3.connect(file)) as new, closing(sqlite3.connect(old)) as db:
        db.execute("create table revisions(seq integer primary key, payload text not null)")
        for table in COPIED:
            columns = ",".join(row[1] for row in new.execute(f"pragma table_info({table})"))
            definition = new.execute("select sql from sqlite_master where name=?", (table,)).fetchone()
            if not definition:
                continue
            db.execute(definition[0])
            if table == "triples":
                base = new.execute("select base from project").fetchone()[0]
                db.executemany("insert into triples values(?,?,?)", (tuple(value.replace(base, "https://factbase.local/id/") for value in triple) for triple in new.execute("select * from triples")))
                continue
            db.executemany(f"insert into {table} values({','.join('?' for _ in columns.split(','))})", new.execute(f"select {columns} from {table}"))
        for seq, payload in new.execute("select seq,payload from revisions order by seq"):
            row = json.loads(payload)
            data, refs = row["data"], row["data"].pop("dcterms:references", [])
            row["name"] = row.pop("rdfs:label")
            row["type"] = row.pop("rdf:type")
            if row["id"] in evidence:
                # cite() stored the marker in place of a declared type.
                del data["rdf:type"]
                data.update(kind="evidence", source=refs[0]["id"], source_rev=refs[0].get("rev"))
                refs = refs[1:]
            if refs:
                data["evidence"] = [ref["id"] for ref in refs]
                data["evidence_revs"] = {ref["id"]: ref["rev"] for ref in refs if ref.get("rev")}
            db.execute("insert into revisions values(?,?)", (seq, json.dumps(row)))
        db.execute("pragma user_version=8")
        db.commit()
    file.unlink()
    old.rename(file)


def history(kb):
    """Sequence, ID, revision, time and actor of every stored revision."""
    with closing(sqlite3.connect(kb.root / ".factbase" / "facts.sqlite")) as db:
        return db.execute("select seq,id,rev,at,json_extract(payload,'$.actor') from revisions order by seq").fetchall()


def state(kb):
    return {
        "claim": kb.read("claim", raw=True).to_dict(),
        "before": kb.read("claim", raw=True, as_of="before").to_dict(),
        "proof": kb.read("proof", raw=True).to_dict(),
        "dcterms:references": kb.references("claim")["items"],
        "cited_by": kb.references("doc", direction="in")["items"],
        "cites": kb.cite("margin")["items"],
        "log": kb.log("claim") + kb.log("gone"),
        "triples": kb.triples()["items"],
        "check": kb.check(),
    }


def test_migration_keeps_every_reference_and_revision(project):
    before, carried = state(project), history(project)
    files = {path.relative_to(project.root): path.read_bytes() for path in project.root.rglob("*.md")}
    schema8(project, "proof")
    with pytest.raises(ValueError, match="unsupported project schema 8"):
        Factbase(project.root).check()

    folder = project.root / ".factbase"
    destination = project.root.parent / "converted"
    report = MIGRATION.migrate(project.root, destination)

    kb = Factbase(destination)
    assert state(kb) == before
    assert {path.relative_to(kb.root): path.read_bytes() for path in kb.root.rglob("*.md")} == files
    assert kb.read("proof", raw=True).entity.dcterms_references[0].id == "doc"
    assert "kind" not in kb.read("proof", raw=True).entity.value
    assert history(kb) == carried
    assert report == {"revisions": len(carried), "references": 5, "classes": 0, "triples": 1}
    with closing(sqlite3.connect(folder / "facts.sqlite")) as db:
        assert db.execute("pragma user_version").fetchone() == (8,)
    assert not (folder / "facts.sqlite.new").exists()


def test_migration_reports_a_refused_project(project, capsys, monkeypatch):
    schema8(project)
    monkeypatch.setattr("sys.argv", ["migrate_references.py", str(project.root), str(project.root.parent / "converted")])
    (project.root / ".factbase" / "pending.json").write_text("{}")
    assert MIGRATION.main() == 2
    assert json.loads(capsys.readouterr().err) == {"error": "close all writers and finish interrupted writes first"}
    (project.root / ".factbase" / "pending.json").unlink()

    assert MIGRATION.main() == 0
    assert json.loads(capsys.readouterr().out)["references"] == 5

    assert MIGRATION.main() == 2
    assert json.loads(capsys.readouterr().err) == {"error": "expected a new destination outside the source"}
    assert not (project.root / ".factbase" / "facts.sqlite.new").exists()
