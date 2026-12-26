"""Plan in-place file registrations before extensions and commit them in one session."""

import hashlib
import mimetypes
import re

from ..integrations import okf
from ..projections.views import RegistrationBatch, knowledge
from ..reasoning import ontology
from ..records import require
from ..store import Planned
from .helpers import validate


def _input(store, file, key, kind, expected, *, resource=False, data=None, fmt=None, batch=False):
    path = file.relative_to(store.root).as_posix()
    raw = file.read_bytes()
    owner = store.owner(path)
    header, meta, body = "", {}, None
    if file.suffix == ".md":
        header, meta, body = okf.split(raw.decode())
        okf.metadata(meta)
        fmt = "markdown"
    elif file.suffix == ".py":
        meta = okf.declaration(path, raw)
        if meta is None:
            bound = owner and okf.is_python(store.rows[owner])
            if batch and not bound:
                return None
            # A plain file resource binds without a declaration. A Python entity never degrades to one.
            require(resource and not bound, "not a declared Python entity: " + path)
    else:
        require(resource, "expected .md or declared .py: " + path)

    if meta:
        require(meta.get("url") in (None, path), f"entity url mismatch: {meta.get('url')}")
        if "id" in meta:
            require(isinstance(meta["id"], str), "invalid object ID")
            require(key is None or key == meta["id"], "declared ID mismatch: " + path)
            key = meta["id"]
    if owner:
        require(key in (None, owner), "path collision: " + path)
        key = owner
    if key is None:
        key = file.stem
    old = store.rows.get(key)
    if old:
        require(
            old["path"] and (old["body"] is None) == (body is None) and old["data"].get("kind") != "okf",
            "resource ID collision: " + key,
        )
        require(owner or not store.asset(old["path"]).exists(), "duplicate resource ID: " + key)

    inherited = data is None
    data = dict(old["data"] if inherited and old else data or {})
    if meta and meta.get("name"):
        name = meta["name"]
        require(inherited or (data.get("title") or data.get("name")) in (None, name), f"entity name mismatch: {name}")
        data.pop("title", None)
        data.pop("name", None)
    if file.suffix == ".py" and meta is not None:
        data["provider"] = "python"
    else:
        data.pop("provider", None)

    digest = hashlib.sha256(raw).hexdigest()
    if not old or digest != old["sha256"]:
        data.pop(ontology.PRODUCED, None)
    if body is None:
        fmt = fmt or (old["format"] if old and old["path"] == path else None) or file.suffix.lower().lstrip(".") or "binary"
        media_type = data.get("media_type") or mimetypes.guess_type(path)[0]
        if media_type is not None:
            require(isinstance(media_type, str) and re.fullmatch(r"[\w.+-]+/[\w.+-]+", media_type), "invalid MIME type; use type/subtype")
            data["media_type"] = media_type
        data.setdefault("representation_kind", "file")
        require(isinstance(data["representation_kind"], str) and data["representation_kind"].strip(), "representation kind required")
    item = dict(
        key=key,
        data=data,
        body=body,
        path=path,
        expected=expected,
        external=raw,
        header=header,
        meta=meta,
        resource={"format": fmt, "sha256": digest},
    )
    if not resource:
        data.pop("kind", None)
        if kind is None:
            data.pop("type", None)
        else:
            data["type"] = kind
        item["registration"] = True
    validate(store, data, bind=True)
    return item


def register_files(store, path, recursive, key, kind, expected):
    files, batch = store.registration_paths(path, recursive)
    if not batch:
        return store.plan(**_input(store, files[0], key, kind, expected))
    require(key is None and kind is None and expected is None, "id, type and expected require a single entity file")
    return store.plan_batch(_input(store, file, None, None, None, batch=True) for file in files)


def commit(store, resolved):
    if isinstance(resolved, Planned):
        row = store.commit(resolved)
        return knowledge(store, row["id"], raw=True)
    return RegistrationBatch(store.commit_batch(resolved))


def register_resource(store, path, key, data, expected, fmt):
    """A write plans the resource inside its middleware."""
    file = store.local(path, binding=True)
    require(file.is_file(), "invalid resource path")
    options = _input(store, file, key, None, expected, resource=True, data=data, fmt=fmt)
    return store.append(**options)
