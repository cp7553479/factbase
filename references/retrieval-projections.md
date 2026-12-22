# Retrieval and projection boundaries

This reference covers implemented candidate retrieval and read-only projections. Retrieval is not a second fact layer.

## Entity and full-text retrieval

- `search` is entity retrieval. It matches Node names, types, structured content, Properties, Relation predicates/endpoints, bounded graph paths, and optional semantic representations. It never searches raw Markdown, PDF, or code bodies.
- `full_text_search` is the independent FTS operation for Markdown, PDF, and code representations. Its hits use `source_kind=document_chunk`, while entity hits use `source_kind=entity`.
- `read` retrieves complete entity content or a file representation. Evidence validation happens during explicit reads and inspection, never during search.
- `query` filters live nodes by exact field matches. Both retrieval operations preserve bounded pagination and diagnostics.
- `SearchHit` identifies the object/reference, source kind, short fields, and optional score metadata.

`search` accepts `scope=all`, `entity`, `python`, or `semantic`. `full_text_search` has no document scope on entity search. Optional semantic recall never blocks entity retrieval.

## Catalog and indexes

The catalog/path index and exact/fuzzy search indexes are rebuildable projections. `reindex` repairs the document path index without revising facts. A projection may cache references and derived search fields, but Store identity and revisions remain authoritative. Indexes never become a second persistence or truth store.

## Dynamic and semantic sources

Registered Python knowledge is executed to confirm the current candidate. A non-match removes that provider from the current cache; a match replaces its current value. There is no implied TTL or cache history. A live provider result is a dynamic representation until explicit `capture` or write creates a revisioned Node.

Semantic/vector recall is optional. It participates only when both an embedding provider and vector index are available, returns `source_kind=semantic` with score/model metadata, and is bounded by the normal search limits and budgets. Vectors store references and index metadata, not semantic truth. Missing embedding support contributes no semantic hits and must not block exact search.

## Read-only projections

`discover`, `view-query`, and connector operations expose bounded projections. Views are allowlisted and read-only; connectors expose external or auxiliary data without importing or writing revisions. SQL text is specific to the SQLite connector and is not a general Factbase query contract. Projection consumers must inspect bounds before claiming completeness.
