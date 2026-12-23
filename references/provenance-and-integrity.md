# Provenance and integrity boundaries

This reference defines how durable state, source representations, and evidence remain inspectable. It does not define a domain-specific research workflow.

## Store and revisions

`Store` is the only persistence and version authority. Node and Relation writes append immutable `Revision` records through the existing transaction boundary, optimistic revision checks, and read-back verification. `log` includes tombstones; `diff` compares revisions; `snapshot` names a committed state; `as_of` and explicit revisions freeze reads.

Deletion appends `status=deleted` and removes a clean managed document when applicable. `restore` appends a new revision from the tombstone or selected historical revision; it does not rewrite or erase history. Indexes, exports, caches, files, and integrations are projections or representations, never an alternate source of facts.

## Source, evidence, and locator

A source is a registered or cited representation. Evidence is an evidence-kind Node referenced by `ObjectRef`, optionally pinned to an evidence revision, and may carry source metadata, quote/offset information, and collection data. A Relation or Node claim can point to evidence; evidence is not itself a Relation and registration or citation is not proof of external truth.

`locator` identifies a bounded position in a source or resource. URLs can be registered as citations, but Factbase does not fetch them. Pinned object references and evidence revisions must remain pinned when the contract requires historical reproducibility.

## Hashes and files

Node `content_hash` covers normalized knowledge content. A registered file's SHA-256 covers its original bytes. These hashes are distinct. Store verifies registered bytes before reading them, stages changes, and uses atomic replacement/reconciliation. Do not read around Store or mutate managed files outside its file boundary.

`check` audits references, citations, formulas, integrity, and document drift. Diagnostics are bounded and must remain visible. A failed or missing resource is not silently substituted with different historical content.

## Single truth boundary

Derived observations, provider captures, vector hits, connector rows, and RDF exports must retain their derived/projection status. They may reference canonical objects and revisions but cannot silently assert or replace them. Preserve conflicts as separately sourced assertions; conflict arbitration is outside the core.
