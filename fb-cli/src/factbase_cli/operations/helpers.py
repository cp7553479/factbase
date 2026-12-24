"""Shared write helpers used by grouped Factbase operations."""

import hashlib
import json
import mimetypes
import re
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from ..entity import ObjectRef
from ..integrations import okf
from ..provenance import locate
from ..reasoning import ontology
from ..reasoning.graph import active
from ..reasoning.ontology import names
from ..records import require, verify_binding
from ..store import ID, Planned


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


def save(
    store, key, data, body, path, expected=None, external=None, header="", binding=None
):
    require(isinstance(data, dict), "expected object")
    data = dict(data)
    if data.get("type") in ("evidence", "formula", "type"):
        data["kind"] = data["type"]
    validate(store, data, bind=True)
    require((path is None) == (body is None), "Markdown needs path and body")
    meta = {}
    if body is not None:
        header, meta, body = okf.document(key, body, header)
    return store.append(
        key,
        data,
        body,
        path,
        expected=expected,
        external=external,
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


def edge(store, source, target, relation, deleted, pin, expected):
    require(
        relation.strip() and type(pin) is int and pin >= 0, "invalid relation or pin"
    )
    data = {"source": source, "target": target, "relation": relation, "pin": pin}
    if deleted:
        matches = [
            row
            for row in active(store)
            if row["data"].get("_ends")
            == [{"id": source, "rev": None}, {"id": target, "rev": pin or None}]
            and row["type"] == relation
        ]
        require(len(matches) == 1, "missing or ambiguous relation; delete by ID")
        row = store.operations["delete"].handler(
            store, matches[0]["id"], expected=expected
        )
    else:
        row = store.operations["relate"].handler(
            store,
            uuid4().hex,
            relation,
            source,
            target,
            target_rev=pin or None,
            expected=expected,
        )
    return {**data, "id": row["id"], "rev": row["rev"], "deleted": row["deleted"]}


class Registration(NamedTuple):
    """A file that is read and planned; `commit` registers it."""

    planned: Planned
    raw: bytes
    fmt: str


def resolve(
    store,
    path,
    key=None,
    data=None,
    expected=None,
    fmt=None,
    media_type=None,
    representation_kind=None,
    derived_from=None,
    locator=None,
    *,
    entity=False,
):
    """Read a file once and plan its registration; no extension takes part."""
    file = store.local(path) if entity else store.asset(path)
    require(file.is_file() and path == str(Path(path)), "invalid resource path")
    raw = file.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    declared = okf.declaration(path, raw) if path.endswith(".py") else None
    require(not entity or declared is not None, "not a declared Python entity: " + path)
    owner = store.owner(path)
    if owner:
        require(key in (None, owner), "path collision: " + path)
        key = owner
    if key is None:
        matches = [
            r
            for r in active(store)
            if r["path"]
            and r["body"] is None
            and r["sha256"] == digest
            and not store.asset(r["path"]).exists()
        ]
        require(len(matches) <= 1, "ambiguous resource move")
        key = matches[0]["id"] if matches else uuid4().hex
    old = store.rows.get(key)
    if old:
        require(
            not old["deleted"] and old["path"] and old["body"] is None,
            "resource ID collision",
        )
        require(
            old["path"] == path or not store.asset(old["path"]).exists(),
            "duplicate resource ID",
        )
    inherited = data is None
    data = dict(
        data if data is not None else old["data"] if old else {"kind": "resource"}
    )
    if not old or digest != old["sha256"]:
        # Changed bytes invalidate what a content handler extracted from the old ones.
        data.pop(ontology.PRODUCED, None)
    meta = None
    if declared is not None:
        # The file owns a declared entity's name and metadata: the Store names
        # the node after the declared name, and explicit data may only agree.
        require("kind" not in declared, "declare type, not kind, in " + okf.ENTITY)
        require(
            declared.get("url") in (None, path),
            f"entity url mismatch: {declared.get('url')}",
        )
        name = declared.get("name")
        given = data.get("title") or data.get("name")
        require(
            inherited or name is None or given in (None, name),
            f"entity name mismatch: {name}",
        )
        if name:
            # A name given while the file had none no longer applies.
            data.pop("title", None)
            data.pop("name", None)
        data["provider"] = "python"
        meta = declared
    else:
        data.pop("provider", None)
    fmt = (
        fmt
        or (old and old["format"] if old and old["path"] == path else None)
        or file.suffix.lower().lstrip(".")
        or "binary"
    )
    media_type = media_type or data.get("media_type") or mimetypes.guess_type(path)[0]
    if media_type is not None:
        require(
            isinstance(media_type, str)
            and re.fullmatch(r"[\w.+-]+/[\w.+-]+", media_type),
            "invalid MIME type; use type/subtype",
        )
        data["media_type"] = media_type
    representation_kind = (
        representation_kind or data.get("representation_kind") or "file"
    )
    require(
        isinstance(representation_kind, str) and representation_kind.strip(),
        "representation kind required",
    )
    data["representation_kind"] = representation_kind
    if derived_from is not None:
        require(
            isinstance(derived_from, (str, dict)),
            "derived_from must be an ID or reference",
        )
        data["derived_from"] = derived_from
    if locator is not None:
        require(isinstance(locator, dict), "locator must be an object")
        data["locator"] = locator
    validate(store, data, bind=True)
    return Registration(
        store.plan(
            key,
            data,
            path=path,
            expected=expected,
            meta=meta,
            resource={"format": fmt, "sha256": digest},
            defer=(ontology.PRODUCED,) if fmt in store.handlers else (),
        ),
        raw,
        fmt,
    )


def commit(store, resolved):
    """Register a resolved file: the content handler runs, then the planned write."""
    planned = resolved.planned
    if resolved.fmt in store.handlers:
        data = planned.item["data"]
        data[ontology.PRODUCED] = store.handlers[resolved.fmt](resolved.raw)
        ontology.produced(store, planned.item)
    return store.commit(planned)


def register(
    store,
    path,
    key=None,
    data=None,
    expected=None,
    fmt=None,
    media_type=None,
    representation_kind=None,
    derived_from=None,
    locator=None,
):
    return commit(
        store,
        resolve(
            store,
            path,
            key,
            data,
            expected,
            fmt,
            media_type,
            representation_kind,
            derived_from,
            locator,
        ),
    )

def bundle_file(store, file, bundle, name):
    path = store.source_path(file)
    raw = store.asset(path).read_bytes()
    parsed = json.loads(json.dumps(okf.parse(name, raw), default=str))
    digest = hashlib.sha256(raw).hexdigest()
    external_id = parsed.get("meta", {}).get("id")
    entries = [
        r
        for r in active(store)
        if r["data"].get("kind") == "okf" and r["data"]["bundle"] == bundle
    ]
    matches = [r for r in entries if r["data"]["name"] == name]
    if not matches:
        matches = [
            r
            for r in entries
            if not store.asset(r["path"]).exists()
            and (
                r["sha256"] == digest
                or external_id
                and r["data"]["parsed"].get("meta", {}).get("id") == external_id
            )
        ]
    require(len(matches) <= 1, "ambiguous OKF move")
    key = matches[0]["id"] if matches else "okf:" + uuid4().hex
    data = {"kind": "okf", "bundle": bundle, "name": name, "parsed": parsed}
    if name.endswith(".md"):
        store.append(key, data, raw.decode(), path, external=raw.decode())
    else:
        register(store, path, key, data)
    return key
