"""Persistent RDF graph and in-place file registration through the public operations."""

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest
from factbase_cli import CommittedError, Factbase
from factbase_cli.store import Store
from rdflib import Graph


def test_register_in_place_and_query_across_processes(tmp_path):
    root = tmp_path / "kb"
    project = Factbase(root)
    note = root / "note.md"
    report = root / "report.py"
    note.write_bytes(b"\xef\xbb\xbf---\r\nrdfs:label: Draft\r\n# keep me\r\n---\r\nBody\r\n")
    report.write_text("FACTBASE_ENTITY = {'id': 'r', 'rdfs:label': 'Report'}\nraise RuntimeError('never execute')\n")
    before = [(p.read_bytes(), p.stat().st_mtime_ns) for p in (note, report)]

    def cli(*args):
        result = subprocess.run(
            [sys.executable, "-m", "factbase_cli.cli", "--project", str(root), *args, "--json"],
            cwd=tmp_path,
            env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")},
            capture_output=True,
            text=True,
            check=True,
        )
        return json.loads(result.stdout)

    assert cli("register", "note.md", "--id", "n")["entity"]["rdfs:label"] == "Draft"
    assert project.register("report.py").entity.id == "r"
    assert cli("add", "n", "cites", "r") == {"added": 1}
    assert project.add("n", "cites", "r") == {"added": 0}
    assert cli("triples", "--subject", "n")["items"] == [{"subject": "n", "predicate": "cites", "object": "r"}]
    assert project.register("note.md").entity.rev == 1
    assert [(p.read_bytes(), p.stat().st_mtime_ns) for p in (note, report)] == before

    note.write_bytes(before[0][0].replace(b"Draft", b"Published"))
    report.write_text("FACTBASE_ENTITY = {'id': 'r', 'rdfs:label': 'Revised'}\n")
    assert cli("register", "note.md")["entity"]["id"] == "n"
    assert project.register("report.py").entity.rev == 2
    assert project.read("n", raw=True).entity.rdfs_label == "Published"
    assert cli("triples", "--predicate", "cites", "--object", "r", "--distinct", "subject")["items"] == ["n"]
    assert cli("triples", "--subject", "n", "--object", "r", "--distinct", "predicate")["items"] == ["cites"]
    assert cli("triples", "--subject", "n", "--predicate", "cites", "--distinct", "object")["items"] == ["r"]
    assert cli("remove", "--predicate", "cites", "--object", "r") == {"removed": 1}
    assert project.triples()["items"] == []


def test_patterns_distinct_projections_and_non_targets(tmp_path):
    kb = Factbase(tmp_path)
    for node in ("a", "b", "c", "δ"):
        kb.write({}, id=node, rdfs_label=node, rdf_type="item")
    triples = {
        ("a", "p", "b"),
        ("a", "p", "c"),
        ("a", "q", "b"),
        ("c", "p", "b"),
        ("δ", "q", "b"),
        ("b", "p", "a"),
    }
    for triple in triples:
        kb.add(*triple)
    assert set(kb.triples(subject="a", distinct="object")["items"]) == {"b", "c"}
    assert kb.triples(object="b", distinct="subject")["items"].count("a") == 1
    assert kb.triples(subject="a", object="b", distinct="predicate")["items"] == ["p", "q"]
    page = kb.triples(predicate="p", limit=2)
    tail = kb.triples(predicate="p", offset=page["next_offset"], limit=2)
    assert page["truncated"] and not tail["truncated"]
    assert page["items"] + tail["items"] == kb.triples(predicate="p")["items"]
    assert kb.remove(subject="a", object="b") == {"removed": 2}
    assert kb.remove(subject="a", object="b") == {"removed": 0}
    assert kb.remove(predicate="p", object="b") == {"removed": 1}
    with Store(tmp_path, "reader").session(False) as store:
        assert isinstance(store.graph, Graph)
        assert set(store.graph) == {
            (store.terms.uri("a"), store.terms.uri("p"), store.terms.uri("c")),
            (store.terms.uri("δ"), store.terms.uri("q"), store.terms.uri("b")),
            (store.terms.uri("b"), store.terms.uri("p"), store.terms.uri("a")),
        }
    assert kb.remove() == {"removed": 3}
    assert kb.triples()["items"] == []
    assert kb.read("a").entity.rev == 1


def test_nested_graph_changes_share_the_node_transaction(tmp_path):
    kb = Factbase(tmp_path / "kb")
    for node in ("a", "b"):
        kb.write({}, id=node, rdfs_label=node, rdf_type="item")
    kb.add("a", "p", "b")
    (kb.root / "new.md").write_text("From disk")
    (kb.root / ".factbase/app.py").write_text(
        """from factbase_cli import Application
app = Application()

@app.command("replace", write=True)
def replace(tx, fail: bool = False):
    tx.call("register", path="new.md")
    tx.call("remove", subject="a", predicate="p")
    tx.call("add", subject="a", predicate="q", object="new")
    visible = tx.call("triples", subject="a", distinct="object")["items"]
    if fail:
        raise ValueError("aborted " + ",".join(visible))
    return visible

@app.command("ignore", write=True)
def ignore(tx, invalid_nested_write: bool = False):
    tx.call("remove", predicate="p")
    try:
        if invalid_nested_write:
            return tx.call("add", subject="a", predicate="p", object=123)
        tx.call("add", subject="a", predicate="p", object="absent")
    except ValueError:
        return []

@app.after_commit("notify")
def notify(name, result):
    if name == "replace":
        raise ValueError("offline")
"""
    )
    kb = Factbase(kb.root)
    with pytest.raises(ValueError, match="aborted new"):
        kb.call("replace", fail=True)
    with pytest.raises(ValueError, match="missing: new"):
        kb.read("new")
    assert kb.triples(subject="a", distinct="object")["items"] == ["b"]
    for invalid_nested_write in (False, True):
        with pytest.raises(ValueError, match="nested failure"):
            kb.call("ignore", invalid_nested_write=invalid_nested_write)
        assert kb.triples(subject="a", distinct="object")["items"] == ["b"]
    with pytest.raises(CommittedError, match="offline"):
        kb.call("replace")
    assert kb.triples(subject="a", distinct="object")["items"] == ["new"]
    assert kb.read("new").entity.value == "From disk"


def test_recursive_registration_is_atomic_and_skips_helpers(tmp_path):
    kb = Factbase(tmp_path)
    folder = tmp_path / "entities"
    folder.mkdir()
    (folder / "a.md").write_text("Plain text\n")
    (folder / "b.py").write_text("FACTBASE_ENTITY = {'id': 'a'}\n")
    (folder / "helper.py").write_text("raise RuntimeError('ordinary helper')\n")
    (folder / "edges.yaml").write_text("[]")
    (folder / "loop").symlink_to(folder, target_is_directory=True)
    with pytest.raises(ValueError, match="recursive"):
        kb.register("entities")
    with pytest.raises(ValueError, match="duplicate resource ID"):
        kb.register("entities", recursive=True)
    assert kb.find()["items"] == []
    (folder / "b.py").write_text("FACTBASE_ENTITY = {}\n")
    result = kb.register(".", recursive=True)
    assert [(row["id"], row["path"]) for row in result["nodes"]] == [
        ("a", "entities/a.md"),
        ("b", "entities/b.py"),
    ]
    assert kb.register("entities", recursive=True) == result
    assert (folder / "a.md").read_text() == "Plain text\n"
    (folder / "a.md").write_text("Changed\n")
    for broken in ('FACTBASE_ENTITY = dict(rdfs_label="B")', "FACTBASE_ENTITY = {", "# declaration removed"):
        (folder / "b.py").write_text(broken)
        with pytest.raises(ValueError, match="not a declared Python entity: entities/b.py"):
            kb.register("entities", recursive=True)
        assert kb.read("a", raw=True).entity.value == "Plain text\n"
    with pytest.raises(ValueError, match="expected .md"):
        kb.register("entities/edges.yaml")
    with pytest.raises(ValueError, match="inline relations"):
        kb.write({"value": {"relations": {"p": "a"}}}, id="bad", rdfs_label="Bad", rdf_type="item")
    with sqlite3.connect(kb.root / ".factbase/facts.sqlite") as db:
        assert not db.execute("select name from sqlite_master where name='relations'").fetchall()
        assert db.execute("select count(*) from triples").fetchone() == (0,)


def test_recursive_registration_resolves_definitions_independently_of_file_order(tmp_path):
    kb = Factbase(tmp_path)
    note = tmp_path / "a.md"
    note.write_text("---\nrdf:type: Report\n---\nDraft")
    (tmp_path / "b.py").write_text('FACTBASE_ENTITY = {"id":"Report","rdf:type":"owl:Class","rdfs:subClassOf":["Document"]}\n')
    (tmp_path / "z.md").write_text("---\nid: Document\nrdf:type: owl:Class\nrequired: [owner]\n---\n")
    with pytest.raises(ValueError, match="a: missing owner"):
        kb.register(".", recursive=True)
    assert kb.find()["items"] == []

    note.write_text("---\nrdf:type: Report\nowner: Author\n---\nPublished")
    kb.register(".", recursive=True)
    note.write_text(note.read_text() + " again")
    revisions = kb.register(".", recursive=True)["nodes"]
    assert {row["id"]: row["rev"] for row in revisions} == {"a": 2, "Document": 1, "Report": 1}
    assert [(row["id"], row["rev"]) for row in kb.read("a", view="types").rows] == [("Report", 1), ("Document", 1)]


def test_incompatible_path_index_is_refused_before_recovery_or_writes(tmp_path):
    kb = Factbase(tmp_path)
    note = tmp_path / "A.md"
    note.write_bytes(b"Original\r\n")
    kb.register("A.md", id="primary")
    folder = tmp_path / ".factbase"
    database = folder / "facts.sqlite"
    with closing(sqlite3.connect(database)) as db:
        db.execute("pragma journal_mode=wal")
        db.execute("update nodes set path='A.md' where id='primary'")
        db.execute("pragma user_version=7")
        db.commit()
    pending = folder / "pending.json"
    pending.write_text(json.dumps(["interrupted", {"A.md": [None, "Original\r\n"]}]))

    def files():
        return {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    before = files()
    with pytest.raises(ValueError, match="unsupported project schema"):
        kb.check()
    with pytest.raises(ValueError, match="unsupported project schema"):
        Factbase(tmp_path).ls()
    with pytest.raises(ValueError, match="unsupported project schema"):
        kb.register("A.md")
    assert files() == before


def test_registration_follows_the_filesystems_spelling(tmp_path):
    kb = Factbase(tmp_path)
    folder = tmp_path / "Notes"
    folder.mkdir()
    original, other = folder / "A.md", folder / "a.md"
    original.write_bytes(b"Original\r\n")
    kb.register("Notes/A.md")
    if other.exists():
        assert kb.register("notes/a.md").entity.id == "A"
        with pytest.raises(ValueError, match="path collision"):
            kb.register("Notes/a.md", id="a")
        with pytest.raises(ValueError, match="missing: a"):
            kb.delete("a", expected=1)
        original.rename(other)
        renamed = kb.register("Notes/a.md").entity
        assert (renamed.id, renamed.content.path) == ("A", "Notes/a.md")
    else:
        other.write_text("Different")
        kb.register("Notes/a.md")
        kb.delete("a", expected=1)
        assert not other.exists()
    assert original.read_bytes() == b"Original\r\n"


def test_type_override_applies_only_to_one_registration(tmp_path):
    kb = Factbase(tmp_path)
    script = tmp_path / "sample.py"
    script.write_text("FACTBASE_ENTITY = {}")
    kb.register("sample.py", rdf_type="Custom")
    script.write_text("FACTBASE_ENTITY = {'rdf:type': 'Changed'}")
    assert kb.register("sample.py", expected=1).entity.rdf_type == "Changed"

    (tmp_path / "note.md").write_text("---\nrdf:type: Report\n---\nNote")
    kb.register("note.md", rdf_type="Memo")
    (tmp_path / "plain.md").write_text("Plain")
    kb.register("plain.md", rdf_type="Note")
    kb.register(".", recursive=True)
    assert kb.read("note").entity.rdf_type == "Report"
    assert kb.register("note.md", rdf_type="Report").entity.rev == 2
    assert kb.read("plain").entity.rdf_type == "entity"


@pytest.mark.parametrize("filename, source", [("b.md", "---\nkind: Memo\n---\nB"), ("b.py", "FACTBASE_ENTITY = {'kind': 'Memo'}")])
def test_kind_cannot_declare_a_file_type(tmp_path, filename, source):
    kb = Factbase(tmp_path)
    kb.write({}, id="Memo", rdfs_label="Other", rdf_type="Record")
    (tmp_path / "a.md").write_text("A")
    (tmp_path / filename).write_text(source)
    with pytest.raises(ValueError, match="declare rdf:type, not kind"):
        kb.register(filename)
    with pytest.raises(ValueError, match="declare rdf:type, not kind"):
        kb.register(".", recursive=True)
    with pytest.raises(ValueError, match="missing: a"):
        kb.read("a", raw=True)


def test_predicate_requires_the_pinned_type_id_even_when_names_match(tmp_path):
    kb = Factbase(tmp_path)
    kb.write({}, id="Other", rdfs_label="Memo", rdf_type="owl:Class")
    kb.write({}, id="a", rdfs_label="Note", rdf_type="Other")
    kb.write({"value": {"rdfs:domain": "Memo"}}, id="belongs", rdfs_label="belongs", rdf_type="owl:ObjectProperty")
    (kb.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <belongs> ; sh:class <Memo> .
""")
    with pytest.raises(ValueError, match="ClassConstraint"):
        kb.add("a", "belongs", "Other")


def test_batch_resolves_the_default_against_another_file_in_the_same_directory(tmp_path):
    kb = Factbase(tmp_path)
    (tmp_path / "a.py").write_text("FACTBASE_ENTITY = {}")
    (tmp_path / "entity.md").write_text("Owns the ID")
    kb.register(".", recursive=True)
    assert kb.read("a", raw=True).entity.rdf_type == "type:entity"
    assert kb.register("entity.md").entity.rev == 1


@pytest.mark.parametrize("key", ["entity", "note"])
@pytest.mark.parametrize("extension, source", [("md", "Plain"), ("py", "FACTBASE_ENTITY = {}")])
def test_disambiguated_default_keeps_its_revision_and_type_pin(tmp_path, key, extension, source):
    kb = Factbase(tmp_path)
    if key != "entity":
        kb.write({}, id="entity", rdfs_label="Other", rdf_type="Record")
    filename = f"{key}.{extension}"
    (tmp_path / filename).write_text(source)
    with pytest.raises(ValueError, match="expected type: entity"):
        kb.register(filename, rdf_type="entity")
    first = kb.register(filename).entity
    assert first.rdf_type == "type:entity"
    with pytest.raises(ValueError, match="expected type: entity"):
        kb.register(filename, rdf_type="entity")
    kb.write({"value": {"required": ["code"]}}, id=first.rdf_type, rdfs_label="Entity", rdf_type="owl:Class", expected=1)
    assert kb.register(filename, rdf_type=first.rdf_type, expected=1).entity == first
    assert kb.register(filename, expected=1).entity == first
    assert kb.register(".", recursive=True)["nodes"] == [{"id": key, "rev": 1, "path": filename}]


@pytest.mark.parametrize("filename, value", [("note.md", "Original"), ("note.py", None)])
def test_file_registration_drops_internal_kind_and_preserves_unchanged_pin(tmp_path, filename, value):
    kb = Factbase(tmp_path)
    if value is None:
        (tmp_path / filename).write_text("FACTBASE_ENTITY = {}")
    kb.write({"path": filename, "value": value}, id="p", rdfs_label="P", rdf_type="owl:ObjectProperty")
    assert kb.register(filename, rdf_type="Memo").entity.rdf_type == "Memo"
    assert kb.register(filename).entity.rdf_type == "entity"
    assert kb.find(rdf_type="owl:ObjectProperty")["items"] == []
    kb.write({}, id="entity", rdfs_label="Entity", rdf_type="owl:Class", expected=1)
    assert kb.register(filename, rdf_type="entity").entity.rev == 3
    assert kb.register(".", recursive=True)["nodes"] == [{"id": "p", "rev": 3, "path": filename}]
    assert kb.read("p", view="types").rows[0]["rev"] == 1
