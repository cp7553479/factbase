"""Search results, policy hooks and review records."""

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(frozen=True)
class SearchHit:
    """Small, JSON-ready search result shared by document and catalog search."""

    id: str
    rev: int
    name: str
    type: str
    ref: str
    resource_ref: str
    path: str
    virtual: str
    source_kind: str | None = None
    snippet: str | None = None
    locator: str | None = None
    match_start: int | None = None
    match_end: int | None = None
    refreshed_at: str | None = None
    extras: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result.pop("extras", None)
        result.update(self.extras)
        return result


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
