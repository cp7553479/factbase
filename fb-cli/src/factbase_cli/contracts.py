"""Small, offline protocol objects for connectors, policy hooks and evaluation.

These protocols deliberately do not enforce authorization or perform network I/O.
"""

import json
import re
import sqlite3
from dataclasses import asdict, dataclass, field
from pathlib import Path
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

    def describe(self, resource: str = "") -> dict: ...

    def query(self, statement: str, *, budget: int = 20) -> dict: ...


class SQLiteConnector:
    """Built-in, local-only connector; it never writes or creates a database."""

    manifest = ConnectorManifest(
        "sqlite", capabilities=("describe", "query"), budget=100
    )

    def __init__(self, path: str | Path):
        self.path = Path(path).resolve()

    def _connect(self):
        if not self.path.is_file() or self.path != self.path.resolve():
            raise ValueError("invalid SQLite source")
        db = sqlite3.connect(self.path.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        return db

    def read(
        self, resource: str, *, fields: tuple[str, ...] = (), budget: int = 1
    ) -> dict:
        if budget < 1 or budget > self.manifest.budget:
            raise ValueError("connector budget out of range")
        projection = (
            "*"
            if not fields
            else ", ".join('"' + field.replace('"', '""') + '"' for field in fields)
        )
        return self.query(
            "select " + projection + ' from "' + resource.replace('"', '""') + '"',
            budget=budget,
        )

    def describe(self, resource: str = "") -> dict:
        with self._connect() as db:
            tables = db.execute(
                "select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name"
            ).fetchall()
            names = [row[0] for row in tables]
            if resource and resource not in names:
                raise ValueError("unknown SQLite table: " + resource)
            selected = [resource] if resource else names
            return {
                "source": str(self.path),
                "tables": [
                    {
                        "name": name,
                        "columns": [
                            dict(row)
                            for row in db.execute(
                                "pragma table_info("
                                + '"'
                                + name.replace('"', '""')
                                + '"'
                                + ")"
                            )
                        ],
                    }
                    for name in selected
                ],
            }

    def query(self, statement: str, *, budget: int = 20) -> dict:
        if not isinstance(statement, str) or not statement.strip().lower().startswith(
            "select"
        ):
            raise ValueError("SQLite connector only accepts SELECT queries")
        if budget < 1 or budget > self.manifest.budget:
            raise ValueError("connector budget out of range")
        if re.search(r";\s*\S", statement):
            raise ValueError("multiple SQLite statements are not allowed")
        with self._connect() as db:
            cursor = db.execute(statement)
            columns = [item[0] for item in cursor.description or ()]
            rows = [dict(zip(columns, row)) for row in cursor.fetchmany(budget + 1)]
        return {
            "columns": columns,
            "items": rows[:budget],
            "truncated": len(rows) > budget,
        }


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

    def describe(self, name: str, resource: str = "") -> dict:
        adapter = self.get(name)
        if adapter is None:
            raise ValueError(f"unknown connector: {name}")
        return adapter.describe(resource)

    def query(self, name: str, statement: str, *, budget: int = 20) -> dict:
        adapter = self.get(name)
        if adapter is None:
            raise ValueError(f"unknown connector: {name}")
        if budget < 1 or budget > adapter.manifest.budget:
            raise ValueError(f"connector budget exceeds manifest: {name}")
        return adapter.query(statement, budget=budget)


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

    def describe(self, resource: str = "") -> dict:
        return {"source": "none", "tables": []}

    def query(self, statement: str, *, budget: int = 20) -> dict:
        if budget < 1 or budget > self.manifest.budget:
            raise ValueError("connector budget out of range")
        raise ValueError("noop connector does not execute queries")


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
