# Semantic contract

[中文](semantic-contract_CN.md) · [Architecture](architecture.md) · [Operation reference](../references/api-reference.md)

Use this contract to decide what a caller can store, what a result represents and which checks belong to the consuming project.

## Identity and history

- **Entity/Relation**. An entity is the value of a revisioned node. A relation is a current directed triple of subject, predicate and object IDs. `add` and `remove` change membership. `triples`, `subjects`, `predicates` and `objects` select current matches. A historical node read omits current triples.
- **Resource**. `register` binds an existing Markdown or declared Python file in place. Paths, aliases and names resolve to IDs. An `ObjectRef` can pin a node as `factbase://ID#REV`. A locator identifies a page, line, character offset or quotation within a source.
- **Store**. A write runs in one transaction. `expected` guards against a stale node revision. Deletion leaves a tombstone. Back up the project files and `.factbase/facts.sqlite` together. The database holds node revisions and the RDFLib graph.

## Evidence and calculation

An assertion records a statement. An observation records a measurement. Keep its subject, period, unit, currency where applicable and evidence with the value. Use exact decimal strings or `Decimal`. A derived observation stores its [FEL expression](formulas-fel.md). Pin input revisions when a calculation must be reproducible.

`cite` records a location. It never fetches a URL. `check` can detect broken references, inconsistent internal quotations, file drift and invalid constraints. The consuming project evaluates sources, resolves conflicts and handles conversions. Follow [a filing back to its evidence](../references/research-workflow.md).

## Progressive disclosure (渐进式披露)

`ls` browses registered directories. `find` and graph hits expose stored metadata, custom properties and one page of direct edges. Neighbors remain IDs. Follow `next_offset` separately for hits and edges. `full-text-search` returns snippets with locators. Use `read` for content and direct relations.

`discover` and `view-query` expose fields allowed by the selected view. Respect each operation's depth, row, byte or time budget. Check `truncated`, `missing` and `unindexed` before treating results as complete.

## Adapter boundary

| Component | Responsibility |
| --- | --- |
| Application Service | CLI and SDK share operation specifications and dispatch. HTTP API and MCP hosting belong to external adapters. |
| Ontology/RDF/OWL | Local definitions constrain nodes and predicates. The internal Turtle projection is separate from the live graph. [External systems](ontology-comparisons.md) handle OWL reasoning, SHACL, SPARQL and federation. |
| Vector candidate index | Supplies optional recall. Candidates need source review before inclusion as facts. |
| Connector | Runs a bounded read-only projection. Results stay external unless explicitly recorded. |
| OKF providers and project extensions | Trusted code runs with current permissions. `--safe` skips project extensions. Only a live `read` executes a registered Python entity. |
