# Retrieval and projections

[Retrieval examples](retrieval.md) cover directory, node and graph queries. These projections share the session's revision boundary and never persist retrieved results.

## Catalog

`find` searches names, aliases, descriptions, bodies, keywords and stored properties. Use `field="address.city"` for one nested property. Restrict candidates with `rdf:type`, `where`, `source_kind`, `path` or `pattern`. A bare exact ID selects its current node. Empty phrases browse the filtered set. Historical reads and searches within a write transaction use stored text.

Each hit includes the pinned reference and, for a phrase, the matching field, one-based line and optional page. Use `read` with those coordinates. `snippet` shows up to 200 characters of the best matching line or vector block. Text queries use FTS5 where available. Short terms and historical queries can require scanning. Check `unindexed` for unavailable resources.

The default order is descending score, then path and ID. `sort="name"` uses the case-folded display name and ID. `sort="ref"` uses the ID. Only the returned page loads direct edges.

## Vector recall

Configure `Factbase(root, embedding_provider=provider)` in Python. Supply a stable `model`, a `version` and `embed(texts)` returning one vector per string in order. The provider receives stored field text and query terms. Choose one appropriate for the project's data. Run `kb.rebuild_index()` on a configured instance to index existing data or replace a model.

Writes invalidate obsolete chunks in the transaction. After commit Factbase reuses vectors for unchanged text from the previous revision under the same model and version. It computes fresh coordinates and sends only distinct missing texts to the provider in batches outside the write lock. Factbase publishes only still-current revisions to `catalog_chunks` in `facts.sqlite`. An embedding failure after commit raises `CommittedError`. Inspect the committed result and rebuild the index after restoring the provider. Use the configured instance for writes to maintain coverage.

`find` ranks matching model and version blocks directly within the requested scope. Long fields split at paragraphs and at 1,024 characters. The best positive cosine score per node supplies the locator. `match_start` and `match_end` are zero-based character offsets in the field or page, with an exclusive end. The vector budget limits distinct nodes before paging (default 500, maximum 50,000). Check `budget_reached` before treating `total` as exhaustive.

The query embeds only the phrase. If a current node lacks vectors for the selected field and model version, its literal matches join the ranking with their text scores. `warnings` reports these matches or a provider failure. With no usable vectors the whole search uses text.

For vector hits on external pages, Factbase verifies files in rank order until it fills the budget or runs out of candidates. It reports unavailable revisions in `unindexed` and continues to the next candidate. `total` counts usable hits within this budget. `budget_reached` means further candidates remain unchecked. Earlier pages count toward the budget. A full text search may check every matching resource. Search never calls a Python entity's `get`. Use [live read](../entities/python-entities.md) explicitly.
