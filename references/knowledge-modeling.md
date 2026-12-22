# Knowledge modeling boundaries

This reference defines the implemented modeling primitives. It is an infrastructure contract, not a domain research method.

## Core objects

- **Node** is the persisted knowledge unit. It has a stable `id`, revision, type, name, content or representation, optional metadata, and optional `confidence`. Deleted nodes remain addressable through tombstone revisions.
- **Relation** is a typed, directed, independently revisioned edge. It has `source` and `target` `ObjectRef`s, a relation type, optional content, validity bounds, evidence, and optional `confidence`. Do not flatten a relation into an unversioned node field when it has its own lifecycle.
- **ObjectRef** identifies an object by ID and may pin a revision. `factbase://ID#REV` is the canonical external form; aliases, paths, and metadata IDs are resolution inputs, not identities.
- **Revision** is an immutable historical record of a Node or Relation. Writes append revisions and use optimistic expected-revision checks. `as_of` and explicit revisions select history; they do not refresh live providers.

## Lightweight vocabulary

`Type`, `Property`, and relation definitions are ordinary definition Nodes persisted through the same Store/revision path. `type-define`, `property-define`, and `relation-define` provide bounded validation and constraints. This is not a complete OWL, SHACL, or schema-federation layer.

A Property may be inline in node content or represented as an independent Node when it needs its own identity, provenance, or history. Do not add a parallel object, identity, or storage model.

## Confidence and content

`confidence` is an optional simple attribute on Nodes and Relations. It is not an evidence-strength taxonomy, automatic truth score, or arbitration mechanism. Exact quantities use decimal semantics; Factbase does not silently convert units or currencies.

Keep authored facts, derived observations, provider results, search hits, and reasoner entailments distinguishable. Retrieval and inference do not create authored Nodes or Relations implicitly. Extend existing primitives and operation shapes rather than introducing domain-specific storage subsystems.

## Ownership

`Store` owns persistence and revision history. `Factbase` operations and `Transaction` own validation, concurrency, atomic writes, and read-back. CLI, SDK, API, and MCP are adapters over the same application boundary and must not duplicate domain semantics.
