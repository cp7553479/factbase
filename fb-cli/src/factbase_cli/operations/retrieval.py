"""Grouped retrieval operations."""

import json
from datetime import UTC, datetime

from ..entity import Entity
from ..integrations import okf
from ..projections import catalog, discovery
from ..projections.semantic import EmbeddingUnavailable
from ..projections.views import summary
from ..reasoning import ontology
from ..reasoning.graph import active
from ..records import require
from ..runtime.dispatch import operation
from ..store import Store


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
        return [
            summary(Entity.from_row(r))
            for r in active(self)
            if (not kind or r["type"] == kind or ontology.node_type(r) == kind)
            and all(
                (k in ontology.properties(r) and ontology.properties(r)[k] == v)
                or (
                    k in {"name", "id", "type", "path", "format", "value_type"}
                    and r[k] == v
                )
                for k, v in (where or {}).items()
            )
        ]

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
        return discovery.discover(self, phrase, kind, view, offset, limit, budget)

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
        """Search registered Markdown, PDF, and code representations by full text."""
        require(offset >= 0 and 1 <= limit <= 1000, "invalid pagination")
        result = catalog.query(
            self,
            "search",
            phrase=phrase,
            pattern=pattern,
            fuzzy=fuzzy,
            offset=offset,
            limit=limit,
            source_kind="document_chunk",
            path=path,
        )
        for item in result["items"]:
            item["source_kind"] = "document_chunk"
        return result

    @operation()
    def search(
        self,
        phrase: str,
        *,
        pattern: str = "**",
        fuzzy: bool = False,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
        page_size: int | None = None,
        type: str | None = None,
        source_kind: str | None = None,
        path: str | None = None,
        sort: str = "relevance",
        scope: str = "all",
    ):
        """Search persisted knowledge entities."""
        if page_size is not None:
            require(
                limit == 50 or limit == page_size, "conflicting limit and page_size"
            )
            limit = page_size
        require(sort in {"relevance", "ref", "name"}, "invalid search sort")
        require(
            source_kind in {None, "entity", "python", "semantic"},
            "invalid source_kind",
        )
        require(
            scope in {"all", "entity", "python", "semantic"},
            "invalid search scope",
        )
        require(
            not (source_kind and scope != "all" and source_kind != scope),
            "conflicting source_kind and scope",
        )
        source_kind = source_kind or (None if scope == "all" else scope)
        require(offset >= 0 and 1 <= limit <= 1000, "invalid pagination")
        result = catalog.query(
            self,
            "entity",
            phrase=phrase,
            pattern=pattern,
            fuzzy=fuzzy,
            offset=(offset if sort == "relevance" else 0),
            limit=(limit if sort == "relevance" else 1000),
            type=type,
            source_kind=source_kind,
            path=path,
        )
        from ..projections.catalog import identity, make_hit

        for row in active(self):
            parsed = row["data"].get("parsed", {})
            if parsed.get("kind") != "python":
                continue
            if source_kind != "python":
                continue
            metadata = parsed.get("meta", {})
            if type is not None and metadata.get("type") != type:
                continue
            if path is not None and row["path"] != path:
                continue
            try:
                value = okf.read_python(
                    str(self.asset(row["path"])), parsed.get("meta", {})
                )
            except (OSError, RuntimeError, TimeoutError, ValueError):
                self._python_current_cache.pop(row["id"], None)
                continue
            self._python_current_cache[row["id"]] = value
            text = json.dumps(value, ensure_ascii=False, default=str)
            start = text.casefold().find(phrase.casefold())
            if start >= 0:
                result["items"].append(
                    make_hit(
                        identity(row),
                        source_kind="python",
                        snippet=text[max(0, start - 60) : start + len(phrase) + 140],
                        locator=f"{row['path']}#provider",
                        match_start=start,
                        match_end=start + len(phrase),
                        refreshed_at=datetime.now(UTC).isoformat(),
                        payload=value,
                    )
                )
        provider = getattr(self, "embedding_provider", None)
        semantic_index = getattr(self, "semantic_index", None)
        if provider is None or semantic_index is None:
            provider, semantic_index = getattr(Store, "_semantic_bindings", {}).get(
                str(self.root), (provider, semantic_index)
            )
        if (
            source_kind in (None, "semantic")
            and provider is not None
            and semantic_index is not None
        ):
            try:
                vector_hits = semantic_index.search(
                    provider.embed([phrase])[0],
                    limit=limit if sort == "relevance" else 1000,
                    budget=max(100, limit),
                    type=type,
                )
            except (
                EmbeddingUnavailable,
                OSError,
                RuntimeError,
                TimeoutError,
                ValueError,
                TypeError,
            ):
                vector_hits = []
            existing = {
                item.get("resource_ref") or item.get("ref") for item in result["items"]
            }
            for hit in vector_hits:
                ref = hit.get("ref", "")
                identity_ref = ref.removeprefix("factbase://")
                item_id, _, rev_text = identity_ref.partition("#")
                try:
                    rev = int(rev_text)
                except ValueError:
                    rev = 0
                item = make_hit(
                    {
                        "id": item_id,
                        "rev": rev,
                        "name": hit.get("name") or item_id,
                        "type": type or "semantic",
                        "ref": "@" + identity_ref,
                        "resource_ref": ref,
                        "path": "",
                        "virtual": "/semantic/" + item_id,
                    },
                    source_kind="semantic",
                    snippet=hit.get("match") or hit.get("summary"),
                    score=hit.get("score"),
                    semantic_score=hit.get("score"),
                    model=hit.get("model"),
                    version=hit.get("version"),
                )
                key = item.get("resource_ref") or item.get("ref")
                if key not in existing:
                    result["items"].append(item)
                    existing.add(key)
        items = result["items"]
        if sort == "relevance":
            items.sort(
                key=lambda item: (
                    -item.get("score", 0),
                    item.get("path", ""),
                    item.get("id", ""),
                )
            )
        elif sort == "ref":
            items.sort(key=lambda item: (item.get("ref", ""), item.get("id", "")))
        else:
            items.sort(key=lambda item: (item.get("name", ""), item.get("id", "")))
        total = len(items)
        result["items"] = (
            items if sort == "relevance" else items[offset : offset + limit]
        )
        result["offset"] = offset
        result["limit"] = limit
        result["page_size"] = limit
        result["total"] = total
        result["truncated"] = total > offset + limit
        result["next_offset"] = offset + limit if result["truncated"] else None
        return result
