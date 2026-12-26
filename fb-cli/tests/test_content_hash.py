from factbase_cli.entity import Content, Entity, Reference
from factbase_cli.projections.views import public


def test_content_hash_excludes_metadata():
    first = Entity("x", "note", Content("hello"), id="a", rev=1)
    second = Entity(
        "renamed",
        "note",
        Content("hello"),
        id="a",
        rev=9,
        dcterms_references=(Reference("e"),),
    )
    assert first.content_hash == second.content_hash
    assert public(second)["content_hash"] == first.content_hash

def test_content_hash_is_distinct_from_file_path_metadata():
    assert (
        Content("hello", path="one.md").content_hash
        == Content("hello", path="two.md").content_hash
    )
