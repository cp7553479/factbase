import pytest
from factbase_cli import Factbase


@pytest.fixture
def project(tmp_path):
    p = Factbase(tmp_path / "kb", actor="batch-f")
    p.init()
    p.write({"value": {"summary": "first candidate", "secret": "hidden"}}, id="a", name="Alpha", type="note")
    p.write({"value": {"summary": "second candidate"}}, id="b", name="Beta", type="asset")
    p.write({"value": "PRIVATE LONG BODY " * 100, "path": "long.md"}, id="long", name="long", type="entity")
    p.add("a", "related", "b")
    return p


def test_find_filters_and_does_not_leak_body(project):
    result = project.find("candidate", field="summary")
    assert [item["id"] for item in result["items"]] == ["a", "b"]
    assert all("body" not in item and "secret" not in item for item in result["items"])
    assert "PRIVATE LONG BODY" not in str(project.find()["items"])
    assert not project.find("PRIVATE LONG BODY", field="name")["items"]
    assert project.read("long").entity.id == "long"


def test_property_filter_and_pagination(project):
    page = project.find(type="note", where={"secret": "hidden"})
    assert [row["id"] for row in page["items"]] == ["a"]
    page = project.find("candidate", limit=1)
    assert page["next_offset"] == 1
    assert project.find("candidate", offset=1, limit=1)["items"][0]["id"] == "b"
