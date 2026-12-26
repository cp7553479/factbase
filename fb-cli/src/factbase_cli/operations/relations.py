"""Directed relations, references and bounded traversal."""

from ..persistence.references import cites, sources, targets
from ..persistence.triples import COLUMNS
from ..vocabulary import key, uri
from ..projections import catalog, navigation
from ..projections.triples import background, backgrounds, bounds, page
from ..reasoning import entailment, rules
from ..reasoning.graph import walk
from ..records import is_id, require
from ..runtime.dispatch import operation

POSITIONS = ("subject", "predicate", "object")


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


def _hits(store, items, offset, limit, edge_offset, edge_limit, position=None):
    bounds(offset, limit)
    bounds(edge_offset, edge_limit)
    result = page(items, offset, limit)
    ids = result["items"] if position else dict.fromkeys(row[side] for row in result["items"] for side in ("subject", "object"))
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


def _linked(store, id, direction, limit, offset, rev, listed):
    """Page one direction of a node's mentions or references in the selected view."""
    bounds(offset, limit)
    require(direction in ("out", "in"), "expected out or in")
    id, rev, _, _ = navigation.select(store, id, rev)
    row = store.get(id, rev)
    if rev is not None:
        store.freeze(row)
    items = list(listed(row, id))
    return {"items": items[:limit], "next_offset": offset + limit if len(items) > limit else None}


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
        semantic: bool = False,
        distinct: str | None = None,
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
    ):
        """List directed triples and endpoint nodes. Filter by exact IDs or list the graph. distinct returns the unique IDs at one position with counts per predicate. A positional term matches an ID, name or alias anywhere."""
        require(distinct in (None, *POSITIONS), "invalid distinct: use subject, predicate or object")
        pattern = tuple(map(_term, (subject, predicate, object)))
        if semantic:
            bounds(offset, limit)
            require(not phrase and distinct is None, "semantic statements use exact filters")
            return page(entailment.query(self, subject, predicate, object), offset, limit)
        if distinct and not phrase:
            items = self.graph.store.positions(distinct, pattern)
        else:
            items = (dict(zip(COLUMNS, map(key, triple))) for triple in _matches(self, pattern, phrase))
            if distinct:
                items = dict.fromkeys(row[distinct] for row in items)
        result = _hits(self, items, offset, limit, edge_offset, edge_limit, distinct)
        if distinct == "predicate":
            result["counts"] = {predicate: self.graph.store.counts(pattern[0], uri(predicate), pattern[2]) for predicate in result["items"]}
        return result

    @operation()
    def cite(
        self,
        id: str,
        *,
        direction: str = "out",
        limit: int = 20,
        offset: int = 0,
        rev: int | None = None,
    ):
        """List [[cite:ID]] targets (out) or sources (in) in Markdown bodies by node ID. Return items and next_offset. Use rev for a fixed revision."""
        return _linked(
            self,
            id,
            direction,
            limit,
            offset,
            rev,
            lambda row, _: (dict(id=key, name=name, rev=pin) for key, name, pin in cites(self, row, direction, limit + 1, offset)),
        )

    @operation()
    def references(
        self,
        id: str,
        *,
        direction: str = "out",
        limit: int = 20,
        offset: int = 0,
        rev: int | None = None,
    ):
        """List the whole-node references of a node (out) with their notes and locators, or the nodes referencing it (in). Return items and next_offset. Use rev for a fixed revision."""

        def listed(row, id):
            if direction == "in":
                return (dict(id=key, name=name, rev=pin) for key, name, pin in sources(self, id, limit + 1, offset))
            return targets(self, row["data"].get("references", []), limit + 1, offset)

        return _linked(self, id, direction, limit, offset, rev, listed)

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
