import json

import pytest

from factbase_cli.contracts import (
    ConnectorManifest,
    ConnectorRegistry,
    ExecutionTrace,
    NoopConnector,
    ReviewRecord,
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
        ReviewRecord.from_dict({"id": "r", "target": "", "revision": 1, "kind": "comment", "body": "x"})
