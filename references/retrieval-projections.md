# Retrieval and projection boundaries

This reference covers implemented candidate retrieval and read-only projections. Retrieval is not a second fact layer.

## Entity and full-text retrieval

- `query` filters live nodes by exact field matches. Both retrieval operations preserve bounded pagination and diagnostics.
- `SearchHit` identifies the object/reference, source kind, short fields, and optional score metadata.

`search` accepts `scope=all`, `entity`, `python`, or `semantic`: `entity` covers Markdown and records, `python` covers Python entities by their declared metadata, and `semantic` is optional vector recall. Hits carry `name`, `description`, `url`, `keywords`, and `aliases` when declared. Neither retrieval path executes a Python entity. `full_text_search` has no document scope on entity search. Optional semantic recall never blocks entity retrieval.

## Catalog and indexes

The catalog is a rebuildable projection of Store rows: `catalog.refresh` indexes each new revision, `list` reads a navigation tree built from the same rows, and the full-text index covers registered Markdown and PDF bodies.

## Dynamic and semantic sources

A registered Python entity is the live Provider path. `search` indexes its declaration only. A live `read` runs `get(context, params)` in a child process on the Store-hash-verified file bytes, bounded by `timeout`, `max_rows`, and `max_bytes`; `--raw`, `--rev`, `--as-of`, and `--safe` never execute it. The result is a dynamic representation, not a persisted fact.

Semantic/vector recall is optional. It participates only when both an embedding provider and vector index are available, returns `source_kind=semantic` with score/model metadata, and is bounded by the normal search limits and budgets. Vectors store references and index metadata, not semantic truth. Missing embedding support contributes no semantic hits and must not block exact search.

## Read-only projections

`discover`, `view-query`, and connector operations expose bounded projections. Views are allowlisted and read-only; connectors expose external or auxiliary data without importing or writing revisions. SQL text is specific to the SQLite connector and is not a general Factbase query contract. Projection consumers must inspect bounds before claiming completeness.
