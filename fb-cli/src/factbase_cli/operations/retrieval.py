"""Grouped retrieval operations."""

from ..entity import Entity
from ..projections import catalog, discovery, navigation
from ..projections.views import summary
from ..reasoning import ontology
from ..reasoning.graph import active
from ..records import integer_in, require
from ..runtime.dispatch import operation
from ..store import is_id


class RetrievalOperations:
    @operation()
    def query(
        self,
        *,
        where: dict | None = None,
        kind: str | None = None,
        as_of: str | None = None,
    ):
        """Filter live nodes by exact data fields."""
        require(where is None or isinstance(where, dict), "expected object")
        results = []
        for row in active(self):
            if kind and row["type"] != kind and ontology.node_type(row) != kind:
                continue
            if where:
                fields = ontology.properties(row)
                if not all((k in fields and fields[k] == v) or (k in {"name", "id", "type", "path", "format", "value_type"} and row[k] == v) for k, v in where.items()):
                    continue
            results.append(summary(Entity.from_row(row)))
        return results

    @operation()
    def discover(
        self,
        phrase: str = "",
        *,
        kind: str | None = None,
        view: str = "summary",
        offset: int = 0,
        limit: int = 50,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Discover bounded candidates using a read-only allowlisted view."""
        return discovery.view_query(self, view, kind=kind, offset=offset, limit=limit, budget=budget, phrase=phrase)

    @operation()
    def view_schema(self, view: str = "summary", *, as_of: str | None = None):
        """Show the schema of a read-only view."""
        return discovery.view_schema(self, view)

    @operation()
    def view_query(
        self,
        view: str = "summary",
        *,
        where: dict | None = None,
        kind: str | None = None,
        offset: int = 0,
        limit: int = 50,
        depth: int = 0,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Query an allowlisted view without reading bodies or writing revisions."""
        return discovery.view_query(
            self, view, where, kind, offset, limit, depth, budget
        )

    @operation()
    def ls(
        self,
        path: str = "/",
        *,
        depth: int = 1,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
    ):
        """List direct children and available directory descriptions. Use depth 1–32 for a paged tree, starting at / or a registered directory."""
        return navigation.browse(self, path, depth, offset, limit)

    @operation()
    def find(
        self,
        phrase: str = "",
        *,
        mode: str = "metadata",
        where: dict | None = None,
        type: str | None = None,
        source_kind: str | None = None,
        path: str | None = None,
        pattern: str = "**",
        fuzzy: bool = False,
        sort: str = "relevance",
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Find nodes by metadata, fulltext, semantic or hybrid match. Filter by type, source_kind (entity or python) and exact where fields. Relevance ties use path then ref. Sort by name or ref for other orders. Page edges separately."""
        require(mode in ("metadata", "fulltext", "semantic", "hybrid"), "invalid find mode")
        require(sort in ("relevance", "ref", "name"), "invalid find sort")
        require(source_kind in (None, "entity", "python"), "invalid source_kind")
        require(type is None or is_id(type), "invalid type")
        require(integer_in(budget, 1, 50000), "invalid find budget")
        require(not fuzzy or mode != "semantic", "fuzzy matching requires a text mode")
        return catalog.query(
            self,
            mode,
            phrase=phrase,
            where=where,
            type=type,
            source_kind=source_kind,
            path=path,
            pattern=pattern,
            fuzzy=fuzzy,
            sort=sort,
            offset=offset,
            limit=limit,
            edge_offset=edge_offset,
            edge_limit=edge_limit,
            budget=budget,
        )

    @operation()
    def full_text_search(
        self,
        phrase: str,
        *,
        pattern: str = "**",
        fuzzy: bool = False,
        offset: int = 0,
        limit: int = 50,
        path: str | None = None,
    ):
        """Locate matching text in registered documents, code and PDFs. Return a document_chunk with a snippet and a line or page for read."""
        return catalog.query(
            self,
            "document",
            phrase=phrase,
            pattern=pattern,
            fuzzy=fuzzy,
            offset=offset,
            limit=limit,
            path=path,
        )
