import json

import pytest

from factbase_cli.contracts import (
    ConnectorRegistry,
    ExecutionTrace,
    NoopConnector,
    ReviewRecord,
    SQLiteConnector,
)


def test_registry_is_offline_and_bounded():
    registry = ConnectorRegistry()
    registry.register(NoopConnector())
    assert registry.read("noop", "remote://x")["items"] == []
    with pytest.raises(ValueError, match="unknown connector"):
        registry.read("missing", "x")


def test_review_binding_and_trace_replay():
    review = ReviewRecord("r1", "entity-1", 3, "approval", "ok")
    assert ReviewRecord.from_dict(review.to_dict()) == review
    trace = ExecutionTrace("task", ({"op": "read"},), ({"ref": "@x#1"},), {"steps": 1})
    assert ExecutionTrace.replay(trace.serialize()) == trace
    assert json.loads(trace.serialize())["task_id"] == "task"


def test_review_requires_target():
    with pytest.raises(ValueError, match="target"):
        ReviewRecord.from_dict(
            {"id": "r", "target": "", "revision": 1, "kind": "comment", "body": "x"}
        )


def test_sqlite_connector_projects_fields_and_bounds_rows(tmp_path):
    import sqlite3

    path = tmp_path / "source.sqlite"
    with sqlite3.connect(path) as db:
        db.execute("create table facts (id text, body text)")
        db.executemany("insert into facts values (?, ?)", [("a", "A"), ("b", "B")])
    connector = SQLiteConnector(path)
    result = connector.read("facts", fields=("id",), budget=1)
    assert result["columns"] == ["id"]
    assert result["items"] == [{"id": "a"}]
    assert result["truncated"] is True
    with pytest.raises(ValueError, match="budget"):
        connector.read("facts", budget=101)


def test_registry_query_enforces_manifest_and_noop_protocol():
    registry = ConnectorRegistry()
    registry.register(NoopConnector())
    assert registry.describe("noop")["tables"] == []
    with pytest.raises(ValueError, match="manifest"):
        registry.query("noop", "select 1", budget=101)
    with pytest.raises(ValueError, match="does not execute"):
        registry.query("noop", "select 1")
