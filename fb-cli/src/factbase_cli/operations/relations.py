"""The six RDFLib graph operations, bounded traversal and evidence."""

from uuid import uuid4

from ..persistence.triples import COLUMNS, key, uri
from ..projections import catalog, navigation
from ..projections.triples import background, backgrounds, bounds, page
from ..reasoning import rules
from ..reasoning.graph import walk
from ..records import require
from ..runtime.dispatch import operation
from ..store import is_id
from .helpers import save


def _term(value):
    require(value is None or is_id(value), "expected a Factbase ID")
    return uri(value)


def _matches(store, pattern, phrase):
    """Union exact RDF term matches without counting a triple in two positions."""
    if not phrase:
        yield from store.graph.triples(pattern)
        return
    require(phrase.strip(), "expected a nonblank triple term")
    terms = {uri(row["id"]) for row in navigation.named(store, phrase)}
    if is_id(phrase):
        terms.add(uri(phrase))
    if any(term in terms for term in pattern):
        yield from store.graph.triples(pattern)
        return
    for pos, bound in enumerate(pattern):
        if bound is not None:
            continue
        for term in sorted(terms):
            selected = pattern[:pos] + (term,) + pattern[pos + 1 :]
            for match in store.graph.triples(selected):
                if terms.isdisjoint(match[:pos]):
                    yield match


def _hits(store, items, offset, limit, edge_offset, edge_limit, *, triples=False):
    bounds(offset, limit)
    bounds(edge_offset, edge_limit)
    result = page(items, offset, limit)
    ids = result["items"]
    if triples:
        ids = dict.fromkeys(row[side] for row in ids for side in ("subject", "object"))
    nodes = {}
    missing = []
    for id in ids:
        row = store.rows.live(id)
        if row is None:
            missing.append(id)
        else:
            nodes[id] = row
    edges = backgrounds(store, nodes, edge_offset, edge_limit)
    result.update(nodes={id: catalog.node(row, edges[id]) for id, row in nodes.items()}, missing=missing)
    return result


def _traverse(store, key, direction, relation, kind, depth, limit, budget, edge_offset, edge_limit, goal=None):
    bounds(edge_offset, edge_limit)
    result = walk(store, key, direction, relation, kind, depth, limit, budget, goal)
    result["nodes"] = [catalog.node(row, background(view, row["id"], edge_offset, edge_limit)) for view, row in result["nodes"]]
    return result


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
        phrase: str = "",
        *,
        subject: str | None = None,
        predicate: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
    ):
        """List directed triples and their endpoint nodes. Combine exact ID filters or omit all for the graph. A positional term matches an ID, name or alias in any position. Page node edges separately."""
        pattern = tuple(map(_term, (subject, predicate, object)))
        rows = (dict(zip(COLUMNS, map(key, triple))) for triple in _matches(self, pattern, phrase))
        return _hits(self, rows, offset, limit, edge_offset, edge_limit, triples=True)

    @operation()
    def subjects(
        self,
        *,
        predicate: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
    ):
        """List distinct source IDs and their nodes for a predicate and/or object. Page node edges separately."""
        ids = self.graph.subjects(_term(predicate), _term(object), unique=True)
        return _hits(self, map(key, ids), offset, limit, edge_offset, edge_limit)

    @operation()
    def predicates(
        self,
        *,
        subject: str | None = None,
        object: str | None = None,
        offset: int = 0,
        limit: int = 50,
    ):
        """Group directed matches by predicate ID. Each count covers distinct subjects and objects matching the supplied filters."""
        bounds(offset, limit)
        s, o = _term(subject), _term(object)
        ids = self.graph.predicates(s, o, unique=True)
        result = page(map(key, ids), offset, limit)
        result["counts"] = {predicate: self.graph.store.counts(s, uri(predicate), o) for predicate in result["items"]}
        return result

    @operation()
    def objects(
        self,
        *,
        subject: str | None = None,
        predicate: str | None = None,
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
    ):
        """List distinct target IDs and their nodes for a subject and/or predicate. Page node edges separately."""
        ids = self.graph.objects(_term(subject), _term(predicate), unique=True)
        return _hits(self, map(key, ids), offset, limit, edge_offset, edge_limit)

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
        edge_offset: int = 0,
        edge_limit: int = 20,
        as_of: str | None = None,
    ):
        """Return one shortest path, its directed edges and nodes. Set direction to out, in or both. Check truncated before concluding no path exists."""
        self.get(target)
        return _traverse(self, source, direction, relation, None, depth, limit, budget, edge_offset, edge_limit, target)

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
        edge_offset: int = 0,
        edge_limit: int = 20,
        as_of: str | None = None,
    ):
        """Traverse triples and derived references breadth first. Bound the walk by depth, node limit and edge budget."""
        return _traverse(self, id, direction, relation, kind, depth, limit, budget, edge_offset, edge_limit)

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
