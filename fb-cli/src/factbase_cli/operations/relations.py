"""Grouped relations operations."""

from dataclasses import asdict
from uuid import uuid4

from ..entity import Content, ObjectRef, validate_confidence
from ..projections import navigation
from ..reasoning import entailment
from ..reasoning.graph import walk
from ..reasoning.rules import derive
from ..records import require
from ..runtime.dispatch import operation
from .helpers import attach, edge, save


class RelationsOperations:
    @operation("write", entity_write=True)
    def relate(
        self,
        id: str,
        type: str,
        source: str,
        target: str,
        *,
        name: str | None = None,
        content: dict | None = None,
        source_rev: int | None = None,
        target_rev: int | None = None,
        expected: int = 0,
        evidence: list | None = None,
        valid_from: str | None = None,
        valid_to: str | None = None,
        category: str = "semantic",
        reason: str | None = None,
        confidence: str | None = None,
    ):
        """Save a relation by ID. Omit endpoint revisions for live references."""
        require(not self.rows.get(id, {}).get("deleted"), "recover first")
        require(
            type not in ("type", "evidence", "predicate", "formula", "okf"),
            "reserved predicate",
        )
        refs = [ObjectRef(source, source_rev), ObjectRef(target, target_rev)]
        for ref in refs:
            self.get(ref.id, ref.rev)
        c = Content(**(content or {}))
        validate_confidence(confidence)
        require(
            not c.path and category in ("semantic", "dependency", "reference"),
            "invalid relation content or category",
        )
        data = dict(c.value) if c.value_type == "record" else {"value": c.value}
        require(
            not data.keys()
            & {
                "_ends",
                "_fields",
                "content_format",
                "type",
                "kind",
                "category",
                "valid_from",
                "valid_to",
                "expression",
                "value_type",
                "evidence",
                "evidence_revs",
                "confidence",
            },
            "reserved relation field",
        )
        if c.value_type == "record":
            data["_fields"] = sorted(data)
        if c.expression:
            data = {"expression": c.expression}
        if c.format:
            data["content_format"] = c.format
        if confidence is not None:
            data["confidence"] = str(confidence)
        if name is not None:
            require(isinstance(name, str) and name.strip(), "invalid relation name")
            if name != id:
                require("title" not in data, "reserved relation title")
                data["title"] = name
        data.update(
            _ends=[asdict(ref) for ref in refs],
            type=type,
            value_type=c.value_type,
            category=category,
            valid_from=valid_from,
            valid_to=valid_to,
        )
        attach(data, evidence)
        return save(self, id, data, None, None, expected)

    @operation()
    def infer(
        self,
        id: str,
        *,
        relation: str | None = None,
        impact: bool = False,
        valid_at: str | None = None,
        budget: int = 100,
        as_of: str | None = None,
    ):
        """Derive inverse, symmetric or transitive links, or follow reverse impact."""
        return derive(self, id, relation, impact, valid_at, budget)

    @operation()
    def reason(self, *, budget: int = 500, depth: int = 3, explain: bool = False):
        """Compute bounded RDFS/OWL-style logical entailment over the graph."""
        return entailment.reason(self, budget=budget, depth=depth, explain=explain)

    @operation("write")
    def link(
        self,
        source: str,
        target: str,
        relation: str,
        *,
        pin: int = 0,
        expected: int = 0,
    ):
        """Add a typed directed edge."""
        return edge(self, source, target, relation, False, pin, expected)

    @operation("write")
    def unlink(
        self,
        source: str,
        target: str,
        relation: str,
        *,
        pin: int = 0,
        expected: int = 0,
    ):
        """Tombstone a manual edge."""
        return edge(self, source, target, relation, True, pin, expected)

    @operation()
    def path(
        self,
        source: str,
        target: str,
        *,
        direction: str = "both",
        relation: str | None = None,
        depth: int = 20,
        limit: int = 100,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Find a shortest bounded path."""
        self.get(target)
        return walk(
            self, source, direction, relation, None, depth, limit, budget, target
        )

    @operation()
    def trace(
        self,
        id: str,
        *,
        direction: str = "both",
        relation: str | None = None,
        kind: str | None = None,
        depth: int = 5,
        limit: int = 100,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Traverse dependencies or consumers."""
        return walk(self, id, direction, relation, kind, depth, limit, budget)

    @operation("write", entity_write=True)
    def cite(
        self,
        source: str,
        *,
        locator: dict | None = None,
        metadata: dict | None = None,
        id: str | None = None,
    ):
        """Capture an independent URL or pinned object citation with locator and collection metadata."""
        require(
            isinstance(locator if locator is not None else {}, dict)
            and isinstance(metadata if metadata is not None else {}, dict),
            "invalid citation",
        )
        citation = {
            "kind": "evidence",
            "title": source,
            "collected": self.timestamp,
            "metadata": metadata or {},
            "locator": locator or {},
        }
        if source.startswith("@"):
            key, rev = navigation.resolve(self, source)
            citation.update(source=key, source_rev=rev)
        else:
            citation.update(url=source)
        return save(self, uuid4().hex if id is None else id, citation, None, None, 0)
