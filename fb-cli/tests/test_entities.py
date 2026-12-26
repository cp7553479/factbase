import pytest
from factbase_cli import Factbase, Reference


@pytest.fixture
def db(tmp_path):
    project = Factbase(tmp_path)
    project.init()
    return project


def test_definition_lineage(db):
    base = db.write(
        {"value": {"fields": {"count": {"meaning": "件数", "type": "integer", "required": True}}}},
        id="sample",
        name="标本",
        type="type",
    ).entity
    sub = db.write({"value": {"extends": [base.id]}}, id="rock", name="岩石", type="type").entity
    a, b = [db.write({"value": {"count": 2}}, name="花岗岩", type=sub.id).entity for _ in range(2)]
    assert a.id != b.id and db.read(a.id, raw=True).entity.content.value == {"count": 2}
    assert db.read(a.id, raw=True).entity == a
    with pytest.raises(ValueError):
        db.write({"value": {"count": "two"}}, name="石英", type=sub.id)
    db.write(
        {"value": {"fields": {"count": {"meaning": "编号", "type": "text"}}}},
        id="sample",
        expected=base.rev,
    )
    db.write(id="rock", expected=sub.rev)
    assert db.read(a.id, view="types").rows[1]["fields"]["count"]["meaning"] == "件数"
    quartz = db.write({"value": {"count": "ABC"}}, name="石英", type=sub.id).entity
    assert db.read(quartz.id, view="types").rows[1]["rev"] == 2
    with pytest.raises(ValueError, match="invalid count"):
        db.write(id=a.id, expected=a.rev)
    assert db.check()["ok"]


def test_statement_keeps_its_pinned_reference(db):
    db.write({"value": {}}, id="site", name="site", type="station")
    db.write({"value": "雨量 20", "path": "rain.md"}, id="src", name="src", type="entity")
    fields = {"s": "site", "value": 20, "unit": "mm", "period": "May", "q": {"scope": "field"}}
    rain = db.write({"value": fields}, id="rain", name="降水", type="fact", references=["src"]).entity
    assert rain.references == (Reference("src", 1),)
    db.write({"value": "雨量 30"}, id="src", expected=1)
    assert db.read("rain").entity.references == (Reference("src", 1),)
    assert db.read("src", rev=1).entity.content.value == "雨量 20"
    db.delete("src", expected=2)
    with pytest.raises(ValueError, match="deleted: src"):
        db.write({}, id="late", name="late", type="note", references=["src"])
    assert db.check()["ok"]


def test_existing_metric_values_constrain_changes_to_the_subject_and_predicate(db):
    db.write({}, id="co", name="Company", type="company")
    rule = {"domain": "company", "range": "decimal", "min": "5"}
    db.write({"value": rule}, id="revenue", name="Revenue", type="predicate")
    db.write(
        {"value": {"s": "co", "p": "revenue", "value": "10"}}, id="amount", name="Reported", type="metric"
    )
    with pytest.raises(ValueError, match="amount: below minimum"):
        db.write({"value": rule | {"min": "13"}}, id="revenue", expected=1)
    with pytest.raises(ValueError, match="revenue: domain expects company"):
        db.write(type="person", id="co", expected=1)
    assert db.check()["ok"]
