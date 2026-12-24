"""The six RDFLib graph operations, bounded traversal and evidence."""

import re
from itertools import islice
from uuid import uuid4

from ..persistence.triples import COLUMNS, key, uri
from ..projections import navigation
from ..reasoning import rules
from ..reasoning.graph import walk
from ..records import require
from ..runtime.dispatch import operation
from ..store import ID
from .helpers import save


def _term(value):
    require(value is None or isinstance(value, str) and re.fullmatch(ID, value), "expected a Factbase ID")
    return uri(value)


def _page(items, offset, limit):
    require(offset >= 0 and 1 <= limit <= 1000, "invalid pagination")
    page = list(islice(items, offset, offset + limit + 1))
    more = len(page) > limit
    return {
        "items": page[:limit],
        "offset": offset,
        "limit": limit,
        "truncated": more,
        "next_offset": offset + limit if more else None,
    }


class RelationsOperations:
    @operation("write")
    def add(self, subject: str, predicate: str, object: str):
        """Add a directed triple between two live entity IDs. Returns added=1 or 0 for a duplicate."""
        triple = tuple(map(_term, (subject, predicate, object)))
        require(None not in triple, "add requires subject, predicate and object")
        before = self.db.total_changes
        self.graph.add(triple)
        added = self.db.total_changes - before
        if added:
            rules.added(self, subject, predicate, object)
        return {"added": added}

    @operation("write")
    def remove(
        self,
        *,
        subject: str | None = None,
        predicate: str | None = None,
        object: str | None = None,
    ):
        """Remove matching triples and return the number removed. Omitted positions are wildcards. With no filters this clears the graph."""
        before = self.db.total_changes
        self.graph.remove(tuple(map(_term, (subject, predicate, object))))
        return {"removed": self.db.total_changes - before}

    @operation()
    def triples(
        self,
        *,
        subject: str | None = None,
        predicate: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ):
        """List matching subject, predicate and object IDs. Omit any position to match all values there."""
        matches = self.graph.triples(tuple(map(_term, (subject, predicate, object))))
        return _page((dict(zip(COLUMNS, map(key, triple))) for triple in matches), offset, limit)

    @operation()
    def subjects(
        self,
        *,
        predicate: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ):
        """List distinct subject IDs for the given predicate and/or object."""
        return _page(map(key, self.graph.subjects(_term(predicate), _term(object), unique=True)), offset, limit)

    @operation()
    def predicates(
        self,
        *,
        subject: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ):
        """List distinct predicates connecting the given subject and/or object."""
        return _page(map(key, self.graph.predicates(_term(subject), _term(object), unique=True)), offset, limit)

    @operation()
    def objects(
        self,
        *,
        subject: str | None = None,
        predicate: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ):
        """List distinct object IDs for the given subject and/or predicate."""
        return _page(map(key, self.graph.objects(_term(subject), _term(predicate), unique=True)), offset, limit)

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
        return walk(self, source, direction, relation, None, depth, limit, budget, target)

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
            isinstance(locator if locator is not None else {}, dict) and isinstance(metadata if metadata is not None else {}, dict),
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
