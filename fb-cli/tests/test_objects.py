import json
import sys
from decimal import Decimal

import pytest
from factbase_cli import CommittedError, Factbase, KnowledgeObject
from factbase_cli.cli import main
from factbase_cli.store import Store


def instance(tmp_path, code):
    kb = Factbase(tmp_path / "kb")
    (kb.root / ".factbase/app.py").write_text(
        "from factbase_cli import Application, ObjectRef\napp=Application()\n" + code
    )
    return kb


@pytest.mark.parametrize("change", ["delete", "write"])
@pytest.mark.parametrize("command", ["register", "ingest"])
def test_batch_writeback_rejects_callback_changes_to_an_unchanged_member(tmp_path, command, change):
    kb = Factbase(tmp_path / "kb")
    note = kb.root / "a.md"
    note.write_bytes(b"Original\r\n")
    kb.register("a.md")
    kb.write({}, id="other", rdfs_label="Other", rdf_type="item")
    kb.add("other", "cites", "a")
    (kb.root / "z.py").write_text("FACTBASE_ENTITY = {}")
    kb = instance(
        tmp_path,
        f"""
@app.command("ingest", write=True)
def ingest(tx):
    return tx.call("register", path=".", recursive=True)

@app.before_commit("change")
def change(tx, name):
    tx.call("remove", predicate="cites")
    options = {{"old": "Original", "new": "Changed"}} if {change!r} == "write" else {{}}
    tx.call({change!r}, id="a", expected=1, **options)
""",
    )
    with pytest.raises(ValueError, match="writeback changed by callback"):
        kb.call(command, **({"path": ".", "recursive": True} if command == "register" else {}))
    assert note.read_bytes() == b"Original\r\n"
    assert kb.read("a").entity.rev == 1
    assert kb.triples(subject="other", distinct="object")["items"] == ["a"]
    with pytest.raises(ValueError, match="missing: z"):
        kb.read("z", raw=True)


def test_extension_can_return_its_own_nodes_mapping(tmp_path):
    kb = instance(
        tmp_path,
        """
@app.command("export", write=True)
def export(tx):
    return {"nodes": [{"id": "external", "rev": 34}]}
""",
    )
    assert kb.call("export") == {"nodes": [{"id": "external", "rev": 34}]}


def test_snapshot_is_inherited_by_nested_graph_and_python_reads(tmp_path):
    kb = instance(
        tmp_path,
        """
@app.command("archive")
def archive(tx, as_of: str):
    graph = [tx.call("triples", distinct=position)["items"] for position in (None, "subject", "predicate", "object")]
    return graph, tx.read("dyn").entity.rev

@app.command("current")
def current(tx):
    tx.read("dyn", rev=1)
    return tx.call("triples", subject="a", distinct="object")["items"]
""",
    )
    (kb.root / "dyn.py").write_text("FACTBASE_ENTITY = {}\nraise RuntimeError('executed')\n")
    kb.register("dyn.py")
    kb.write({}, id="a", rdfs_label="Source", rdf_type="item")
    kb.snapshot("t0")
    kb.add("a", "uses", "dyn")
    assert kb.call("archive", as_of="t0") == ([[], [], [], []], 1)
    assert kb.call("current") == ["dyn"]


def test_shape_checks_multiple_classes_on_the_type_chain(tmp_path):
    kb = Factbase(tmp_path)
    (kb.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <owns> ; sh:class <Org>, <Person> ; sh:property [ sh:path <owns> ; sh:class <Report>, <Budget> ] .
""")
    for kind in ("Org", "Person", "Report", "Budget"):
        kb.write({}, id=kind.lower(), rdfs_label=kind, rdf_type=kind)
    kb.write({"value": {"rdfs:subClassOf": ["Org", "Person"]}}, id="Owner", rdfs_label="Owner", rdf_type="owl:Class")
    kb.write({"value": {"rdfs:subClassOf": ["Report", "Budget"]}}, id="Statement", rdfs_label="Statement", rdf_type="owl:Class")
    kb.write({}, id="a", rdfs_label="Owner", rdf_type="Owner")
    kb.write({}, id="z", rdfs_label="Statement", rdf_type="Statement")
    kb.write({"value": {"rdfs:domain": "Person", "rdfs:range": "Budget"}}, id="owns", rdfs_label="owns", rdf_type="owl:ObjectProperty")
    kb.add("a", "owns", "z")
    for subject, target in (("person", "z"), ("org", "z"), ("a", "budget"), ("a", "report")):
        with pytest.raises(ValueError, match="ClassConstraint"):
            kb.add(subject, "owns", target)
    with pytest.raises(ValueError, match="ClassConstraint"):
        kb.write(rdf_type="Person", id="a", expected=1)
    assert kb.check()["ok"]

    with Store(kb.root, "fixture").session(True) as store:
        store.graph.add(store.terms.pattern("report", "owns", "org"))
    assert "Results (4)" in kb.check()["errors"][0]


def test_finance(tmp_path, monkeypatch, capsys):
    kb = instance(
        tmp_path,
        """
from decimal import Decimal
@app.validator('share')
def share(kind,data):
    if kind=='holding' and Decimal(data['share'])>1: raise ValueError('share')
@app.after_commit('notify')
def notify(name,result):
    if name=='write' and result.entity.id=='late': raise RuntimeError('offline')
""",
    )
    (kb.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <role> ; sh:class <person> ; sh:property [ sh:path <role> ; sh:class <company> ] .
[] a sh:NodeShape ; sh:targetSubjectsOf <holding> ; sh:property [ sh:path <holding> ; sh:maxCount 1 ] .
""")
    kb.write({"value": "Alice"}, id="a", rdfs_label="A", rdf_type="person")
    kb.write({"value": "Bank"}, id="b", rdfs_label="B", rdf_type="company")
    kb.add("a", "role", "b")
    assert kb.triples(subject="a", predicate="role", distinct="object")["items"] == ["b"]
    with pytest.raises(ValueError, match="ClassConstraint"):
        kb.add("b", "role", "a")
    stake = kb.write(
        {"value": {"share": Decimal("0.125"), "text": "12.5%"}}, id="stake", rdfs_label="Stake", rdf_type="holding"
    ).entity
    kb.add("a", "holding", "b")
    kb.add("stake", "issuer", "b")
    assert isinstance(stake, KnowledgeObject)
    kb.snapshot("before")
    kb.write({"value": "C"}, id="c", rdfs_label="C", rdf_type="company")
    with pytest.raises(ValueError, match="MaxCountConstraint"):
        kb.add("a", "holding", "c")
    with pytest.raises(ValueError, match="share"):
        kb.write({"value": {"share": 2}}, id="stake", expected=stake.rev)
    assert kb.read("stake", raw=True).entity == stake
    kb.write({"value": {"share": Decimal("0.20")}}, id="stake", expected=stake.rev)
    with pytest.raises(ValueError, match="conflict"):
        kb.write(id="stake", expected=stake.rev)
    assert kb.read("stake", rev=1).entity.value["share"] == "0.125"
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "factbase",
            "--project",
            str(kb.root),
            "read",
            "stake",
            "--as-of",
            "before",
            "--json",
        ],
    )
    assert main() == 0
    assert json.loads(capsys.readouterr().out) == kb.read("stake", as_of="before").to_dict()
    with pytest.raises(CommittedError):
        kb.write({"value": "notice"}, id="late", rdfs_label="late", rdf_type="note")
    assert kb.read("late", raw=True).entity.rev == 1
    assert kb.delete("late", expected=1).entity.deleted
    assert kb.restore("late", expected=2).entity.rev == 3
    assert kb.check()["ok"]


def test_reference_pins_and_literal_edits(tmp_path):
    kb = Factbase(tmp_path)
    kb.write({"value": 1}, id="x", rdfs_label="x", rdf_type="note")
    kb.write({"value": 2}, id="y", rdfs_label="y", rdf_type="note")
    kb.add("x", "reference", "y")
    kb.write({"value": {"amount": Decimal("2.30")}}, id="source", rdfs_label="Source", rdf_type="amount")
    kb.write(
        {},
        id="comment",
        rdfs_label="Comment",
        rdf_type="note",
        dcterms_references=[{"id": "source", "note": "原文", "locator": {"field": "amount"}}],
    )
    kb.write(old="Comment", new="Revised comment", id="comment", expected=1, field="rdfs:label")
    assert kb.read("comment", raw=True).entity.rdfs_label == "Revised comment"
    kb.write(
        {"value": {"amount": Decimal("2.30")}},
        id="verified",
        rdfs_label="Verified",
        rdf_type="amount",
        dcterms_references=[{"id": "comment", "rev": 1}],
    )
    assert kb.references("comment")["items"] == [
        {"id": "source", "rev": 1, "rdfs:label": "Source", "note": "原文", "locator": {"field": "amount"}}
    ]
    assert kb.references("verified")["items"] == [{"id": "comment", "rev": 1, "rdfs:label": "Comment"}]
    assert kb.references("comment", direction="in")["items"] == [{"id": "verified", "rev": 1, "rdfs:label": "Verified"}]
    assert kb.references("source")["items"] == []
    kb.write({"value": 3}, id="x", expected=1)
    assert [node["id"] for node in kb.trace("y", direction="in", relation="reference")["nodes"]] == ["x"]
    doc = kb.write(
        {"value": "[link](fb:x) `= @source.amount`", "format": "markdown"},
        id="inline",
        rdfs_label="inline",
        rdf_type="note",
    ).entity
    assert kb.read(doc.id).entity.content == doc.content
    assert {edge["category"] for edge in kb.trace(doc.id, direction="out", depth=1)["edges"]} == {"reference"}
    assert kb.check()["ok"]


def test_declared_fact_and_cardinality(tmp_path):
    kb = Factbase(tmp_path)
    (kb.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetObjectsOf <slot> ; sh:property [ sh:path [ sh:inversePath <slot> ] ; sh:maxCount 1 ] .
""")
    kb.write({"value": {"required": ["status"]}}, id="fact", rdfs_label="Reading", rdf_type="owl:Class")
    with pytest.raises(ValueError, match="status"):
        kb.write({"value": {}}, rdfs_label="reading", rdf_type="fact")
    kb.write({"value": {"status": False}}, id="item", rdfs_label="reading", rdf_type="fact")
    kb.write({"value": "room"}, id="r", rdfs_label="room", rdf_type="location")
    kb.add("item", "slot", "r")
    kb.write({"value": {"status": True}}, id="other", rdfs_label="Another", rdf_type="fact")
    with pytest.raises(ValueError, match="MaxCountConstraint"):
        kb.add("other", "slot", "r")
    assert kb.triples(predicate="slot", object="r", distinct="subject")["items"] == ["item"]
