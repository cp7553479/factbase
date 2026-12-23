from dataclasses import replace
from decimal import Decimal

import pytest

from factbase_cli import Content, Entity, Fact, Factbase


@pytest.fixture
def db(tmp_path):
    project = Factbase(tmp_path)
    project.init()
    return project


def test_definition_lineage(db):
    base = db.save(
        Entity(
            "标本",
            "type",
            {
                "fields": {
                    "count": {"meaning": "件数", "type": "integer", "required": True}
                }
            },
            id="sample",
        )
    ).entity
    sub = db.save(Entity("岩石", "type", {"extends": [base.id]}, id="rock")).entity
    a, b = [db.save(Entity("花岗岩", sub.id, {"count": 2})).entity for _ in range(2)]
    assert a.id != b.id and db.get(a.id).entity.content.value == {"count": 2}
    assert db.get(a.id).entity == a
    with pytest.raises(ValueError):
        db.save(Entity("石英", sub.id, {"count": "two"}))
    db.save(
        replace(
            base, content={"fields": {"count": {"meaning": "编号", "type": "text"}}}
        )
    )
    db.save(sub)
    assert (
        db.describe(a.id)[1]["content"]["value"]["fields"]["count"]["meaning"] == "件数"
    )
    assert (
        db.describe(db.save(Entity("石英", sub.id, {"count": "ABC"})).entity.id)[1][
            "rev"
        ]
        == 2
    )
    with pytest.raises(ValueError):
        db.save(a)
    assert db.check()["ok"]


def test_formula_chain_and_proof(db):
    db.write("site", data={"kind": "station"})
    source = db.write("src", path="rain.md", body="雨量 20")
    binding = {
        "s": "site",
        "value": 20,
        "unit": "mm",
        "period": "May",
        "q": {"scope": "field"},
    }
    proof = {
        "kind": "evidence",
        "source": source.entity.id,
        "offset": 3,
        "quote": "20",
        "binding": binding,
    }
    db.write("proof", data=proof)
    db.save(
        Fact(
            "降水",
            "site",
            20,
            "May",
            "mm",
            ["proof"],
            qualifiers=binding["q"],
            id="rain",
        )
    )
    db.save(Entity("系数", "ratio", Decimal("1.5"), id="factor"))
    db.save(
        Entity(
            "估计",
            "projection",
            Content(expression="@rain.value * @factor.value"),
            id="estimate",
        )
    )
    db.save(
        Entity("合计", "formula", Content(expression="@estimate.value * 2"), id="total")
    )
    db.write("factor", data={"value": 2}, expected=1)
    db.write("src", body="雨量 30", expected=1)
    db.write(
        "proof",
        data=proof | {"quote": "30", "binding": binding | {"value": 30}},
        expected=1,
    )
    assert db.eval("@total.value")["value"] == "80"
    assert db.eval("@total#1.value")["value"] == "60.0"
    result = db.read("total", rev=1, trace=True)
    assert result.context["value"] == "60.0"
    citation = result.provenance["trace"][2]["citations"][0]
    assert citation["quote"] == "20" and citation["source_rev"] == citation["rev"] == 1
    assert (
        db.trace("rain", direction="in", relation="depends")["nodes"][0]["id"]
        == "estimate"
    )
    assert db.check()["ok"]






