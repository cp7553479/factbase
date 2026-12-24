"""Grouped ontology operations."""

from dataclasses import asdict

from ..reasoning.graph import active
from ..runtime.dispatch import operation
from .helpers import save


class OntologyOperations:
    @operation("local")
    def vocabulary(self):
        """Discover active predicate policies and content codecs."""
        return {
            "predicates": {
                name: asdict(item.fn)
                for name, item in self.app.entries["predicate"].items()
            },
            "codecs": sorted(self.app.entries["codec"]),
            "versions": self.app.versions(),
        }

    @operation("write")
    def type_define(
        self, name: str, *, id: str | None = None, properties: dict | None = None
    ):
        """Create a type definition node with a name and optional property declarations."""
        key = id or name
        return save(
            self,
            key,
            {
                "kind": "TypeDefinition",
                "title": name,
                "type": "TypeDefinition",
                "properties": properties or {},
            },
            None,
            None,
            0,
        )

    @operation()
    def type_list(self):
        """List active type definitions with their IDs, names and revisions."""
        return [
            {"id": r["id"], "rev": r["rev"], "name": r["data"].get("title")}
            for r in active(self)
            if r["data"].get("kind") == "TypeDefinition"
        ]

    @operation()
    def type_describe(self, id: str):
        """Look up a type definition by its exact node ID. An absent node returns null."""
        return next((r for r in active(self) if r["id"] == id), None)

    @operation("write")
    def property_define(
        self,
        name: str,
        *,
        domain: str | None = None,
        value_type: str | None = None,
        required: bool = False,
        multiple: bool = False,
        id: str | None = None,
    ):
        """Create a property definition node with its domain, value type and cardinality."""
        key = id or name
        data = {
            "kind": "PropertyDefinition",
            "title": name,
            "type": "PropertyDefinition",
            "domain": domain,
            "value_type": value_type,
            "required": required,
            "multiple": multiple,
        }
        return save(self, key, data, None, None, 0)

    @operation()
    def property_list(self):
        """List active property definitions with their IDs, names and revisions."""
        return [
            {"id": r["id"], "rev": r["rev"], "name": r["data"].get("title")}
            for r in active(self)
            if r["data"].get("kind") == "PropertyDefinition"
        ]

    @operation()
    def property_describe(self, id: str):
        """Look up a property definition by its exact node ID. An absent node returns null."""
        return next((r for r in active(self) if r["id"] == id), None)

    @operation("write")
    def relation_define(
        self,
        name: str,
        *,
        domain: str | None = None,
        range: str | None = None,
        id: str | None = None,
    ):
        """Define a predicate ID. Optional domain and range constraints match type IDs along each endpoint's pinned inheritance chain."""
        key = id or name
        return save(
            self,
            key,
            {
                "kind": "predicate",
                "title": name,
                "type": "predicate",
                "domain": domain,
                "range": range,
            },
            None,
            None,
            0,
        )

    @operation()
    def relation_list(self):
        """List the current predicate definitions and their node revisions."""
        return [{"id": r["id"], "rev": r["rev"], "name": r["name"]} for r in active(self) if r["type"] == "predicate"]

    @operation()
    def relation_describe(self, id: str):
        """Read the predicate definition for an exact ID."""
        row = self.rows.get(id)
        return row if row and not row["deleted"] and row["type"] == "predicate" else None
