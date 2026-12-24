"""Operation policy hooks."""

from dataclasses import dataclass, field
from typing import Any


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
