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
        rdfs_label="标本",
        rdf_type="owl:Class",
    ).entity
    sub = db.write({"value": {"rdfs:subClassOf": [base.id]}}, id="rock", rdfs_label="岩石", rdf_type="owl:Class").entity
    a, b = [db.write({"value": {"count": 2}}, rdfs_label="花岗岩", rdf_type=sub.id).entity for _ in range(2)]
    assert a.id != b.id and db.read(a.id, raw=True).entity.content.value == {"count": 2}
    assert db.read(a.id, raw=True).entity == a
    with pytest.raises(ValueError):
        db.write({"value": {"count": "two"}}, rdfs_label="石英", rdf_type=sub.id)
    db.write(
        {"value": {"fields": {"count": {"meaning": "编号", "type": "text"}}}},
        id="sample",
        expected=base.rev,
    )
    db.write(id="rock", expected=sub.rev)
    assert db.read(a.id, view="types").rows[1]["fields"]["count"]["meaning"] == "件数"
    quartz = db.write({"value": {"count": "ABC"}}, rdfs_label="石英", rdf_type=sub.id).entity
    assert db.read(quartz.id, view="types").rows[1]["rev"] == 2
    with pytest.raises(ValueError, match="invalid count"):
        db.write(id=a.id, expected=a.rev)
    assert db.check()["ok"]


def test_statement_keeps_its_pinned_reference(db):
    db.write({"value": {}}, id="site", rdfs_label="site", rdf_type="station")
    db.write({"value": "雨量 20", "path": "rain.md"}, id="src", rdfs_label="src", rdf_type="entity")
    fields = {"s": "site", "value": 20, "unit": "mm", "period": "May", "q": {"scope": "field"}}
    rain = db.write({"value": fields}, id="rain", rdfs_label="降水", rdf_type="fact", dcterms_references=["src"]).entity
    assert rain.dcterms_references == (Reference("src", 1),)
    db.write({"value": "雨量 30"}, id="src", expected=1)
    assert db.read("rain").entity.dcterms_references == (Reference("src", 1),)
    assert db.read("src", rev=1).entity.content.value == "雨量 20"
    db.delete("src", expected=2)
    with pytest.raises(ValueError, match="deleted: src"):
        db.write({}, id="late", rdfs_label="late", rdf_type="note", dcterms_references=["src"])
    assert db.check()["ok"]


def test_existing_metric_values_constrain_changes_to_the_subject_and_predicate(db):
    db.write({}, id="co", rdfs_label="Company", rdf_type="company")
    db.write({"value": {"rdfs:domain": "company", "rdfs:range": "xsd:decimal"}}, id="revenue", rdf_type="owl:DatatypeProperty")
    (db.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <revenue> ; sh:class <company> ; sh:property [ sh:path <revenue> ; sh:minInclusive 5 ] .
""")
    db.write({"value": {"revenue": "10"}}, id="co", expected=1)
    with pytest.raises(ValueError, match="MinInclusiveConstraint"):
        db.write({"value": {"revenue": "4"}}, id="co", expected=2)
    with pytest.raises(ValueError, match="ClassConstraint"):
        db.write(rdf_type="person", id="co", expected=2)
    assert db.check()["ok"]
