"""Shared write helpers used by grouped Factbase operations."""

import re

from ..entity import ObjectRef
from ..integrations import okf
from ..provenance import locate
from ..reasoning.ontology import names
from ..records import require, verify_binding
from ..store import ID


def attach(data, evidence):
    if evidence:
        refs = [
            ObjectRef(**ref) if isinstance(ref, dict) else ObjectRef(ref)
            for ref in evidence
        ]
        data.update(
            evidence=[ref.id for ref in refs],
            evidence_revs={ref.id: ref.rev for ref in refs},
        )


def validate(store, data, *, bind=False):
    require(isinstance(data, dict), "expected object")
    require(names(data.get("aliases", [])), "expected aliases as a list of nonblank names")
    for field in ("args", "evidence"):
        items = data.get(field, [])
        require(
            isinstance(items, list)
            and all(isinstance(i, str) and re.fullmatch(ID, i) for i in items),
            "invalid " + field,
        )
    for field in ("source", "target", "s"):
        if field in data:
            require(isinstance(data[field], str), "invalid " + field)
    if "expression" in data:
        require(
            isinstance(data["expression"], str)
            and data["expression"].strip()
            and "value" not in data,
            "invalid expression",
        )
    elif data.get("kind") == "formula":
        raise ValueError("formula needs an expression")
    if data.get("kind") == "okf":
        require(
            isinstance(data.get("parsed"), dict)
            and all(isinstance(data.get(k), str) for k in ("bundle", "name")),
            "invalid OKF record",
        )
    if data.get("evidence"):
        pins = data.get("evidence_revs", {})
        require(isinstance(pins, dict), "invalid evidence pins")
        revisions = {}
        for key in data["evidence"]:
            proof = store.get(key, pins.get(key))
            citation = proof["data"]
            require(citation.get("kind") == "evidence", "invalid evidence reference")
            if "binding" in citation:
                verify_binding(data, citation["binding"])
            revisions[key] = proof["rev"]
        if bind:
            data["evidence_revs"] = revisions
    if data.get("kind") == "evidence":
        if bind and "source" in data:
            source = store.get(data["source"], data.get("source_rev"))
            data["source_rev"] = source["rev"]
        locate(store, data)


def save(store, key, data, body, path, expected=None, *, header="", binding=None):
    require(isinstance(data, dict), "expected object")
    data = dict(data)
    if data.get("type") in ("evidence", "formula", "type"):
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
