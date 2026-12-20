"""Small, offline protocol objects for connectors, policy hooks and evaluation.

These protocols deliberately do not enforce authorization or perform network I/O.
"""

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Protocol


@dataclass(frozen=True)
class ConnectorManifest:
    name: str
    version: str = "1"
    source_of_truth: str = "external"
    capabilities: tuple[str, ...] = ("read",)
    sandbox: bool = True
    budget: int = 100


class ConnectorAdapter(Protocol):
    manifest: ConnectorManifest

    def read(
        self, resource: str, *, fields: tuple[str, ...] = (), budget: int = 1
    ) -> dict:
        """Return a bounded projection; never copy an entire source."""


class ConnectorRegistry:
    def __init__(self):
        self._items: dict[str, ConnectorAdapter] = {}

    def register(self, adapter: ConnectorAdapter) -> None:
        name = adapter.manifest.name
        if name in self._items:
            raise ValueError("connector already registered: " + name)
        self._items[name] = adapter

    def get(self, name: str) -> ConnectorAdapter | None:
        return self._items.get(name)

    def manifests(self) -> list[ConnectorManifest]:
        return [item.manifest for item in self._items.values()]

    def read(
        self, name: str, resource: str, *, fields: tuple[str, ...] = (), budget: int = 1
    ) -> dict:
        adapter = self.get(name)
        if adapter is None:
            raise ValueError(f"unknown connector: {name}")
        if budget < 0 or budget > adapter.manifest.budget:
            raise ValueError(f"connector budget exceeds manifest: {name}")
        return adapter.read(resource, fields=fields, budget=budget)


class NoopConnector:
    manifest = ConnectorManifest("noop", source_of_truth="none", capabilities=())

    def read(
        self, resource: str, *, fields: tuple[str, ...] = (), budget: int = 1
    ) -> dict:
        return {
            "resource": resource,
            "fields": list(fields),
            "items": [],
            "truncated": False,
        }


@dataclass(frozen=True)
class OperationContext:
    operation: str
    resource: str | None = None
    principal: str | None = None
    context: dict[str, Any] = field(default_factory=dict)


class PolicyHooks:
    """No-op before/after policy boundary; subclasses may observe or enforce."""

    def before(self, operation: OperationContext) -> OperationContext:
        return operation

    def after(self, operation: OperationContext, result: Any) -> Any:
        return result


@dataclass(frozen=True)
class ReviewRecord:
    id: str
    target: str
    revision: int | None
    kind: str
    body: str
    actor: str | None = None
    status: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, value: dict[str, Any]) -> "ReviewRecord":
        required = ("id", "target", "revision", "kind", "body")
        missing = [key for key in required if key not in value]
        if missing:
            raise ValueError("review missing fields: " + ", ".join(missing))
        if not value["target"]:
            raise ValueError("review target is required")
        return cls(
            *(value[key] for key in required), value.get("actor"), value.get("status")
        )


@dataclass(frozen=True)
class EvaluationTask:
    id: str
    level: str
    input: dict[str, Any]
    budget: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ExecutionTrace:
    task_id: str
    steps: tuple[dict[str, Any], ...] = ()
    evidence_refs: tuple[dict[str, Any], ...] = ()
    budget: dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def serialize(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True)

    @classmethod
    def replay(cls, payload: str | dict[str, Any]) -> "ExecutionTrace":
        value = json.loads(payload) if isinstance(payload, str) else payload
        return cls(
            value["task_id"],
            tuple(value.get("steps", ())),
            tuple(value.get("evidence_refs", ())),
            dict(value.get("budget", {})),
        )


class ScoringHook(Protocol):
    def score(self, task: EvaluationTask, trace: ExecutionTrace) -> dict[str, Any]: ...
