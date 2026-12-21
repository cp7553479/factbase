# Semantic contract

[中文版本 / Chinese version](semantic-contract_CN.md)

This contract defines Factbase's minimum semantics. It does not require a full ontology, mandatory provenance, or human review for every object.

## Architecture and boundaries

Factbase is a local-first, headless knowledge layer. Every knowledge entity is a **Node**; **Relation** connects Nodes and **Locator/ObjectRef** identifies a Node as `factbase://ID#REV`. The **Application Service** (`Factbase`/`dispatch`) is the single domain boundary; the **CLI** and **SDK** are adapters. An HTTP API or MCP adapter, if added by a host, must reuse it. The **Store** owns SQLite revisions, snapshots, file registration, indexes, atomic replacement, and read-back checks. **Entity/Relation** are domain objects. **Ontology/RDF/OWL** mappings remain bounded. The **Vector candidate index** returns budgeted candidates only. **Connector** adapters are read-only, budgeted projections. **OKF providers** scan Markdown/Python metadata without executing Python. Observation, source, and evidence are application extensions over Nodes/Relations, not independent subsystems. All layers preserve progressive disclosure (渐进式披露) and explicit `budget` limits.

The standard boundary is intentionally limited. Entities and relations can map to RDF/Turtle; types and predicates can map to RDFS/OWL; Factbase provides bounded RDFLib/OWL-RL and RDFS reasoning with explainable entailments. Domain/range constraints and provenance can map to SHACL/PROV concepts, but full SHACL validation and PROV runtime behavior are outside the core. `search`, `find`, and `query` are restricted lookups. Full OWL-DL reasoning, SPARQL execution, hosted HTTP/MCP service, and Postgres backend are outside the core scope.

### Plugin Manifest and Plugin Registry

Factbase supports declarative, repository-local plugin declarations. The registry is `.factbase/plugins.json` and contains manifests only, not knowledge data. `plugin-list` lists declarations; `plugin-register --path MANIFEST` registers a JSON manifest from a file, while `plugin-register --manifest JSON` registers inline JSON; `plugin-remove ID` removes a declaration. A manifest requires `id`, `kind`, and `transport`. Supported kinds are `mcp`, `http`, `reasoner`, and `visualization`; supported transports are `stdio` and `http`. These operations validate and persist declarations only: they do not install packages, launch processes, authenticate, or health-check services. Factbase does not implement HTTP/MCP hosting.

## Core terms

- **Resource**: a stable referenceable object, including entities, relations, or file resources.
- **Entity**: a typed knowledge resource with fields/body, relations, and revision history.
- **Representation**: a carrier such as Markdown, a record, PDF, image, or registered codec. Entity content hash and file-byte `sha256` are independent.
- **Assertion/Observation**: an authored statement or time/provenance-bearing measurement. **Derived** values remain distinct and are reproducible from inputs and FEL.
- **Revision**: an append-only immutable change. `expected` detects optimistic conflicts; delete writes a tombstone; recovery creates a new revision.
- **Provenance/Audit**: optional source/locator records and verifiable transaction, constraint, hash, read-back, and citation checks. They do not prove external truth or impose a review gate.

Stable local references use `factbase://ID#REV`. Local file URLs are implementation details. `valid_time` describes when an observation is true; `as_of` selects a revision or snapshot and does not refresh or reinterpret it. Dynamic metadata is descriptive: no network refresh, automatic conflict resolution, or dependency recomputation occurs.

## Disclosure and operation rules

Search, discovery, and views return existing short fields (`name`, optional `summary`, `id`, `type`, `ref`) plus bounded diagnostics. Missing fields remain absent. `read` and `fetch` are explicit deep reads. Limits, depth, budgets, `next_offset`, `truncated`, `missing`, and `unindexed` are part of the boundary.

All writes use one transaction and return read-back data. Relations use `ObjectRef`; exact values use Decimal strings or `Decimal`, never floats. Formula evaluation is closed and bounded. Extensions run with current user permissions, are not a sandbox, and are bypassed by `--safe`.

## Acceptance matrix

| Contract | Minimum acceptance | Current status |
|---|---|---|
| Resource/entity/representation | Stable IDs; structured and file representations distinct; hashes separate | Implemented |
| Assertion/observation/derived | Original and derived values distinguishable and traceable | Implemented in the current observation/FEL surface |
| Revision/dynamic | Append-only revisions, expected conflicts, fixed revision, snapshots/as-of | Implemented |
| Provenance/audit | Optional evidence, internal quote/offset checks, transaction read-back | Implemented; external URL content is not fetched |
| Progressive disclosure | Short summaries; explicit deep reads; pagination diagnostics | Implemented |
| Standards | Bounded Turtle export with namespace and losses | Implemented; full engines are out of scope |
| Views/connectors | Read-only allowlisted views and bounded external projections | Implemented; no federation or permission system |
| Financial observations | Decimal value, period, currency, unit, quality/provenance fields | Implemented by observation tests; no conversion or arbitration |
| Multimodal resources | Byte hash, representation metadata, locator, derived chain | Implemented by representation tests |

Evidence for the current implementation is in `fb-cli/tests/test_architecture_contract.py`, `test_batch_b_observation.py`, `test_batch_c_representation.py`, `test_batch_d_dynamic.py`, `test_batch_e_rdf.py`, and `test_batch_f_views.py`. Exact operation names and parameters come from `schema --json` and operation help.