from factbase_cli.entity import Content, Entity, ObjectRef, Relation
from factbase_cli.projections.views import public


def test_content_hash_excludes_metadata_and_relation_endpoints():
    first = Entity("x", "note", Content("hello"), id="a", rev=1)
    second = Entity(
        "renamed",
        "note",
        Content("hello"),
        id="a",
        rev=9,
        relations={"related": "b"},
        evidence=(ObjectRef("e"),),
    )
    assert first.content_hash == second.content_hash
    assert public(second)["content_hash"] == first.content_hash

    relation_a = Relation("r", "related", "a", "b", Content({"weight": 1}), rev=1)
    relation_b = Relation("r", "related", "b", "c", Content({"weight": 1}), rev=4)
    assert relation_a.content_hash == relation_b.content_hash


def test_content_hash_is_distinct_from_file_path_metadata():
    assert (
        Content("hello", path="one.md").content_hash
        == Content("hello", path="two.md").content_hash
    )
