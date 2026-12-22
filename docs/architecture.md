# Factbase architecture and semantic model

Factbase is a local-first knowledge layer. Its canonical state is a revisioned graph of Nodes and Relations stored by one Store. The CLI and Python SDK expose the same application operations; they are adapters, not separate domain models.

This document describes the implementation in this repository. The executable operation contract is `schema --json` and each operation's `--help`; this article explains the concepts and their boundaries.

## 1. The model in one view

- A **Node** is the persisted knowledge unit. It has a stable `id`, a current revision, a type, a name, structured content or a text/file representation, optional metadata, optional `confidence`, and a deleted flag expressed as `status=deleted`. `store.Node` is the persistence envelope; `Entity` is the Python domain value used for ordinary nodes.
- A **Relation** is a typed, directed edge stored as its own revisioned object. It has a source and target `ObjectRef`, a relation type, optional content, evidence, validity bounds, category, and optional `confidence`. Relations are not merely fields on the source node, even though an Entity may expose convenient relation data.
- An **ObjectRef** is an endpoint reference: an object ID with an optional pinned revision. The canonical external locator is `factbase://ID#REV`; an omitted revision means the live/current object. Paths, aliases, and metadata IDs are resolution inputs, not alternative identities.
- A **Revision** is an immutable version of one Node or Relation. Writes append revisions; updates use optimistic `expected` checks; deletion appends a tombstone; recovery and revert append new revisions rather than changing history.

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
Store, revisions, registered representations, rebuildable indexes
```

The source tree follows the same ownership boundaries:

```text
factbase_cli/
├── runtime/        operation specs, dispatch, transactions, trust loading
├── operations/     grouped application commands and shared write helpers
├── persistence/    database index structures
├── projections/    search, navigation, views, semantic recall, text windows
├── reasoning/      FEL, graph traversal, ontology, rules, entailment
├── integrations/   OKF, providers, plugins, documents, templates, RDF
├── factbase.py     stable Factbase facade and SDK entry point
├── application.py  component registry and trusted application loader
├── entity.py       domain values
└── store.py        stable Store entry point
```

The top-level facade and core modules remain stable import boundaries. Feature
implementations live in the grouped packages and are composed by `Factbase`.

`Factbase` is the runtime facade. `OperationSpec` is the serializable application boundary: operation name, description, mode, parameters, and handler metadata are registered once and consumed by dispatch, the schema, and adapters. `Transaction` provides the public operation boundary on one connection and snapshot. A write runs in one Store transaction, then the application reads back the committed revision before returning the entity result. Post-commit callback failures are reported as `CommittedError`; they do not turn a committed write into an uncommitted one.

Adapters translate input and output. The current adapters are the CLI and Python SDK. The repository contains plugin-manifest declarations for `http`, `mcp`, `reasoner`, and `visualization`, but registration only validates and stores JSON declarations. It does not install packages, start services, authenticate, or implement HTTP/MCP hosting.

## 3. Store and Revision

`Store` owns SQLite persistence and the filesystem boundary. Its concerns include:

- the append-only `revisions` table and immutable revision rows;
- current-row lookup, historical reads, snapshots and `as_of` cutoffs;
- tombstones, optimistic revision conflicts, and recovery/revert;
- registered Markdown and binary-file representations;
- SHA-256 verification, staging, atomic replacement, and interrupted-write reconciliation;
- read-only sessions and the database structures used by rebuildable SQLite/catalog indexes.

The application dispatch refreshes the catalog projection for newly appended
revisions before commit. The catalog remains rebuildable and does not become a
second source of facts.

SQLite is an implementation of Store, not the semantic model. Registered files are representations of Nodes. A file's byte hash is distinct from a Node content hash. Store reads file bytes only after verifying the registered hash; a missing or changed file is not silently treated as the historical content.

`as_of` and an explicit revision are historical selectors. They freeze the selected boundary; they do not refresh a provider, reinterpret dynamic metadata, or create a new revision. A live provider result becomes durable only through an explicit capture/write operation.

## 4. Representations, Evidence, and citations

A Node's content is represented by a portable `Content` envelope. It can hold structured records, text/Markdown, exact decimal values, expressions, or a registered file. Resource metadata can include media type, representation kind, locator metadata, and `derived_from`. These fields describe how content is carried; they do not create a second entity identity.

**Evidence** is a normal evidence-kind Node referenced by ObjectRef, optionally pinned to an evidence revision. Validation checks that the referenced node is evidence and, when supplied, verifies its binding to the claim. Evidence can carry a source and a locator, quote or offset information, and collection metadata. The `cite` operation records an independent URL or pinned object citation with locator and collection metadata; it does not fetch URL content.

Evidence is provenance for a stored claim, not a proof that an external source is true. Evidence is also not the same as a Relation: a relation may carry evidence references, while an evidence Node records the supporting material or citation.

Observation, financial observation, derived observation, provider capture, and review records reuse Node, Relation, ObjectRef, and Revision. They are application-level data shapes, not separate storage systems. Observation fields preserve exact decimal strings and time/provenance fields; the implementation does not perform currency or unit conversion, conflict arbitration, or automatic recomputation.

## 5. Provider and Connector

A **Provider** supplies a representation or a live result to the application. In the current implementation, the most concrete provider path is an OKF-declared Python source: Factbase reads its metadata and can execute the trusted local provider under explicit timeout and row/byte limits. `read` presents a live result without persisting it; `capture` materializes one result as a new `ProviderCapture` Node linked to the provider ID and provider revision. Providers run with current permissions and are not a sandbox; loading one does not establish external truth.

An embedding provider is a narrower optional interface (`embed(texts)`) used only for semantic candidate recall. Without one, `search --scope semantic` contributes no semantic hits.

A **Connector** is a bounded, read-only projection adapter for an external or auxiliary source. It exposes a manifest and bounded `read`, `describe`, or `query` operations. The built-in SQLite connector accepts read-only `SELECT` queries and returns budgeted rows with a `truncated` flag. Connectors do not write Factbase revisions, silently import facts, or provide federation and permissions.

The boundary is therefore:

| Component | Produces | Persistence authority | Main limit |
|---|---|---|---|
| Provider | live or captured representation/result | Store only when explicitly captured | trusted code, timeout/row/byte budgets |
| Connector | read-only external projection | external source, not Factbase | allowlist/manifest and row budget |
| Embedding provider | vectors for query/indexing | no semantic truth | optional dependency |

## 6. Index and Reasoner

An **Index** is a rebuildable projection or cache. Exact search, fuzzy search, path/catalog indexes, views, and the SQLite vector table improve lookup without becoming a second fact store. The vector index stores `factbase://` references, text, hashes, model/version metadata, and vectors. The semantic scope of `search` ranks candidates within `limit` and `budget`; it does not replace canonical Nodes and never writes an inferred or retrieved fact.

`search` retrieves knowledge entities through structured fields and bounded graph-aware matching. `full_text_search` independently retrieves Markdown, PDF, and code text as `document_chunk` hits. Semantic recall is attempted only when an embedding provider and vector index are available; unavailable providers are treated as an absent optional source, so ordinary search remains usable. Semantic hits carry `source_kind=semantic` plus score metadata, and participate in the same filtering, stable sorting, offset, limit, and page-size handling. Entity search scope selects `all`, `entity`, `python`, or `semantic` without requiring a source choice for normal searches.

Lightweight ontology definitions use the same Store and revision path. `type-define`, `property-define`, and `relation-define` persist definition Nodes with kinds `TypeDefinition`, `PropertyDefinition`, and `RelationDefinition`. Matching `*-list` and `*-describe` operations expose them, while `validate` returns bounded `valid` and structured `errors`. Existing entity content remains compatible and inline. Explicit Property objects are represented by ordinary Nodes and can be linked with existing Relations and ObjectRefs when independent lifecycle, provenance, or history is needed.

A **Reasoner** derives bounded results from the canonical graph and declared predicate/type rules. Current operations include graph inference (`infer`) and bounded RDFS/OWL-style entailment (`reason`) with depth/budget controls and optional explanations. Automatic edges are distinguishable from explicit edges and are rebuildable. Entailments are explainable read results, not authored Nodes or implicit writes.

Factbase can export a bounded Turtle view with an explicit loss report. RDF/Turtle export, RDFS/OWL-style rules, and mappings of domain/range or provenance concepts are interoperability features. The repository does not implement complete OWL-DL reasoning, a general SPARQL engine, full SHACL validation, or runtime PROV behavior.

## 7. Operation and Adapter boundaries

The normal path is:

1. An adapter selects an operation from the registered `OperationSpec`.
2. `dispatch` validates parameters, opens a read or write Store session, and runs middleware/policy hooks.
3. The handler reads or changes Nodes and Relations through the existing transaction boundary.
4. Write operations run graph/integrity checks, commit append-only revisions and file changes atomically, and perform read-back verification.
5. The adapter serializes the result, preserving bounded diagnostics such as `limit`, `depth`, `budget`, `offset`, `next_offset`, `truncated`, `missing`, and `unindexed` where applicable.

Discovery and search return compact projections by default. Deep fields, bodies, evidence, traces, and resources require explicit read/fetch/expansion. Missing optional fields remain absent; adapters must not invent placeholders or infer a second contract.

## 8. Explicit non-goals

This repository is not a hosted HTTP or MCP service, a federated database, a permission system, or a full semantic-web engine. HTTP/MCP plugin manifests are declarations only. Full OWL-DL, SHACL, SPARQL, PROV runtime semantics, automatic unit conversion, network URL retrieval, and automatic conflict arbitration are outside the implemented core.

The implementation should continue to add capabilities by reusing Node, Relation, ObjectRef, Store/Revision, OperationSpec, and the existing adapter boundaries rather than introducing another identity, persistence, or truth layer.
## Search source boundaries

The regular `search` entry point combines three bounded sources without changing
their matching semantics: database rows and registered Markdown/local files use
the catalog search; registered Python knowledge is a candidate source whose
script is executed for every search to confirm the current value. A non-matching
execution removes that provider from the current cache and contributes no old
hit. A matching execution replaces the provider's single current value. There
is no TTL, expiry test, or cache history. All returned hits use the flat
`SearchHit` shape; SQL text remains specific to the SQLite connector.
