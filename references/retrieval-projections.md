# Retrieval and projection boundaries

This reference covers implemented candidate retrieval and read-only projections. Retrieval is not a second fact layer.

## Entity and full-text retrieval

- `query` filters live nodes by exact field matches. Both retrieval operations preserve bounded pagination and diagnostics.
- `SearchHit` identifies the object/reference, source kind, short fields, and optional score metadata.

`search` accepts `scope=all`, `entity`, `python`, or `semantic`. `full_text_search` has no document scope on entity search. Optional semantic recall never blocks entity retrieval.

## Catalog and indexes


## Dynamic and semantic sources


Semantic/vector recall is optional. It participates only when both an embedding provider and vector index are available, returns `source_kind=semantic` with score/model metadata, and is bounded by the normal search limits and budgets. Vectors store references and index metadata, not semantic truth. Missing embedding support contributes no semantic hits and must not block exact search.

## Read-only projections

`discover`, `view-query`, and connector operations expose bounded projections. Views are allowlisted and read-only; connectors expose external or auxiliary data without importing or writing revisions. SQL text is specific to the SQLite connector and is not a general Factbase query contract. Projection consumers must inspect bounds before claiming completeness.
