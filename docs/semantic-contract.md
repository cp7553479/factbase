# Semantic contract

[中文](semantic-contract_CN.md) · [Architecture](architecture.md) · [Operation reference](../references/sdk/api-reference.md)

Use this contract to decide what a caller can store, what a result represents and which checks belong to the consuming project.

## Identity and history

- **Entity/Relation**. An entity is the value of a revisioned node. A relation is a current directed triple of subject, predicate and object IDs. `add` and `remove` change membership. `triples` selects current matches, and `distinct` lists the IDs at one position. A historical node read omits current triples.
- **Resource**. `register` binds an existing Markdown or declared Python file in place. Paths, aliases and names resolve to IDs. An `ObjectRef` can pin a node as `factbase://ID#REV`. A locator identifies a page, line, character offset or quotation within a source.
- **Store**. A write runs in one transaction. `expected` guards against a stale node revision. Deletion leaves a tombstone. Back up the project files and `.factbase/facts.sqlite` together. The database holds node revisions and the RDFLib graph.

## References and observations

Measurements are ordinary project records. Review and register the optional [type definitions](../references/modeling/observation-types.md), then use `write` with a subject, metric, period, value and unit. A reference is optional and pins a source revision with an optional locator. The money subtype also requires currency. Preserve precision with decimal strings or `Decimal` and pin input revisions for reproducible calculations.

A `[[cite:ID]]` mention in a Markdown body is listed by `cite` and resolved in the selected view. Factbase records a URL and never fetches it. `check` can detect broken references, file drift and invalid constraints. It does not compare a locator with the source. The consuming project evaluates sources, resolves conflicts and handles conversions. Follow [a filing back to its references](../references/modeling/research-workflow.md).

## Progressive disclosure (渐进式披露)

`ls` browses registered directories. `find` and graph hits expose stored metadata, custom properties and one page of direct edges. Neighbors remain IDs. Follow `next_offset` separately for hits and edges. Phrase hits include snippets with locators. Use `read` for content and `triples` for direct relations.

`read --view types` shows the definitions pinned to a revision. Respect each operation's depth, row, byte or time budget. Check `truncated`, `missing` and `unindexed` before treating results as complete.

## Adapter boundary

| Component | Responsibility |
| --- | --- |
| Application Service | CLI and SDK share operation specifications and dispatch. HTTP API and MCP hosting belong to external adapters. |
| Ontology/RDF/OWL | [Project declarations](../references/sdk/vocabulary.md) support class and property inheritance, domain and range inference and SHACL validation. Full OWL reasoning and federation remain external. |
| Vector candidate index | Supplies optional recall. Candidates need source review before inclusion as facts. |
| OKF providers and project extensions | Local code runs with current permissions. `--safe` skips project extensions. Only a live `read` executes a registered Python entity. |
