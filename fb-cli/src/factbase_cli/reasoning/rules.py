"""Predicate policy over the same snapshot as ordinary traversal."""

from collections import defaultdict, deque
from dataclasses import dataclass
from graphlib import TopologicalSorter

from ..records import instant, require
from .graph import edges


@dataclass(frozen=True)
class Predicate:
    domain: str | None = None
    range: str | None = None
    max_out: int | None = None
    max_in: int | None = None
    symmetric: bool = False
    inverse: str | None = None
    acyclic: bool = False
    transitive: bool = False
    impact: bool = False


def interval(store, edge):
    data = store.rows[edge.owner]["data"] if edge.origin == "explicit" else {}
    start, end = (data.get(k) for k in ("valid_from", "valid_to"))
    return instant(start) if start else "", instant(end) if end else "~"


def audit_graph(store, links=None):
    graphs = defaultdict(lambda: defaultdict(set))
    spans = defaultdict(list)
    for e in edges(store, []) if links is None else links:
        item = store.app.entries["predicate"].get(e.relation)
        rule = item.fn if item else Predicate()
        start, end = interval(store, e)
        require(start < end, "invalid validity interval")
        for side, key, pin, expected, limit in (
            ("domain", e.source, e.source_pin, rule.domain, rule.max_out),
            ("range", e.target, e.pin, rule.range, rule.max_in),
        ):
            if expected:
                require(
                    store.get(key, pin or None)["type"] == expected,
                    f"{e.relation}: {side} expects {expected}",
                )
            if limit is not None:
                spans[e.relation, side, key, limit].extend([(start, 1), (end, -1)])
        if not e.pin and not e.source_pin:
            if rule.acyclic:
                graphs[e.relation][e.source].add(e.target)
            if e.category == "dependency" and not (
                e.origin == "automatic" and e.relation == "embed"
            ):
                graphs[None][e.source].add(e.target)
    for (predicate, side, _, limit), events in spans.items():
        count = 0
        for _, delta in sorted(events):
            count += delta
            require(count <= limit, f"{predicate}: {side} cardinality exceeded")
    for graph in graphs.values():
        list(TopologicalSorter(graph).static_order())


def derive(store, key, relation, impact, valid_at, budget):
    require(budget >= 0, "invalid budget")
    store.get(key)
    at = instant(valid_at) if valid_at else None
    errors = []
    adjacency = defaultdict(list)
    for e in edges(store, errors):
        start, end = interval(store, e)
        if at and not start <= at < end:
            continue
        item = store.app.resolve("predicate", e.relation, store.versions())
        rule = item.fn if item else Predicate()
        if impact:
            if not e.pin and (rule.impact or e.category == "dependency"):
                adjacency[e.target].append(
                    (e.source, e.relation, e.id, True, e.source_pin)
                )
        else:
            if not e.source_pin:
                adjacency[e.source].append(
                    (e.target, e.relation, e.id, rule.transitive, e.pin)
                )
            if not e.pin and (rule.symmetric or rule.inverse):
                adjacency[e.target].append(
                    (
                        e.source,
                        rule.inverse or e.relation,
                        e.id,
                        rule.transitive,
                        e.source_pin,
                    )
                )
    queue = deque([(key, relation, [])])
    seen = set()
    result = {"results": [], "truncated": False, "missing": errors}
    while queue:
        node, predicate, trail = queue.popleft()
        for other, name, edge, recurse, pin in adjacency[node]:
            if predicate and name != predicate:
                continue
            if budget == 0:
                result["truncated"] = True
                return result
            budget -= 1
            identity = (other, pin, name)
            known = identity in seen
            if (known and trail) or other == key:
                continue
            seen.add(identity)
            try:
                row = store.get(other, pin or None)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            path = trail + [edge]
            result["results"].append(
                {"id": other, "rev": row["rev"], "relation": name, "path": path}
            )
            if recurse and not pin and not known:
                queue.append((other, relation if impact else name, path))
    return result
