"""Python values and their project revision envelopes."""

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any, Generic, Protocol, TypeVar, cast, runtime_checkable
from uuid import uuid4

from .records import dump, number, require

T = TypeVar("T")


def validate_confidence(value):
    if value is None:
        return
    try:
        parsed = Decimal(str(value))
    except (ValueError, TypeError):
        raise ValueError("confidence must be a number from 0 to 1") from None
    require(
        Decimal(0) <= parsed <= Decimal(1) and parsed.is_finite(),
        "confidence must be a number from 0 to 1",
    )


@runtime_checkable
class KnowledgeObject(Protocol[T]):
    @property
    def name(self) -> str: ...
    @property
    def id(self) -> str: ...
    @property
    def type(self) -> str: ...
    @property
    def rev(self) -> int: ...
    @property
    def content(self) -> "Content[T] | T | None": ...
    @property
    def evidence(self) -> tuple: ...
    @property
    def deleted(self) -> bool: ...
    @property
    def content_hash(self) -> str: ...


@dataclass(frozen=True)
class ObjectRef:
    id: str
    rev: int | None = None

    def __post_init__(self):
        require(
            isinstance(self.id, str)
            and self.id
            and (self.rev is None or type(self.rev) is int and self.rev > 0),
            "invalid object reference",
        )


def portable(value):
    if isinstance(value, Decimal):
        number(str(value))
        return str(value)
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, dict):
        require(all(isinstance(k, str) for k in value), "expected string keys")
        return {k: portable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple, set, frozenset)):
        items = [portable(v) for v in value]
        return sorted(items, key=dump) if isinstance(value, (set, frozenset)) else items
    require(
        type(value) is not float, "use Decimal or a decimal string instead of float"
    )
    require(
        type(value) in (str, int, bool, type(None)),
        f"unsupported content value: {type(value).__name__}",
    )
    return value


@dataclass(frozen=True)
class Content(Generic[T]):
    value: T | None = None
    expression: str | None = None
    format: str | None = None
    path: str | None = None
    value_type: str | None = None

    @property
    def medium(self):
        return "file" if self.path else "sqlite"

    @property
    def content_hash(self):
        """Hash canonical content only; storage paths are not content."""
        canonical = {
            key: value
            for key, value in {
                "value": self.value,
                "expression": self.expression,
                "format": self.format,
                "value_type": self.value_type,
            }.items()
            if value is not None
        }
        return hashlib.sha256(dump(canonical).encode("utf-8")).hexdigest()

    @property
    def native(self):
        decoder: Any = {
            "time": time.fromisoformat,
            "decimal": Decimal,
            "date": date.fromisoformat,
            "datetime": datetime.fromisoformat,
            "set": set,
        }.get(self.value_type)
        return decoder(self.value) if decoder and self.value is not None else self.value

    def __post_init__(self):
        if isinstance(self.value, (date, datetime, time)):
            object.__setattr__(self, "value_type", type(self.value).__name__)
        if isinstance(self.value, (set, frozenset)):
            object.__setattr__(self, "value_type", "set")
        if not isinstance(self.value, Decimal):
            object.__setattr__(self, "value", portable(self.value))
        if isinstance(self.value, Decimal):
            object.__setattr__(self, "value", str(self.value))
            object.__setattr__(self, "value_type", "decimal")
        require(
            self.value_type is None
            or isinstance(self.value_type, str)
            and self.value_type,
            "invalid value type",
        )
        if self.format == "markdown" and not self.path:
            require(isinstance(self.value, str), "expected Markdown text")
        if self.value_type is None:
            kind = {
                dict: "record",
                int: "integer",
                str: "text",
                bool: "boolean",
                list: "list",
            }
            object.__setattr__(
                self,
                "value_type",
                "decimal"
                if self.expression
                else kind.get(type(self.value), "bytes" if self.path else "null"),
            )
        expected = {
            "integer": int,
            "text": str,
            "boolean": bool,
            "list": list,
            "record": dict,
            "set": list,
            "datetime": str,
            "date": str,
            "time": str,
        }.get(self.value_type)
        if expected and not self.expression and not self.path:
            require(
                type(self.value) is expected,
                "invalid content type: " + str(self.value_type),
            )
            if self.value_type in ("date", "time", "datetime", "set"):
                _ = self.native
        if self.value_type == "decimal" and self.expression is None and not self.path:
            number(self.value)
        require(
            self.expression is None
            or (
                self.value is None
                and isinstance(self.expression, str)
                and self.expression.strip()
            ),
            "expected one expression or value",
        )


def file_locator(row):
    """The project-file position bound to a node or relation."""
    data = row["data"]
    return None if data.get("kind") == "evidence" else data.get("locator")


@dataclass(frozen=True)
class Entity(Generic[T]):
    name: str
    type: str
    content: Content[T] | T
    id: str = field(default_factory=lambda: uuid4().hex)
    rev: int = 0
    relations: dict = field(default_factory=dict)
    type_rev: int = 0
    evidence: tuple = ()
    deleted: bool = False
    confidence: str | int | None = None
    locator: dict | None = None

    @property
    def value(self):
        return cast(Content[T], self.content).native

    @property
    def content_hash(self):
        return cast(Content[T], self.content).content_hash

    def __post_init__(self):
        validate_confidence(self.confidence)
        if isinstance(self.type, Entity):
            require(self.type.type == "type", "expected type entity")
            object.__setattr__(self, "type", self.type.id)
        if not isinstance(self.content, Content):
            object.__setattr__(self, "content", Content(self.content))

    @classmethod
    def from_row(cls, row):
        data = row["data"]
        evidence = tuple(
            ObjectRef(k, data.get("evidence_revs", {}).get(k))
            for k in data.get("evidence", [])
        )
        value = row["body"] if row["body"] is not None else data.get("value")
        if "_fields" in data:
            value = {k: data[k] for k in data["_fields"]}
        elif row["value_type"] == "record":
            value = {
                k: v
                for k, v in data.items()
                if k
                not in ("title", "type", "relations", "value_type", "content_format")
                and not (k == "kind" and v == row["type"])
            }
        if isinstance(value, dict) and data.get("kind") in ("document", "evidence"):
            # Legacy PDF coordinates are JSON floats, not business quantities.
            if value.get("boxes"):
                value["boxes"] = [
                    [str(n) if isinstance(n, float) else n for n in box]
                    for box in value["boxes"]
                ]
            if value.get("region"):
                value["region"] = [
                    str(n) if isinstance(n, float) else n for n in value["region"]
                ]
        content = Content(
            value, data.get("expression"), row["format"], row["path"], row["value_type"]
        )
        if "_ends" in data:
            return Relation(
                row["id"],
                row["type"],
                *(ObjectRef(**ref) for ref in data["_ends"]),
                content,
                row["rev"],
                evidence,
                row["deleted"],
                data.get("valid_from"),
                data.get("valid_to"),
                data["category"],
                row["name"],
                data.get("confidence"),
                file_locator(row),
            )
        return Entity(
            row["name"],
            row["type"],
            content,
            row["id"],
            row["rev"],
            (row["meta"] | data).get("relations", {}),
            row["type_rev"],
            evidence,
            row["deleted"],
            data.get("confidence"),
            file_locator(row),
        )


@dataclass(frozen=True)
class Relation(Generic[T]):
    id: str
    type: str
    source: ObjectRef | str
    target: ObjectRef | str
    content: Content[T] | T | None = None
    rev: int = 0
    evidence: tuple = ()
    deleted: bool = False
    valid_from: str | None = None
    valid_to: str | None = None
    category: str = "semantic"
    name: str = ""
    confidence: str | int | None = None
    locator: dict | None = None

    def __post_init__(self):
        validate_confidence(self.confidence)
        if not self.name:
            object.__setattr__(self, "name", self.id)
        for side in ("source", "target"):
            ref = getattr(self, side)
            if isinstance(ref, str):
                object.__setattr__(self, side, ObjectRef(ref))
            require(isinstance(getattr(self, side), ObjectRef), "expected ObjectRef")
        if not isinstance(self.content, Content):
            object.__setattr__(self, "content", Content(self.content))

    @property
    def value(self):
        return cast(Content[T], self.content).native

    @property
    def content_hash(self):
        return cast(Content[T], self.content).content_hash

    @property
    def origin(self):
        return "automatic" if self.id.startswith("auto:") else "explicit"


class Fact(Entity):
    def __init__(
        self,
        name,
        subject=None,
        value=None,
        period=None,
        unit=None,
        evidence=None,
        *,
        qualifiers=None,
        predicate=None,
        **kwargs,
    ):
        data = {
            "s": subject,
            "value": value,
            "period": period,
            "unit": unit,
            "evidence": evidence,
            "q": qualifiers,
        }
        if predicate:
            data["p"] = predicate
        super().__init__(
            name, "fact", {k: v for k, v in data.items() if v is not None}, **kwargs
        )
