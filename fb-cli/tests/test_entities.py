from dataclasses import replace

import pytest

from factbase_cli import Entity, Fact, Factbase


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
    assert a.id != b.id and db.read(a.id, raw=True).entity.content.value == {"count": 2}
    assert db.read(a.id, raw=True).entity == a
    with pytest.raises(ValueError):
        db.save(Entity("石英", sub.id, {"count": "two"}))
    db.save(
        replace(
            base, content={"fields": {"count": {"meaning": "编号", "type": "text"}}}
        )
    )
    db.save(sub)
    assert (
        db.read(a.id, view="types").rows[1]["fields"]["count"]["meaning"] == "件数"
    )
    assert (
        db.read(db.save(Entity("石英", sub.id, {"count": "ABC"})).entity.id, view="types").rows[1][
            "rev"
        ]
        == 2
    )
    with pytest.raises(ValueError):
        db.save(a)
    assert db.check()["ok"]


def test_fact_and_pinned_proof(db):
    db.put("site", "station", {"value": {}}, id="site")
    source = db.put("src", "entity", {"value": "雨量 20", "path": "rain.md"}, id="src")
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
    db.put("proof", "evidence", {"value": proof}, id="proof")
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
    db.update("src", 1, {"body": "雨量 30"})
    db.put("proof", "evidence", {"value": proof | {"quote": "30", "binding": binding | {"value": 30}}}, id="proof", expected=1)
    result = db.read("rain", rev=1, trace=True)
    citation = result.provenance["citations"][0]
    assert citation["quote"] == "20" and citation["source_rev"] == citation["rev"] == 1
    assert db.check()["ok"]


def test_existing_metric_values_constrain_changes_to_the_subject_and_predicate(db):
    db.put("Company", "company", {}, id="co")
    rule = {"domain": "company", "range": "decimal", "min": "5"}
    db.put("Revenue", "predicate", {"value": rule}, id="revenue")
    db.put("Reported", "metric", {"value": {"s": "co", "p": "revenue", "value": "10"}}, id="amount")
    with pytest.raises(ValueError, match="amount: below minimum"):
        db.put("Revenue", "predicate", {"value": rule | {"min": "13"}}, id="revenue", expected=1)
    with pytest.raises(ValueError, match="revenue: domain expects company"):
        db.put("Person", "person", {}, id="co", expected=1)
    assert db.check()["ok"]
