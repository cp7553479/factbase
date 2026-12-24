"""Bounded pages of authored triples. Background edges never expand their endpoints."""

from itertools import islice
from sys import maxsize

from ..persistence.triples import key as term_id
from ..reasoning.graph import Edge, Traversal, incident
from ..records import integer_in, require


def bounds(offset, limit):
    require(integer_in(limit, 1, 1000) and integer_in(offset, 0, maxsize - limit - 1), "invalid pagination")


def page(items, offset, limit):
    window = list(islice(items, offset, offset + limit + 1))
    return window_page(window, offset, limit)


def window_page(window, offset, limit):
    more = len(window) > limit
    return {
        "items": window[:limit],
        "offset": offset,
        "limit": limit,
        "truncated": more,
        "next_offset": offset + limit if more else None,
    }


def background(store, key, offset, limit):
    result = page(incident(store, key), offset, limit)
    result["items"] = [edge.triple(key) for edge in result["items"]]
    return result


def backgrounds(store, ids, offset, limit):
    if not ids:
        return {}
    result = {}
    for key, edges in store.graph.store.neighborhoods(ids, offset, limit):
        page = window_page(edges, offset, limit)
        page["items"] = [Edge(term_id(s), term_id(o), term_id(p)).triple(key) for s, p, o in page["items"]]
        result[key] = page
    return result


def direct(store, key, direction, relation, kind, offset, limit, budget, expand, *, dependencies=False):
    """Page before expanding neighbors. Only an explicit read needs their values."""
    bounds(offset, limit)
    require(integer_in(budget, 0, 50000), "invalid relation budget")
    traversal = Traversal(direction, relation, kind)
    matches = traversal.matching(store, key, derived=expand or dependencies or relation is not None)
    result = page(matches, offset, min(limit, budget))
    rows = {}
    links = []
    for edge, row, revisions in traversal.neighbors(store, key, result.pop("items")):
        links.append(edge.triple(key, revisions) | {"neighbor_name": row["name"]})
        if expand and row["id"] != key:
            rows[row["id"], row["rev"]] = row
    if not budget:
        result["next_offset"] = None
    if not links and not offset and not result["truncated"]:
        result = {"truncated": False}
    result["missing"] = sorted(set(traversal.errors))
    return links, list(rows.values()), result
