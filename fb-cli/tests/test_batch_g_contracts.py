from factbase_cli.contracts import (
    ConnectorManifest,
    ConnectorRegistry,
    EvaluationTask,
    ExecutionTrace,
    NoopConnector,
    OperationContext,
    PolicyHooks,
    ReviewRecord,
)


def test_noop_connector_is_bounded_and_registry_is_declarative():
    registry = ConnectorRegistry()
    registry.register(NoopConnector())
    assert registry.manifests() == [
        ConnectorManifest("noop", source_of_truth="none", capabilities=())
    ]
    assert registry.get("noop").read("authority:item", fields=("name",)) == {
        "resource": "authority:item",
        "fields": ["name"],
        "items": [],
        "truncated": False,
    }


def test_policy_hook_is_compatible_noop_and_records_context():
    operation = OperationContext("read", "entity:a#2", "agent", {"budget": 4})
    hooks = PolicyHooks()
    assert hooks.before(operation) == operation
    assert hooks.after(operation, {"id": "a"}) == {"id": "a"}


def test_review_is_revision_bound_and_evaluation_trace_replayable():
    review = ReviewRecord("r1", "entity:a", 2, "comment", "check value", "human")
    task = EvaluationTask("t1", "L2", {"id": "a"}, {"steps": 3})
    trace = ExecutionTrace(
        "t1",
        ({"operation": "read", "resource": "a#2"},),
        ({"id": "e1", "rev": 1},),
        {"steps": 1},
    )
    assert review.revision == 2 and review.target == "entity:a"
    assert task.level in {"L0", "L1", "L2", "L3"}
    assert trace.task_id == task.id and trace.evidence_refs[0]["rev"] == 1
