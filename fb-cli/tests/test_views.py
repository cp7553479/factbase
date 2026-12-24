import pytest

from factbase_cli import Factbase


@pytest.fixture
def project(tmp_path):
    p = Factbase(tmp_path / "kb", actor="batch-f")
    p.init()
    p.put(
        "Alpha",
        "note",
        {
            "value": {"summary": "first candidate", "secret": "hidden"},
            "value_type": "record",
        },
        id="a",
        expected=0,
    )
    p.put(
        "Beta",
        "asset",
        {"value": {"summary": "second candidate"}, "value_type": "record"},
        id="b",
        expected=0,
    )
    p.put("long", "entity", {"value": "PRIVATE LONG BODY " * 100, "path": "long.md"}, id="long")
    p.add("a", "related", "b")
    return p


def test_schema_and_allowlists(project):
    schema = project.view_schema("summary")
    assert schema["read_only"] is True
    assert schema["fields"] == ["name", "summary", "id", "type", "ref"]
    with pytest.raises(ValueError, match="unknown view"):
        project.view_schema("relation")
    rows = project.view_query("entity")["items"]
    assert rows and all(
        set(row) <= {"name", "summary", "id", "type", "ref"} for row in rows
    )
    assert project.triples()["items"] == [{"subject": "a", "predicate": "related", "object": "b"}]


def test_discover_filters_and_does_not_leak_body(project):
    result = project.discover("candidate")
    assert [item["id"] for item in result["items"]] == ["a", "b"]
    assert all("body" not in item and "secret" not in item for item in result["items"])
    assert "PRIVATE LONG BODY" not in str(project.discover()["items"])
    assert not project.find("PRIVATE LONG BODY", field="name")["items"]
    assert project.read("long").entity.id == "long"


def test_view_query_pagination_depth_budget_and_unknown(project):
    page = project.view_query("summary", limit=1)
    assert page["truncated"] is True
    assert page["next_offset"] == 1
    assert project.view_query("summary", offset=1, limit=1)["items"]
    bounded = project.view_query("summary", budget=1)
    assert bounded["budget"] == 1 and bounded["truncated"] is True
    with pytest.raises(ValueError, match="depth"):
        project.view_query("summary", depth=1)
    with pytest.raises(ValueError, match="unknown view"):
        project.view_schema("missing")
    with pytest.raises(ValueError, match="unknown view"):
        project.discover(view="missing")
