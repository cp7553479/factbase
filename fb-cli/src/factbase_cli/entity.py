"""Python values and their project revision envelopes."""

import hashlib
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal, InvalidOperation
from typing import Any, Generic, Protocol, TypeVar, cast, runtime_checkable
from uuid import uuid4

from .records import dump, is_id, number, require

T = TypeVar("T")

# Stored keys that describe a node instead of being part of its value.
ENVELOPE = frozenset(("rdfs:label", "rdf:type", "value_type", "content_format", "dcterms:references", "confidence"))


def validate_confidence(value):
    if value is None:
        return
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("confidence must be a number from 0 to 1") from None
    require(
        Decimal(0) <= parsed <= Decimal(1) and parsed.is_finite(),
        "confidence must be a number from 0 to 1",
    )


@runtime_checkable
class KnowledgeObject(Protocol[T]):
    @property
    def rdfs_label(self) -> str: ...
    @property
    def id(self) -> str: ...
    @property
    def rdf_type(self) -> str: ...
    @property
    def rev(self) -> int: ...
    @property
    def content(self) -> "Content[T] | T | None": ...
    @property
    def dcterms_references(self) -> tuple: ...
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


@dataclass(frozen=True)
class Reference(ObjectRef):
    """A reference to a whole node, optionally pinned, with a free note and source position."""

    note: str | None = None
    locator: dict | None = None

    def __post_init__(self):
        super().__post_init__()
        require(
            is_id(self.id) and (self.note is None or isinstance(self.note, str)) and (self.locator is None or isinstance(self.locator, dict)),
            "invalid reference",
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
                kind.get(type(self.value), "bytes" if self.path else "null"),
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
        if expected and not self.path:
            require(
                type(self.value) is expected,
                "invalid content type: " + str(self.value_type),
            )
            if self.value_type in ("date", "time", "datetime", "set"):
                _ = self.native
        if self.value_type == "decimal" and not self.path:
            number(self.value)


@dataclass(frozen=True)
class Entity(Generic[T]):
    rdfs_label: str
    rdf_type: str
    content: Content[T] | T
    id: str = field(default_factory=lambda: uuid4().hex)
    rev: int = 0
    type_rev: int = 0
    dcterms_references: tuple = ()
    deleted: bool = False
    confidence: str | int | None = None

    @property
    def value(self):
        return cast(Content[T], self.content).native

    @property
    def content_hash(self):
        return cast(Content[T], self.content).content_hash

    def __post_init__(self):
        validate_confidence(self.confidence)
        if isinstance(self.rdf_type, Entity):
            require(self.rdf_type.rdf_type == "owl:Class", "expected type entity")
            object.__setattr__(self, "rdf_type", self.rdf_type.id)
        if not isinstance(self.content, Content):
            object.__setattr__(self, "content", Content(self.content))

    @classmethod
    def from_row(cls, row):
        data = row["data"]
        references = tuple(
            Reference(ref["id"], ref.get("rev"), ref.get("note"), ref.get("locator"))
            for ref in data.get("dcterms:references", [])
        )
        value = row["body"] if row["body"] is not None else data.get("value")
        value_type = row["value_type"]
        if value_type == "record" or (not row["path"] and "value" not in data):
            value_type = "record"
            value = {k: v for k, v in data.items() if k not in ENVELOPE and not (k == "kind" and v == row["rdf:type"])}
        content = Content(value, row["format"], row["path"], value_type)
        return Entity(
            row["rdfs:label"],
            row["rdf:type"],
            content,
            row["id"],
            row["rev"],
            row["type_rev"],
            references,
            row["deleted"],
            data.get("confidence"),
        )
