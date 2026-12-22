"""Bounded read-only discovery and view projections."""

from ..entity import Entity
from ..reasoning.ontology import node_type, properties
from ..records import require

VIEW_SCHEMAS = {
    "summary": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": [],
        "depth": 0,
    },
    "entity": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": [],
        "depth": 0,
    },
    "relation": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": ["source", "target"],
        "depth": 1,
    },
}


def view_schema(store, view):
    require(view in VIEW_SCHEMAS, "unknown view: " + view)
    return {"name": view, **VIEW_SCHEMAS[view], "read_only": True}


def _view_row(row, view):
    from ..projections.views import summary

    result = summary(Entity.from_row(row))
    result["ref"] = f"@{row['id']}#{row['rev']}"
    # Summary values are intentionally excluded: only the declared short summary survives.
    value = properties(row).get("summary")
    result.pop("value", None)
    if value:
        result["summary"] = value
    if view == "relation" and "_ends" in row["data"]:
        ends = row["data"]["_ends"]
        result["source"], result["target"] = ends[0], ends[1]
    return {
        k: result[k]
        for k in VIEW_SCHEMAS[view]["fields"] + VIEW_SCHEMAS[view]["relations"]
        if k in result
    }


def view_query(
    store, view, where=None, kind=None, offset=0, limit=50, depth=0, budget=500
):
    from ..reasoning.graph import active

    schema = view_schema(store, view)
    require(isinstance(where, (dict, type(None))), "expected object for where")
    require(0 <= depth <= schema["depth"], "view depth exceeds schema budget")
    require(budget >= 1, "budget must be positive")
    require(0 <= offset and 1 <= limit <= 1000, "invalid pagination")
    rows = []
    for row in active(store):
        if len(rows) >= budget:
            break
        if view == "relation" and "_ends" not in row["data"]:
            continue
        if view == "entity" and "_ends" in row["data"]:
            continue
        if kind and not (row["type"] == kind or node_type(row) == kind):
            continue
        props = properties(row)
        if where and not all((row.get(k, props.get(k)) == v) for k, v in where.items()):
            continue
        rows.append(_view_row(row, view))
    page = rows[offset : offset + limit]
    return {
        "items": page,
        "offset": offset,
        "total": len(rows),
        "truncated": len(rows) > offset + limit or len(rows) >= budget,
        "next_offset": offset + limit if len(rows) > offset + limit else None,
        "budget": budget,
        "schema": schema,
    }


def discover(
    store, phrase="", kind=None, view="summary", offset=0, limit=50, budget=500
):
    result = view_query(store, view, kind=kind, offset=0, limit=limit, budget=budget)
    needle = phrase.casefold()
    if needle:
        result["items"] = [
            r
            for r in result["items"]
            if needle
            in " ".join(
                str(r.get(k, "")) for k in ("name", "summary", "id", "type")
            ).casefold()
        ]
    result["total"] = len(result["items"])
    result["items"] = result["items"][offset : offset + limit]
    result["offset"] = offset
    result["next_offset"] = offset + limit if result["total"] > offset + limit else None
    result["truncated"] = result["next_offset"] is not None
    return result
