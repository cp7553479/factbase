"""Grouped knowledge operations."""

from uuid import uuid4

from ..entity import ENVELOPE, Content, Reference, validate_confidence
from ..projections import navigation
from ..records import is_id, require
from ..runtime.dispatch import operation
from .helpers import restore as restore_revision
from .helpers import save
from .registration import commit, register_files, register_resource

ASPECTS = ("value", "path", "format", "value_type")
# Stored text fields a literal replacement must leave alone.
UNEDITABLE = ("kind", "rdf:type", "value_type", "content_format")


def _write_args(content, rdfs_label, confidence, dcterms_references, **_):
    require(rdfs_label is None or isinstance(rdfs_label, str), "invalid rdfs_label")
    validate_confidence(confidence)
    if content is not None:
        require(isinstance(content, dict) and set(content) <= set(ASPECTS), "invalid content")
        if content.get("value") is not None:
            Content(content["value"], content.get("format"), content.get("path"), content.get("value_type"))
    if dcterms_references is None:
        return
    require(isinstance(dcterms_references, list), "invalid dcterms_references")
    for ref in dcterms_references:
        require(isinstance(ref, (str, dict)), "invalid reference")
        if isinstance(ref, dict):
            require(set(ref) <= {"id", "rev", "note", "locator"} and isinstance(ref.get("id"), str), "invalid reference")
            # The target may be a path or fixed reference until write resolves it.
            Reference("target", ref.get("rev"), ref.get("note"), ref.get("locator"))
    return {"dcterms_references": [{"id": ref} if isinstance(ref, str) else dict(ref) for ref in dcterms_references]}


def _target(store, key):
    """An ID names a node directly, also one not written yet. A path or fixed reference resolves as a read resolves it."""
    if is_id(key):
        return key, None
    require(key.startswith(("@", "factbase://")) or "/" in key, "invalid object ID")
    return navigation.resolve(store, key)


def _reference(store, ref):
    """Resolve a target and keep its fixed revision."""
    key, pin = _target(store, ref["id"])
    return {"id": key, "rev": ref.get("rev") or pin} | {k: v for k, v in ref.items() if k in ("note", "locator") and v is not None}


class KnowledgeOperations:
    @operation("write", entity_write=True, validate=_write_args)
    def write(
        self,
        content: dict | None = None,
        *,
        id: str | None = None,
        expected: int = 0,
        rdfs_label: str | None = None,
        rdf_type: str | None = None,
        dcterms_references: list | None = None,
        confidence: str | None = None,
        old: str | None = None,
        new: str | None = None,
        field: str | None = None,
        reason: str | None = None,
    ):
        """Create or revise the node at id with a record value, Markdown body or file reference. Omitted aspects keep their stored values. Use expected for revisions and old/new for one literal replacement."""
        key, pin = (uuid4().hex, None) if id is None else _target(self, id)
        row = self.rows.get(key, {})
        require(pin is None or pin == expected, "revision conflict")
        require(row.get("data", {}).get("kind") != "okf", "okf bundle member")
        data = dict(row.get("data", {}))
        if rdfs_label is not None:
            if rdfs_label.strip():
                data["rdfs:label"] = rdfs_label.strip()
            else:
                data.pop("rdfs:label", None)
        if rdf_type is not None:
            data["rdf:type"] = rdf_type
        if dcterms_references is not None:
            data["dcterms:references"] = [_reference(self, ref) for ref in dcterms_references]
        if confidence is not None:
            data["confidence"] = str(confidence)
        content = content or {}
        path = content.get("path", row.get("path"))
        body = row.get("body")
        if content.get("value") is not None:
            # A value replaces the whole stored value. The other aspects stay.
            data = {k: v for k, v in data.items() if k in ENVELOPE}
            if path is None:
                value = Content(content["value"], None, None, content.get("value_type"))
                require(value.value_type != "record" or ENVELOPE.isdisjoint(value.value), "reserved content field")
                data = data | (value.value if value.value_type == "record" else {"value": value.value})
                data["value_type"] = value.value_type
            else:
                require(path.endswith(".md"), "use a file reference")
                require(isinstance(content["value"], str), "expected Markdown text")
                body = content["value"]
        if path is None and "format" in content:
            data = {k: v for k, v in data.items() if k != "content_format"} | ({"content_format": content["format"]} if content["format"] else {})
        if old is not None or new is not None:
            require(isinstance(old, str) and old and isinstance(new, str), "expected unique text match")
            field = field or ("body" if body is not None else "value")
            value = body if field == "body" else data.get(field)
            position = value.find(old) if isinstance(value, str) else -1
            require(field not in UNEDITABLE and position >= 0 and position == value.rfind(old), "expected unique text match")
            value = value[:position] + new + value[position + len(old) :]
            if field == "body":
                body = value
            else:
                data[field] = value
        if path and body is None:
            return register_resource(self, path, key, data, expected, content.get("format", row.get("format")))
        if path:
            data["value_type"] = "text"
            return save(self, key, data, body, path, expected, header=row.get("header", ""))
        return save(self, key, data, None, None, expected)

    @operation("write", commit=commit)
    def register(
        self,
        path: str,
        *,
        recursive: bool = False,
        id: str | None = None,
        rdf_type: str | None = None,
        expected: int | None = None,
    ):
        """Register Markdown or declared Python files in place, reusing path IDs. Override rdf:type with rdf_type for one call. Register a directory atomically with --recursive and no id, rdf_type or expected."""
        return register_files(self, path, recursive, id, rdf_type, expected)

    @operation("write", entity_write=True)
    def delete(self, id: str, *, expected: int = 0):
        """Remove incident triples first. Then delete the node and its clean managed Markdown file."""

        r = self.get(id, deleted=True)
        return self.append(
            id,
            r["data"],
            r["body"],
            r["path"],
            True,
            expected,
            header=r["header"],
            meta=r["meta"],
            resource=r,
            binding=r,
        )

    @operation("write", entity_write=True, public=False)
    def restore(self, id: str, rev: int | None = None, *, expected: int = 0):
        """Restore the tombstone or append a selected historical revision."""
        if rev is None:
            r = self.get(id, deleted=True)
            require(r["deleted"], "not deleted")
        else:
            r = self.get(id, rev)
        return restore_revision(self, r, expected)
