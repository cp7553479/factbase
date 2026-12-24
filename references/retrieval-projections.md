# Retrieval and projections

[Retrieval examples](retrieval.md) cover directory, node and graph queries. These projections share the session's revision boundary and never persist retrieved results.

## Catalog

`find` selects active nodes by effective type, source, path, phrase and exact field values. Its default metadata match uses the name, aliases and structured fields. An exact name ranks ahead of partial names and alias matches. The default order is descending score, then registered path (empty for a node without a file), then `resource_ref`. `sort="name"` uses the case-folded display name and then `resource_ref`. `sort="ref"` uses `resource_ref` alone. Direct links are fetched for just the returned page, using the graph's subject and object indexes.

An explicit `fulltext` or `hybrid` mode uses the same text locators as `full-text-search`. The FTS index narrows candidates where possible. Short terms, historical queries and fuzzy matches use a scan. File-backed text uses the Store's byte checks. `unindexed` reports resource issues. Only the document operation exposes a snippet.

## Vector recall

Pass an embedding provider to `Factbase` and populate its semantic index with vectors keyed by `factbase://ID#REV`. A search compares only references matching active filtered Store rows. An obsolete vector cannot introduce a node or replace its metadata. A vector-only hit has `source_kind=semantic` and `semantic_score`. Model and version appear when supplied by the index.

`mode="semantic"` requires a configured provider and index and a current snapshot. `mode="hybrid"` combines available scores with metadata and full-text matches by reference. In hybrid mode, a missing or unavailable provider leaves lexical hits intact and returns a warning. Neither operation executes Python entities. Use `read` for a [live result](python-entities.md).

The vector budget defaults to 500 and permits 1 through 50,000 entries. `budget_reached` means the index returned the full allowance. Increase `budget` to widen recall. `total` and `next_offset` describe the merged candidates at the selected budget.

## Other projections

`query` filters stored values by field equality. `view-schema` describes the fields allowed by `view-query`. `discover` matches a phrase within the selected view before paging. Increase the view budget if the result reports a budget cutoff. Use `find` to rank across the entire candidate set. Connector operations provide bounded read-only access to external or auxiliary data. Only the SQLite connector accepts SQL.
