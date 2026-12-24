"""Grouped retrieval operations."""

from ..persistence import references
from ..projections import catalog, navigation
from ..projections.triples import bounds
from ..records import integer_in, require
from ..runtime.dispatch import operation
from ..store import is_id


class RetrievalOperations:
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
    def references(self, id: str, *, direction: str = "out", limit: int = 20, offset: int = 0, rev: int | None = None):
        """List [[crite:ID]] targets (out) or sources (in) by node ID. Return items and next_offset. Use rev for a fixed revision."""
        bounds(offset, limit)
        require(direction in ("out", "in"), "expected out or in")
        row = self.get(id, rev)
        if rev is not None:
            self.freeze(row)
        rows = references.neighbors(self, row, direction, limit + 1, offset)
        items = [dict(id=key, name=name, rev=pin) for key, name, pin in rows]
        return {"items": items[:limit], "next_offset": offset + limit if len(items) > limit else None}

    @operation("write", public=False)
    def rebuild_index(self):
        """Rebuild search projections from active revisions."""
        return catalog.rebuild(self)

    @operation()
    def find(
        self,
        phrase: str = "",
        *,
        field: str | None = None,
        where: dict | None = None,
        type: str | None = None,
        source_kind: str | None = None,
        path: str | None = None,
        pattern: str = "**",
        sort: str = "relevance",
        offset: int = 0,
        limit: int = 50,
        edge_offset: int = 0,
        edge_limit: int = 20,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Find nodes by phrase or exact filters. Restrict field to a name, body or property path. Phrase hits include the best snippet, field, line and optional page. Page direct edges separately."""
        require(sort in ("relevance", "ref", "name"), "invalid find sort")
        require(source_kind in (None, "entity", "python"), "invalid source_kind")
        require(type is None or is_id(type), "invalid type")
        require(integer_in(budget, 1, 50000), "invalid find budget")
        return catalog.query(
            self,
            field=field,
            phrase=phrase,
            where=where,
            type=type,
            source_kind=source_kind,
            path=path,
            pattern=pattern,
            sort=sort,
            offset=offset,
            limit=limit,
            edge_offset=edge_offset,
            edge_limit=edge_limit,
            budget=budget,
        )
