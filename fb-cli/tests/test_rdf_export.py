import json

import pytest

from factbase_cli import Factbase


@pytest.fixture
def project(tmp_path):
    p = Factbase(tmp_path / "kb", actor="batch-e")
    p.init()
    return p


def obsolete_test_rdf_export_mapping_and_progressive_disclosure(project):
    p = project
    p.write("station", data={"title": "Station", "type": "asset"})
    p.observe(
        "Price",
        "station",
        "price",
        "12.50",
        {"type": "instant", "at": "2025-01-01"},
        "USD",
        "share",
        id="obs",
        expected=0,
    )
    p.link("obs", "station", "measures")
    result = p.rdf_export()
    assert result["namespace"] == "https://factbase.local/id/"
    assert "<https://factbase.local/id/obs>" in result["turtle"]
    assert "fb:revision 1" in result["turtle"]
    assert 'fb:value "12.50"' in result["turtle"]
    assert "fb:period" in result["turtle"]
    assert 'fb:_ends "[{\\"id\\":\\"obs\\"' in result["turtle"]
    assert '\\"id\\":\\"station\\"' in result["turtle"]
    assert "body" not in result["turtle"]


def obsolete_test_rdf_export_explicit_namespace_body_and_losses(project):
    p = project
    p.write("note", path="note.md", body="Long private body")
    p.write(
        "odd",
        data={"title": "Odd", "type": "node", "when": "2025-01-01", "missing": None},
    )
    result = p.rdf_export(namespace="https://example.test/fb", include_body=False)
    assert result["namespace"] == "https://example.test/fb/"
    assert "<https://example.test/fb/note>" in result["turtle"]
    assert "Long private body" not in result["turtle"]
    assert any(x["id"] == "note" and x["field"] == "body" for x in result["losses"])
    assert any(x["id"] == "odd" and x["field"] == "missing" for x in result["losses"])
    with_body = p.rdf_export(namespace="https://example.test/fb", include_body=True)
    assert "Long private body" in with_body["turtle"]


def obsolete_test_rdf_export_does_not_change_read_search(project):
    p = project
    p.put(
        "Alpha",
        "note",
        {"value": {"summary": "needle"}, "value_type": "record"},
        id="a",
        expected=0,
    )
    before = p.search("needle")
    p.rdf_export()
    after = p.search("needle")
    assert before == after
    assert p.read("a").entity.id == "a"


def obsolete_test_turtle_shape_is_parseable_without_rdf_dependency(project):
    p = project
    p.put(
        "Alpha",
        "note",
        {"value": {"amount": "1.20"}, "value_type": "record"},
        id="a",
        expected=0,
    )
    text = p.rdf_export(namespace="https://x/")["turtle"]
    lines = [
        line for line in text.splitlines() if line and not line.startswith("@prefix")
    ]
    assert all(line.endswith(" .") for line in lines)
    assert all(line.count("<") == line.count(">") for line in lines)
    json.dumps(p.rdf_export())
