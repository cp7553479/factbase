# Semantic contract

[中文版本 / Chinese version](semantic-contract_CN.md)

This contract defines Factbase's minimum semantics. It does not require a full ontology, mandatory provenance, or human review for every object.

## Architecture and boundaries


The standard boundary is intentionally limited. Entities and relations can map to RDF/Turtle; types and predicates can map to RDFS/OWL; Factbase stores and retrieves these structures without requiring an OWL reasoning engine. Relation queries and bounded path traversal are core retrieval. Domain/range constraints and provenance can map to SHACL/PROV concepts, while OWL reasoning, full SHACL validation, SPARQL execution, hosted HTTP/MCP service, and Postgres backend remain external or out of scope.

### Extensions

Factbase supports trusted local Python extensions through `.factbase/app.py`. Extensions are reviewed and run with current process permissions; safe mode skips them. Service hosting and lifecycle management remain outside the core. Factbase does not implement HTTP/MCP hosting.

## Core terms

- **Resource**: a stable referenceable object, including entities, relations, or file resources.
- **Entity**: a typed knowledge resource with fields/body, relations, and revision history.
- **Assertion/Observation**: an authored statement or time/provenance-bearing measurement. **Derived** values remain distinct and are reproducible from inputs and FEL.
- **Provenance/Audit**: optional source/locator records and verifiable transaction, constraint, hash, read-back, and citation checks. They do not prove external truth or impose a review gate.


## Disclosure and operation rules

Search, discovery, and views return existing short fields (`name`, optional `summary`, `id`, `type`, `ref`) plus bounded diagnostics. Missing fields remain absent. `read` is the explicit deep read. Limits, depth, budgets, `next_offset`, `truncated`, `missing`, and `unindexed` are part of the boundary.

All writes use one transaction and return read-back data. Relations use `ObjectRef`; exact values use Decimal strings or `Decimal`, never floats. Formula evaluation is closed and bounded. Extensions run with current user permissions, are not a sandbox, and are bypassed by `--safe`.

## Acceptance matrix

| Contract | Minimum acceptance | Current status |
|---|---|---|
| Assertion/observation/derived | Original and derived values distinguishable and traceable | Implemented in the current observation/FEL surface |
| Provenance/audit | Optional evidence, internal quote/offset checks, transaction read-back | Implemented; external URL content is not fetched |
| Progressive disclosure | Short summaries; explicit deep reads; pagination diagnostics | Implemented |
| Standards | Structured relation retrieval and external interoperability boundary | Implemented; full engines are out of scope |
| Views/connectors | Read-only allowlisted views and bounded external projections | Implemented; no federation or permission system |
| Financial observations | Decimal value, period, currency, unit, quality/provenance fields | Implemented by observation tests; no conversion or arbitration |

## Adapter boundary

The Application Service is shared by the CLI and SDK. HTTP API and MCP hosting remain adapter responsibilities. Store owns persistence, while Entity/Relation values form the semantic layer. Ontology/RDF/OWL export is bounded interoperability. A Vector candidate index and Connector are rebuildable or read-only projections. OKF providers are trusted adapters; a Python knowledge entity executes only when it is read live. Progressive disclosure (渐进式披露) keeps deep fields explicit, and every operation reports bounded budget diagnostics.
