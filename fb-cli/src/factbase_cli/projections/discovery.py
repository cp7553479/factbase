"""Bounded read-only discovery and view projections."""

from ..reasoning.graph import active
from ..reasoning.ontology import node_type, properties
from ..records import integer_in, require
from .catalog import identity, paginate
from .triples import bounds

VIEW_SCHEMAS = {
    "summary": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "depth": 0,
    },
    "entity": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "depth": 0,
    },
}


def view_schema(store, view):
    require(view in VIEW_SCHEMAS, "unknown view: " + view)
    return {"name": view, **VIEW_SCHEMAS[view], "read_only": True}


def view_query(store, view, where=None, kind=None, offset=0, limit=50, depth=0, budget=500, *, phrase=""):
    bounds(offset, limit)
    schema = view_schema(store, view)
    require(where is None or isinstance(where, dict), "expected object for where")
    require(integer_in(depth, 0, schema["depth"]), "view depth exceeds schema budget")
    require(integer_in(budget, 1), "budget must be positive")
    needle = phrase.casefold()
    rows = []
    for row in active(store):
        if kind and kind not in (row["type"], node_type(row)):
            continue
        if where:
            props = properties(row)
            if any(row.get(k, props.get(k)) != v for k, v in where.items()):
                continue
        info = identity(row)
        item = {k: info[k] for k in schema["fields"] if k in info}
        if needle and not any(needle in str(v).casefold() for v in item.values()):
            continue
        rows.append(item)
        if len(rows) > budget:
            break
    result = paginate(rows[:budget], offset, limit, budget=budget, schema=schema)
    if len(rows) > budget:
        result.update(truncated=True, budget_reached=True)
    return result
