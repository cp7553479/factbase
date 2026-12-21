# Factbase architecture

Factbase uses one semantic model from storage to adapters. Every knowledge entity is represented as a **Node** (the persisted `store.Node` envelope and the domain `Entity`/`KnowledgeObject` view). A **Relation** connects Nodes through `ObjectRef`; a `Locator` (`ObjectRef` in Python) is the stable `factbase://ID#REV` locator used when an operation needs identity and an optional revision.

## Layers

| Layer | Responsibility | Does not do |
|---|---|---|
| Content and resources | Markdown, structured values, registered files, representations, hashes, and locators | Decide application workflows |
| Locator/ObjectRef | Typed knowledge objects, directed edges, evidence/source links, stable identity | Own transactions or transport concerns |
| Store and Revision | SQLite persistence, immutable append-only revisions, snapshots, tombstones, indexes, atomic file replacement, read-back checks | Interpret domain policy |
| Application service and operation protocol | `Factbase`/`dispatch`, operation validation, middleware, transactions, serialization, and post-write verification | Expose a second domain model per adapter |
| Retrieval and reasoning indexes | Exact/fuzzy search, optional vector candidate recall, graph traversal, bounded RDF/RDFS/OWL reasoning | Turn candidates or entailments into unquestioned facts |
| Adapters | CLI and SDK today; future HTTP/MCP hosts may translate I/O | Reimplement domain logic or transaction semantics |

Dependencies point inward: adapters → application service → retrieval/domain/store. Providers and connectors are application-level integrations over the same model. Observation, source, and evidence are application extensions composed from Nodes and Relations; they are not independent storage subsystems. `cite` records a source relation/reference, and `observe` adds time, quality, and provenance fields to a Node.

## Write/read path

A write enters through an operation, is validated by `Factbase`, is committed by `Store` as a new Revision, and is read back before the result is returned. A read resolves a Locator/ObjectRef, selects the current revision or an explicit snapshot, then applies progressive disclosure. Search and vector recall return bounded projections or candidates with diagnostics; they never replace the canonical Node or silently write facts.

## Deliberate boundaries

SQLite is the current Store implementation, not the semantic model. RDF/Turtle and bounded reasoning are indexes/exports, not a second truth store. Embedding providers are optional and external; without one, semantic search is unavailable. Hosted HTTP/MCP services, full OWL-DL/SHACL/SPARQL, federation, permissions, automatic unit conversion, and conflict arbitration remain outside this repository.

The authoritative operation surface remains `schema --json` and each command's `--help`. `SKILL.md` describes agent workflows; `AGENTS.md` describes engineering constraints and verification.
