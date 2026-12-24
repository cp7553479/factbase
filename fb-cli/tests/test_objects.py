import json
import sys
from dataclasses import replace
from decimal import Decimal

import pytest

from factbase_cli import (
    CommittedError,
    Content,
    Entity,
    Factbase,
    KnowledgeObject,
    fingerprint,
    trust,
)
from factbase_cli.cli import main
from factbase_cli.persistence.triples import uri
from factbase_cli.store import Store


def instance(tmp_path, monkeypatch, code):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    kb = Factbase(tmp_path / "kb")
    kb.init()
    (kb.root / ".factbase/app.py").write_text(
        "from factbase_cli import Application, ObjectRef\napp=Application()\n" + code
    )
    trust(kb.root, fingerprint(kb.root))
    return kb


@pytest.mark.parametrize("change", ["delete", "edit"])
@pytest.mark.parametrize("command", ["register", "ingest"])
def test_batch_writeback_rejects_callback_changes_to_an_unchanged_member(tmp_path, monkeypatch, command, change):
    kb = Factbase(tmp_path / "kb")
    note = kb.root / "a.md"
    note.write_bytes(b"Original\r\n")
    kb.register("a.md")
    kb.put("Other", "item", {}, id="other")
    kb.add("other", "cites", "a")
    (kb.root / "z.py").write_text("FACTBASE_ENTITY = {}")
    kb = instance(
        tmp_path,
        monkeypatch,
        f"""
@app.command("ingest", write=True)
def ingest(tx):
    return tx.call("register", path=".", recursive=True)

@app.before_commit("change")
def change(tx, name):
    tx.call("remove", predicate="cites")
    options = {{"old": "Original", "new": "Changed"}} if {change!r} == "edit" else {{}}
    tx.call({change!r}, id="a", expected=1, **options)
""",
    )
    with pytest.raises(ValueError, match="writeback changed by callback"):
        kb.call(command, **({"path": ".", "recursive": True} if command == "register" else {}))
    assert note.read_bytes() == b"Original\r\n"
    assert kb.read("a").entity.rev == 1
    assert kb.objects(subject="other")["items"] == ["a"]
    with pytest.raises(ValueError, match="missing: z"):
        kb.read("z", raw=True)


def test_extension_can_return_its_own_nodes_mapping(tmp_path, monkeypatch):
    kb = instance(
        tmp_path,
        monkeypatch,
        """
@app.command("export", write=True)
def export(tx):
    return {"nodes": [{"id": "external", "rev": 34}]}
""",
    )
    assert kb.call("export") == {"nodes": [{"id": "external", "rev": 34}]}


def test_snapshot_is_inherited_by_nested_graph_and_python_reads(tmp_path, monkeypatch):
    kb = instance(
        tmp_path,
        monkeypatch,
        """
@app.command("archive")
def archive(tx, as_of: str):
    graph = [tx.call(op)["items"] for op in ("triples", "subjects", "predicates", "objects")]
    return graph, tx.read("dyn").entity.rev

@app.command("current")
def current(tx):
    tx.read("dyn", rev=1)
    return tx.call("objects", subject="a")["items"]
""",
    )
    (kb.root / "dyn.py").write_text("FACTBASE_ENTITY = {}\nraise RuntimeError('executed')\n")
    kb.register("dyn.py")
    kb.put("Source", "item", {}, id="a")
    kb.snapshot("t0")
    kb.add("a", "uses", "dyn")
    assert kb.call("archive", as_of="t0") == ([[], [], [], []], 1)
    assert kb.call("current") == ["dyn"]


def test_extension_and_predicate_constraints_share_the_pinned_type_chain(tmp_path, monkeypatch):
    kb = instance(tmp_path, monkeypatch, 'app.relation("owns", domain="Org", range="Report")')
    for kind in ("Org", "Person", "Report", "Budget"):
        kb.put(kind, kind, {}, id=kind.lower())
    kb.put("Owner", "type", {"value": {"extends": ["Org", "Person"]}}, id="Owner")
    kb.put("Statement", "type", {"value": {"extends": ["Report", "Budget"]}}, id="Statement")
    kb.put("Owner", "Owner", {}, id="a")
    kb.put("Statement", "Statement", {}, id="z")
    kb.relation_define("owns", domain="Person", range="Budget")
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
        kb.put("Owner", "Person", {}, id="a", expected=1)
    with pytest.raises(ValueError, match="range expects Person"):
        kb.update("owns", 1, {"data": {"kind": "predicate", "range": "Person"}})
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
        monkeypatch,
        """
from decimal import Decimal
app.relation('role',domain='person',range='company')
app.relation('holding',domain='person',range='company',max_out=1)
@app.validator('share')
def share(kind,data):
    if kind=='holding' and Decimal(data['share'])>1: raise ValueError('share')
@app.after_commit('notify')
def notify(name,result):
    if name=='put' and result.entity.id=='late': raise RuntimeError('offline')
""",
    )
    kb.save(Entity("A", "person", "Alice", id="a"))
    kb.save(Entity("B", "company", "Bank", id="b"))
    kb.add("a", "role", "b")
    assert kb.objects(subject="a", predicate="role")["items"] == ["b"]
    with pytest.raises(ValueError, match="domain"):
        kb.add("b", "role", "a")
    stake = kb.save(Entity("Stake", "holding", {"share": Decimal("0.125"), "text": "12.5%"}, id="stake")).entity
    kb.add("a", "holding", "b")
    kb.add("stake", "issuer", "b")
    assert isinstance(stake, KnowledgeObject)
    kb.save(
        Entity(
            "gross", "calculation", Content(expression="@stake.share * 100"), id="gross"
        )
    )
    kb.put(
        "Proof",
        "evidence",
        {
            "value": {
                "source": "stake",
                "offset": 0,
                "quote": "12.5%",
                "binding": {"value": "0.125"},
            }
        },
        id="proof",
    )
    kb.save(
        Entity("record", "fact", Decimal("0.125"), id="record", evidence=("proof",))
    )
    with pytest.raises(ValueError, match="mismatch"):
        kb.save(Entity("wrong", "fact", 1, evidence=("proof",)))
    kb.save(Entity("Review", "assessment", Decimal("0.125"), id="review", evidence=("proof",)))
    kb.add("review", "checks", "stake")
    kb.snapshot("before")
    kb.put("C", "company", {}, id="c")
    with pytest.raises(ValueError, match="cardinality"):
        kb.add("a", "holding", "c")
    with pytest.raises(ValueError, match="share"):
        kb.save(replace(stake, content={"share": 2}))
    assert kb.get("stake").entity == stake
    kb.save(replace(stake, content={"share": Decimal("0.20")}))
    with pytest.raises(ValueError, match="conflict"):
        kb.save(stake)
    assert kb.eval("@gross.value")["value"] == "20.00"
    assert kb.eval("@gross.value", as_of="before")["value"] == "12.500"
    assert kb.eval("@stake#1.share")["value"] == "0.125"
    assert kb.read("review", trace=True).provenance["citations"][0]["source_rev"] == 1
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
    assert (
        json.loads(capsys.readouterr().out)
        == kb.read("stake", as_of="before").to_dict()
    )
    with pytest.raises(CommittedError):
        kb.save(Entity("late", "note", "notice", id="late"))
    assert kb.get("late").entity.rev == 1
    assert kb.delete("late", expected=1).entity.deleted
    assert kb.restore("late", expected=2).entity.rev == 3
    assert kb.check()["ok"]




def test_fact_content_and_evidence_pins(tmp_path):
    kb = Factbase(tmp_path)
    kb.save(Entity("x", "note", 1, id="x"))
    kb.save(Entity("y", "note", 2, id="y"))
    kb.add("x", "reference", "y")
    kb.save(Entity("Source", "amount", {"amount": Decimal("2.30")}, id="source"))
    kb.save(Entity("Formula", "computed", Content(expression="@source.amount * 2"), id="formula"))
    assert kb.eval("@formula.value")["value"] == "4.60"
    kb.put(
        "Proof",
        "evidence",
        {
            "value": {
                "source": "source",
                "field": "amount",
                "quote": "2.30",
                "offset": 0,
                "binding": {"amount": "2.30"},
            }
        },
        id="proof",
    )
    kb.save(Entity("Verified", "amount", {"amount": Decimal("2.30")}, id="verified", evidence=("proof",)))
    assert (
        kb.read("verified", trace=True).provenance["citations"][0]["field"] == "amount"
    )
    kb.save(Entity("x", "note", 3, id="x", rev=1))
    assert kb.read("y", direction="in", relation="reference", expand=True).entities[0].value == 3
    doc = kb.save(
        Entity(
            "inline",
            "note",
            Content("[link](fb:x) `= @source.amount`", format="markdown"),
            id="inline",
        )
    ).entity
    assert kb.render(doc.id)["body"] == "[link](fb:x) 2.30"
    assert {r["category"] for r in kb.read(doc.id, expand=True).relations} == {
        "dependency",
        "reference",
    }
    with pytest.raises(ValueError, match="cycle"):
        kb.put("Source", "amount", {"expression": "@formula.value"}, id="source", expected=1)
    assert kb.check()["ok"]


def test_declared_fact_and_cardinality(tmp_path, monkeypatch):
    kb = instance(tmp_path, monkeypatch, "app.relation('slot',max_in=1)")
    kb.save(Entity("Observation", "type", {"required": ["status"]}, id="fact"))
    with pytest.raises(ValueError, match="status"):
        kb.save(Entity("reading", "fact", {}))
    kb.save(Entity("reading", "fact", {"status": False}, id="item"))
    kb.save(Entity("room", "location", "room", id="r"))
    kb.add("item", "slot", "r")
    kb.put("Another", "fact", {"value": {"status": True}}, id="other")
    with pytest.raises(ValueError, match="cardinality"):
        kb.add("other", "slot", "r")
    assert kb.subjects(predicate="slot", object="r")["items"] == ["item"]
