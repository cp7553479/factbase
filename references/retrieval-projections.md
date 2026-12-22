# Retrieval and projection boundaries

This reference covers implemented candidate retrieval and read-only projections. Retrieval is not a second fact layer.

## Unified retrieval

- `search` is the shared candidate entry point across database records, registered documents, dynamic Python knowledge, and optional semantic recall.
- `query` filters live nodes by exact field matches; it is not full-text or vector search.
- Both return bounded results and preserve `limit`, `offset`, page size, sorting, and diagnostics such as `truncated`, `missing`, and `unindexed`.
- `SearchHit` is the common compact envelope. It identifies the object/reference, source kind, short fields, and optional score metadata. Use `read` or `fetch` for bodies and deep evidence.

`scope` selects `all`, `database`, `document`, `python`, or `semantic`. Ordinary search must remain usable when an optional source is unavailable. Search hits, connector rows, formula results, and entailments must retain their status and must not be presented as authored facts.

## Catalog and indexes

The catalog/path index and exact/fuzzy search indexes are rebuildable projections. `reindex` repairs the document path index without revising facts. A projection may cache references and derived search fields, but Store identity and revisions remain authoritative. Indexes never become a second persistence or truth store.

## Dynamic and semantic sources

Registered Python knowledge is executed to confirm the current candidate. A non-match removes that provider from the current cache; a match replaces its current value. There is no implied TTL or cache history. A live provider result is a dynamic representation until explicit `capture` or write creates a revisioned Node.

Semantic/vector recall is optional. It participates only when both an embedding provider and vector index are available, returns `source_kind=semantic` with score/model metadata, and is bounded by the normal search limits and budgets. Vectors store references and index metadata, not semantic truth. Missing embedding support contributes no semantic hits and must not block exact search.

## Read-only projections

`discover`, `view-query`, and connector operations expose bounded projections. Views are allowlisted and read-only; connectors expose external or auxiliary data without importing or writing revisions. SQL text is specific to the SQLite connector and is not a general Factbase query contract. Projection consumers must inspect bounds before claiming completeness.
