import json
import sys
from decimal import Decimal

import pytest
from factbase_cli import CommittedError, Factbase, KnowledgeObject
from factbase_cli.cli import main
from factbase_cli.persistence.triples import uri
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
    kb.write({}, id="other", name="Other", type="item")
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
    kb.write({}, id="a", name="Source", type="item")
    kb.snapshot("t0")
    kb.add("a", "uses", "dyn")
    assert kb.call("archive", as_of="t0") == ([[], [], [], []], 1)
    assert kb.call("current") == ["dyn"]


def test_extension_and_predicate_constraints_share_the_pinned_type_chain(tmp_path):
    kb = instance(tmp_path, 'app.relation("owns", domain="Org", range="Report")')
    for kind in ("Org", "Person", "Report", "Budget"):
        kb.write({}, id=kind.lower(), name=kind, type=kind)
    kb.write({"value": {"extends": ["Org", "Person"]}}, id="Owner", name="Owner", type="type")
    kb.write({"value": {"extends": ["Report", "Budget"]}}, id="Statement", name="Statement", type="type")
    kb.write({}, id="a", name="Owner", type="Owner")
    kb.write({}, id="z", name="Statement", type="Statement")
    kb.write({"value": {"domain": "Person", "range": "Budget"}}, id="owns", name="owns", type="predicate")
    kb.add("a", "owns", "z")
    for subject, target, error in (
        ("person", "z", "domain expects Org"),
        ("org", "z", "domain expects Person"),
        ("a", "budget", "range expects Report"),
        ("a", "report", "range expects Budget"),
    ):
        with pytest.raises(ValueError, match=error):
            kb.add(subject, "owns", target)
    with pytest.raises(ValueError, match="domain expects Org"):
        kb.write(type="Person", id="a", expected=1)
    with pytest.raises(ValueError, match="range expects Person"):
        kb.write({"value": {"range": "Person"}}, id="owns", expected=1)
    assert kb.check()["ok"]

    with Store(kb.root, "fixture").session(True) as store:
        store.graph.add((uri("report"), uri("owns"), uri("org")))
    assert kb.check()["errors"] == [
        "owns: domain expects Org, got report",
        "owns: domain expects Person, got report",
        "owns: range expects Budget, got org",
        "owns: range expects Report, got org",
    ]


def test_finance(tmp_path, monkeypatch, capsys):
    kb = instance(
        tmp_path,
        """
from decimal import Decimal
app.relation('role',domain='person',range='company')
app.relation('holding',domain='person',range='company',max_out=1)
@app.validator('share')
def share(kind,data):
    if kind=='holding' and Decimal(data['share'])>1: raise ValueError('share')
@app.after_commit('notify')
def notify(name,result):
    if name=='write' and result.entity.id=='late': raise RuntimeError('offline')
""",
    )
    kb.write({"value": "Alice"}, id="a", name="A", type="person")
    kb.write({"value": "Bank"}, id="b", name="B", type="company")
    kb.add("a", "role", "b")
    assert kb.triples(subject="a", predicate="role", distinct="object")["items"] == ["b"]
    with pytest.raises(ValueError, match="domain"):
        kb.add("b", "role", "a")
    stake = kb.write(
        {"value": {"share": Decimal("0.125"), "text": "12.5%"}}, id="stake", name="Stake", type="holding"
    ).entity
    kb.add("a", "holding", "b")
    kb.add("stake", "issuer", "b")
    assert isinstance(stake, KnowledgeObject)
    kb.snapshot("before")
    kb.write({"value": "C"}, id="c", name="C", type="company")
    with pytest.raises(ValueError, match="cardinality"):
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
        kb.write({"value": "notice"}, id="late", name="late", type="note")
    assert kb.read("late", raw=True).entity.rev == 1
    assert kb.delete("late", expected=1).entity.deleted
    assert kb.restore("late", expected=2).entity.rev == 3
    assert kb.check()["ok"]


def test_reference_pins_and_literal_edits(tmp_path):
    kb = Factbase(tmp_path)
    kb.write({"value": 1}, id="x", name="x", type="note")
    kb.write({"value": 2}, id="y", name="y", type="note")
    kb.add("x", "reference", "y")
    kb.write({"value": {"amount": Decimal("2.30")}}, id="source", name="Source", type="amount")
    kb.write(
        {},
        id="comment",
        name="Comment",
        type="note",
        references=[{"id": "source", "note": "原文", "locator": {"field": "amount"}}],
    )
    kb.write(old="Comment", new="Revised comment", id="comment", expected=1, field="title")
    assert kb.read("comment", raw=True).entity.name == "Revised comment"
    kb.write(
        {"value": {"amount": Decimal("2.30")}},
        id="verified",
        name="Verified",
        type="amount",
        references=[{"id": "comment", "rev": 1}],
    )
    assert kb.references("comment")["items"] == [
        {"id": "source", "rev": 1, "name": "Source", "note": "原文", "locator": {"field": "amount"}}
    ]
    assert kb.references("verified")["items"] == [{"id": "comment", "rev": 1, "name": "Comment"}]
    assert kb.references("comment", direction="in")["items"] == [{"id": "verified", "rev": 1, "name": "Verified"}]
    assert kb.references("source")["items"] == []
    kb.write({"value": 3}, id="x", expected=1)
    assert [node["id"] for node in kb.trace("y", direction="in", relation="reference")["nodes"]] == ["x"]
    doc = kb.write(
        {"value": "[link](fb:x) `= @source.amount`", "format": "markdown"},
        id="inline",
        name="inline",
        type="note",
    ).entity
    assert kb.read(doc.id).entity.content == doc.content
    assert {edge["category"] for edge in kb.trace(doc.id, direction="out", depth=1)["edges"]} == {"reference"}
    assert kb.check()["ok"]


def test_declared_fact_and_cardinality(tmp_path):
    kb = instance(tmp_path, "app.relation('slot',max_in=1)")
    kb.write({"value": {"required": ["status"]}}, id="fact", name="Reading", type="type")
    with pytest.raises(ValueError, match="status"):
        kb.write({"value": {}}, name="reading", type="fact")
    kb.write({"value": {"status": False}}, id="item", name="reading", type="fact")
    kb.write({"value": "room"}, id="r", name="room", type="location")
    kb.add("item", "slot", "r")
    kb.write({"value": {"status": True}}, id="other", name="Another", type="fact")
    with pytest.raises(ValueError, match="cardinality"):
        kb.add("other", "slot", "r")
    assert kb.triples(predicate="slot", object="r", distinct="subject")["items"] == ["item"]
