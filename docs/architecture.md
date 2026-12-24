# Factbase architecture and semantic model

Factbase is a local-first knowledge layer. Its canonical state is a revisioned graph of Nodes and Relations stored by one Store. The CLI and Python SDK expose the same application operations; they are adapters, not separate domain models.

This document describes the implementation in this repository. The executable operation contract is `schema --json` and each operation's `--help`; this article explains the concepts and their boundaries.

## 1. The model in one view

- A **Relation** is a typed, directed edge stored as its own revisioned object. It has a source and target `ObjectRef`, a relation type, optional content, evidence, validity bounds, category, and optional `confidence`. Relations are not merely fields on the source node, even though an Entity may expose convenient relation data.
- An **ObjectRef** is an endpoint reference: an object ID with an optional pinned revision. The canonical external locator is `factbase://ID#REV`; an omitted revision means the live/current object. Paths, aliases, and metadata IDs are resolution inputs, not alternative identities.

A useful distinction is: Node and Relation are semantic objects; ObjectRef identifies them; Revision makes their history addressable; Store makes that state durable.

## 2. Ownership and dependency direction

The implementation has one inward dependency direction:

```text
CLI / SDK adapters
        |
Factbase application service and dispatch
        |
operations, validation, transactions, middleware, read-back checks
        |
Node / Relation / ObjectRef domain values
        |
```

The source tree follows the same ownership boundaries:

```text
factbase_cli/
├── runtime/        operation specs, dispatch, transactions, trust loading
├── operations/     grouped application commands and shared write helpers
├── persistence/    database index structures
├── projections/    search, navigation, views, semantic recall, text windows
├── formulas/       FEL decimal expressions
├── retrieval/      relation traversal, ontology lookup, search projections
├── integrations/   OKF, providers, documents, templates, RDF
├── factbase.py     stable Factbase facade and SDK entry point
├── application.py  component registry and trusted application loader
├── entity.py       domain values
└── store.py        stable Store entry point
```

The top-level facade and core modules remain stable import boundaries. Feature
implementations live in the grouped packages and are composed by `Factbase`.


Adapters translate input and output. The current adapters are the CLI and Python SDK. Trusted Python extensions in `.factbase/app.py` remain a local runtime mechanism; hosted HTTP/MCP services are outside this repository.

## 3. Store and Revision

`Store` owns SQLite persistence and the filesystem boundary. Its concerns include:

- the append-only `revisions` table and immutable revision rows;
- SHA-256 verification, staging, atomic replacement, and interrupted-write reconciliation;
- read-only sessions and the database structures used by rebuildable SQLite/catalog indexes.

The application dispatch refreshes the catalog projection for newly appended
revisions before commit. The catalog remains rebuildable and does not become a
second source of facts.





**Evidence** is a normal evidence-kind Node referenced by ObjectRef, optionally pinned to an evidence revision. Validation checks that the referenced node is evidence and, when supplied, verifies its binding to the claim. Evidence can carry a source and a locator, quote or offset information, and collection metadata. The `cite` operation records an independent URL or pinned object citation with locator and collection metadata; it does not fetch URL content.

Evidence is provenance for a stored claim, not a proof that an external source is true. Evidence is also not the same as a Relation: a relation may carry evidence references, while an evidence Node records the supporting material or citation.


## 5. Provider and Connector


An embedding provider is a narrower optional interface (`embed(texts)`) used only for semantic candidate recall. Without one, `search --scope semantic` contributes no semantic hits.

A **Python entity** is the live Provider path: a registered project file whose `FACTBASE_ENTITY` declaration supplies its metadata and whose `get(context, params)` runs only when the entity is read live. See [python-entities](../references/python-entities.md).

A **Connector** is a bounded, read-only projection adapter for an external or auxiliary source. It exposes a manifest and bounded `read`, `describe`, or `query` operations. The built-in SQLite connector accepts read-only `SELECT` queries and returns budgeted rows with a `truncated` flag. Connectors do not write Factbase revisions, silently import facts, or provide federation and permissions.

The boundary is therefore:

| Component | Produces | Persistence authority | Main limit |
|---|---|---|---|
| Connector | read-only external projection | external source, not Factbase | allowlist/manifest and row budget |
| Embedding provider | vectors for query/indexing | no semantic truth | optional dependency |
| Python entity | live result of `get(context, params)` | none; the result is a dynamic representation | registered declaration and read limits |

## 6. Index and relation traversal

An **Index** is a rebuildable projection or cache. Exact search, fuzzy search, path/catalog indexes, views, and the SQLite vector table improve lookup without becoming a second fact store. The vector index stores `factbase://` references, text, hashes, model/version metadata, and vectors. The semantic scope of `search` ranks candidates within `limit` and `budget`; it does not replace canonical Nodes and never writes an inferred or retrieved fact.

`search` retrieves knowledge entities through structured fields and bounded graph-aware matching. `full_text_search` independently retrieves Markdown and PDF text as `document_chunk` hits. Semantic recall is attempted only when an embedding provider and vector index are available; unavailable providers are treated as an absent optional source, so ordinary search remains usable. Semantic hits carry `source_kind=semantic` plus score metadata, and participate in the same filtering, stable sorting, offset, limit, and page-size handling. Entity search scope selects `all`, `entity`, `python`, or `semantic` without requiring a source choice for normal searches; Python entities are matched by declared metadata and are never executed by search.


Relation traversal derives bounded paths from canonical graph edges. `path` and `trace` are retrieval operations. Structured relations can be consumed by external RDF/OWL tools, but the public CLI does not provide an export operation. External derived results are not authored Nodes or implicit writes.

RDF/Turtle export, RDFS/OWL-style rules, and mappings of domain/range or provenance concepts are interoperability features outside the public CLI surface. The repository does not implement complete OWL-DL reasoning, a general SPARQL engine, full SHACL validation, or runtime PROV behavior.

## 7. Operation and Adapter boundaries

The normal path is:

1. An adapter selects an operation from the registered `OperationSpec`.
2. `dispatch` opens a read or write Store session, validates parameters and, for an operation with a `commit` hook, settles its input, then runs middleware/policy hooks.
3. The handler reads or changes Nodes and Relations through the existing transaction boundary.
4. Write operations run graph/integrity checks, commit append-only revisions and file changes atomically, and perform read-back verification.
5. The adapter serializes the result, preserving bounded diagnostics such as `limit`, `depth`, `budget`, `offset`, `next_offset`, `truncated`, `missing`, and `unindexed` where applicable.

Discovery and search return compact projections by default. Deep fields, bodies, evidence, and traces require explicit read/expansion. Missing optional fields remain absent; adapters must not invent placeholders or infer a second contract.

## 8. Explicit non-goals

This repository is not a hosted HTTP or MCP service, a federated database, a permission system, or a semantic reasoning engine. Relation traversal and structured queries are core retrieval. Full OWL-DL, SHACL, SPARQL, PROV runtime semantics, automatic unit conversion, network URL retrieval, and automatic conflict arbitration are outside the implemented core.

The implementation should continue to add capabilities by reusing Node, Relation, ObjectRef, Store/Revision, OperationSpec, and the existing adapter boundaries rather than introducing another identity, persistence, or truth layer.

## Search source boundaries

The regular `search` entry point combines bounded sources without changing their matching semantics: records and registered Markdown files use the catalog search, and registered Python entities are catalog rows matched by their declared metadata. No search source executes code. A Python entity runs only when `read` is called on it live, and its result is a dynamic representation that is never stored as a search hit. All returned hits use the flat `SearchHit` shape; SQL text remains specific to the SQLite connector.
