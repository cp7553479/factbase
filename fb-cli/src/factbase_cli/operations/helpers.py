"""Shared write helpers used by grouped Factbase operations."""

from ..entity import Reference
from ..integrations import okf
from ..reasoning.ontology import names
from ..records import require


def references(store, data, *, bind=False):
    """Check each reference against the store. Binding pins it to the revision it reads."""
    refs = data.get("references", [])
    require(isinstance(refs, list), "invalid references")
    checked = []
    for ref in refs:
        require(
            isinstance(ref, dict) and isinstance(ref.get("id"), str) and set(ref) <= {"id", "rev", "note", "locator"},
            "invalid reference",
        )
        Reference(ref["id"], ref.get("rev"), ref.get("note"), ref.get("locator"))
        target = store.get(ref["id"], ref.get("rev"))
        checked.append(dict(ref, rev=target["rev"]) if bind else ref)
    return checked


def validate(store, data, *, bind=False):
    require(isinstance(data, dict), "expected object")
    require(names(data.get("aliases", [])), "expected aliases as a list of nonblank names")
    if "s" in data:
        require(isinstance(data["s"], str), "invalid s")
    if data.get("kind") == "okf":
        require(
            isinstance(data.get("parsed"), dict)
            and all(isinstance(data.get(k), str) for k in ("bundle", "name")),
            "invalid OKF record",
        )
    if bind and "references" in data:
        data["references"] = references(store, data, bind=True)
    else:
        references(store, data)


def save(store, key, data, body, path, expected=None, *, header="", binding=None):
    require(isinstance(data, dict), "expected object")
    data = dict(data)
    if data.get("type") in ("type", "predicate"):
        data["kind"] = data["type"]
    validate(store, data, bind=True)
    require((path is None) == (body is None), "Markdown needs path and body")
    meta = {}
    if body is not None:
        header, meta, body = okf.document(key, body, header)
        okf.metadata(meta)
    return store.append(
        key,
        data,
        body,
        path,
        expected=expected,
        header=header,
        meta=meta,
        binding=binding,
    )


def restore(store, r, expected):
    if r["data"].get("kind") == "okf":
        return store.append(
            r["id"],
            r["data"],
            r["body"],
            r["path"],
            expected=expected,
            resource=r,
            binding=r,
        )
    if r["path"] and r["body"] is None:
        return store.append(
            r["id"],
            r["data"],
            path=r["path"],
            expected=expected,
            meta=r["meta"],
            resource=r,
            binding=r,
        )
    return save(
        store,
        r["id"],
        r["data"],
        r["body"],
        r["path"],
        expected,
        header=r["header"],
        binding=r,
    )
