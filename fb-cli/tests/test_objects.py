import json
import sys
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from factbase_cli import (
    CommittedError,
    Content,
    Entity,
    Factbase,
    KnowledgeObject,
    ObjectRef,
    Relation,
    fingerprint,
    trust,
)
from factbase_cli.cli import main


def instance(tmp_path, monkeypatch, code):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    kb = Factbase(tmp_path / "kb")
    kb.init()
    (kb.root / ".factbase/app.py").write_text(
        "from factbase_cli import Application, ObjectRef\napp=Application()\n" + code
    )
    trust(kb.root, fingerprint(kb.root))
    return kb


def test_finance(tmp_path, monkeypatch, capsys):
    kb = instance(
        tmp_path,
        monkeypatch,
        """
from decimal import Decimal
app.relation('role',domain='person',range='company',inverse='staff')
app.relation('holding',domain='person',range='company',max_out=1,impact=True)
@app.validator('share')
def share(kind,data):
    if kind=='holding' and Decimal(data['share'])>1: raise ValueError('share')
@app.after_commit('notify')
def notify(name,result):
    if name=='relate' and result.entity.id=='late': raise RuntimeError('offline')
""",
    )
    kb.save(Entity("A", "person", "Alice", id="a"))
    kb.save(Entity("B", "company", "Bank", id="b"))
    for name in ["director", "chair"]:
        kb.save(Relation(name, "role", "a", "b", name))
    assert {e["id"] for e in kb.trace("a", relation="role")["edges"]} == {
        "director",
        "chair",
    }
    staff = kb.infer("b", relation="staff")["results"]
    assert {row["path"][0] for row in staff if row["id"] == "a"} == {
        "director",
        "chair",
    }
    assert kb.infer("b", relation="staff", budget=1)["truncated"]
    with pytest.raises(ValueError, match="ambiguous"):
        kb.unlink("a", "b", "role", expected=1)
    with pytest.raises(ValueError, match="domain"):
        kb.save(Relation("bad", "role", "b", "a"))
    stake = kb.save(
        Relation(
            "stake",
            "holding",
            ObjectRef("a", 1),
            "b",
            {"share": Decimal("0.125"), "text": "12.5%"},
            valid_from="2025-01-01",
        )
    ).entity
    assert isinstance(stake, KnowledgeObject)
    kb.save(
        Entity(
            "gross", "calculation", Content(expression="@stake.share * 100"), id="gross"
        )
    )
    kb.write(
        "proof",
        data={
            "kind": "evidence",
            "source": "stake",
            "offset": 0,
            "quote": "12.5%",
            "binding": {"value": "0.125"},
        },
    )
    kb.save(
        Entity("record", "fact", Decimal("0.125"), id="record", evidence=("proof",))
    )
    with pytest.raises(ValueError, match="mismatch"):
        kb.save(Entity("wrong", "fact", 1, evidence=("proof",)))
    kb.save(
        Relation(
            "review",
            "checks",
            "director",
            ObjectRef("stake", 1),
            Decimal("0.125"),
            evidence=("proof",),
        )
    )
    kb.snapshot("before")
    with pytest.raises(ValueError, match="cardinality"):
        kb.save(replace(stake, id="dup", rev=0))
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
    assert kb.infer("stake", impact=True)["results"][0]["id"] == "gross"
    assert not kb.infer("a", relation="holding", valid_at="2024-01-01")["results"]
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
        kb.save(Relation("late", "role", "a", "b", "notice"))
    assert kb.get("late").entity.rev == 1
    assert kb.delete("late", expected=1).entity.deleted
    assert kb.recover("late", expected=2).entity.rev == 3
    assert kb.check()["ok"]


def test_ecology(tmp_path, monkeypatch):
    kb = instance(
        tmp_path,
        monkeypatch,
        """
app.relation('inside',acyclic=True,transitive=True)
app.relation('near',symmetric=True)
@app.codec('point')
class Point:
    encode=staticmethod(list)
    decode=staticmethod(tuple)
    @staticmethod
    def validate(raw):
        if len(raw)!=2: raise ValueError('coordinates')
    render=staticmethod(str)
    compute=staticmethod(sum)
    @staticmethod
    def dependencies(raw): return [ObjectRef('a')]
""",
    )
    for key in "abc":
        kb.save(Entity(key, "area", key, id=key))
    kb.save(Relation("ab", "inside", "a", "b"))
    kb.save(Relation("bc", "inside", "b", "c"))
    with pytest.raises(ValueError, match="cycle"):
        kb.save(Relation("ca", "inside", "c", "a"))
    assert kb.infer("a", relation="inside")["results"][-1]["path"] == ["ab", "bc"]
    kb.save(Relation("adj", "near", "c", "a"))
    assert kb.infer("a", relation="near")["results"][0]["id"] == "c"
    with pytest.raises(ValueError, match="coordinates"):
        kb.save(Entity("bad", "site", kb.encode("point", (1,))))
    point = kb.save(
        Entity("site", "siteType", kb.encode("point", (2, 3)), id="site")
    ).entity
    assert kb.vocabulary()["codecs"] == ["point"]
    assert kb.decode(point.content) == (2, 3)
    assert kb.read("site").context["value"] == 5
    assert kb.read("site", view="overview").rows[0]["value"] == "(2, 3)"
    assert kb.trace("site", relation="depends")["nodes"][0]["id"] == "a"
    safe = Factbase(kb.root, safe=True)
    assert safe.get("site").entity.value == [2, 3]
    safe.save(Entity("plain", "fact", False))
    for val in [date(2025, 1, 1), {"x", "y"}, Decimal("1234567890123456789.01"), False]:
        assert kb.save(Entity("sample", "sampleType", val)).entity.value == val
    kb.write("doc", path="doc.md", body="[a](fb:a)")
    kb.write("a", data={"relations": {"link": "doc"}}, expected=1)
    first = kb.read("doc", direction="out", relation="link").relations[0]
    assert kb.get(first["id"]).entity.target == ObjectRef("a")
    assert kb.reindex() == kb.reindex()
    assert kb.reindex()["digest"] == Factbase(kb.root).reindex()["digest"]
    kb.write("doc", body="new [a](fb:a)", expected=1)
    assert (
        kb.read("doc", direction="out", relation="link").relations[0]["id"]
        == first["id"]
    )
    kb.write("doc", body="gone", expected=2)
    with pytest.raises(ValueError):
        kb.get(first["id"])
    assert kb.get(first["id"], rev=1).entity.rev == 1
    assert [r["rev"] for r in kb.history(first["id"])] == [1, 2]
    kb.save(Entity("x", "number", 1, id="x"))
    kb.save(Entity("y", "number", Content(expression="@x.value"), id="y"))
    with pytest.raises(ValueError, match="cycle"):
        kb.put("x", "number", {"expression": "@y.value"}, id="x", expected=1)
    assert kb.get("x").entity.value == 1


def test_relation_content_and_pins(tmp_path):
    kb = Factbase(tmp_path)
    kb.init()
    kb.save(Entity("x", "note", 1, id="x"))
    kb.save(Entity("y", "note", 2, id="y"))
    kb.save(
        Relation(
            "source",
            "reference",
            ObjectRef("x", 1),
            "y",
            {"amount": Decimal("2.30")},
            category="reference",
        )
    )
    kb.save(
        Relation(
            "formula",
            "computed",
            "source",
            "x",
            Content(expression="@source.amount * 2"),
        )
    )
    assert kb.eval("@formula.value")["value"] == "4.60"
    kb.write(
        "proof",
        data={
            "kind": "evidence",
            "source": "source",
            "field": "amount",
            "quote": "2.30",
            "offset": 0,
            "binding": {"amount": "2.30"},
        },
    )
    kb.save(
        Relation(
            "verified",
            "reference",
            "y",
            "x",
            {"amount": Decimal("2.30")},
            evidence=("proof",),
        )
    )
    assert (
        kb.read("verified", trace=True).provenance["citations"][0]["field"] == "amount"
    )
    kb.save(Entity("x", "note", 3, id="x", rev=1))
    assert kb.read("y", direction="in", relation="reference").entities[0].value == 1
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
        kb.save(Relation("loop", "reads", "source", "formula", category="dependency"))
    assert kb.check()["ok"]


def test_declared_fact_and_intervals(tmp_path, monkeypatch):
    kb = instance(tmp_path, monkeypatch, "app.relation('slot',max_in=1)")
    kb.save(Entity("Observation", "type", {"required": ["status"]}, id="fact"))
    with pytest.raises(ValueError, match="status"):
        kb.save(Entity("reading", "fact", {}))
    kb.save(Entity("reading", "fact", {"status": False}, id="item"))
    kb.save(Entity("room", "location", "room", id="r"))
    for start, end in [("2020-01-01", "2021-01-01"), ("2021-01-01", "2022-01-01")]:
        kb.save(
            Relation("r" + start, "slot", "item", "r", valid_from=start, valid_to=end)
        )
    assert kb.infer("item", relation="slot", valid_at="2021-01-01")["results"][0][
        "path"
    ] == ["r2021-01-01"]
    with pytest.raises(ValueError, match="cardinality"):
        kb.save(Relation("conflict", "slot", "item", "r"))
    assert len(kb.query(kind="slot")) == 2
