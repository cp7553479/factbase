# Factbase engineering rules

Factbase is a local-first knowledge layer. Keep this file limited to implementation constraints; project introduction and command usage belong in `README.md`, agent workflows in `SKILL.md`, and the architectural explanation in `docs/architecture.md` / `docs/architecture_CN.md`.

## Canonical concepts

- `Factbase` is the runtime infrastructure facade; `Operation` is the serializable application command/result boundary. A business `Project` is the consuming repository context, not a Factbase domain object.
- `Node` is the persisted knowledge unit; `Relation` is a typed edge between nodes; `ObjectRef`/`Locator` identify a node or bounded source position. `evidence` and `source` are distinct representations/claims, not synonyms for `Relation`.
- `Store` owns persistence; `Revision` is its immutable version envelope. `Provider` supplies live or captured representations, `Connector` exposes bounded read-only projections, `Index` is a rebuildable search/cache projection, and `Reasoner` derives bounded explainable entailments.
- `Plugin Manifest` is a validated declarative service declaration; `Plugin Registry` is the repository-local declaration store. Plugin kinds are `mcp`, `http`, `reasoner`, and `visualization`; transports are `stdio` and `http`. Registration does not install packages, authenticate, launch, or health-check services.

## Semantic model and ownership

- Treat `Node`, `Relation`, and `ObjectRef` as the shared semantic primitives. In the current Python implementation, `store.Node`/`store.Revision` are persistence envelopes, `Entity` and `Relation` are domain values, `KnowledgeObject` is the protocol, and `ObjectRef` is the endpoint reference. Do not introduce a parallel object or identity model.
- `Store` and its append-only `Revision` history are the only persistence and version source. SQLite, registered files, snapshots, tombstones, atomic replacement, and read-back checks are Store concerns; indexes and exports are projections or caches, never a second truth store.
- Route business behavior through `Factbase` operations and `dispatch`/`Transaction`. A write must use the existing transaction boundary, optimistic revision checks, rollback behavior, and read-back verification; post-commit failures must remain distinguishable as `CommittedError`.
- Keep `Provider`, `Connector`, `Index`, and `Reasoner` as adapters/extensions over the same model. Providers may produce live or captured nodes; connectors are bounded read-only projections; vector indexes are optional candidate caches; reasoning is bounded and explainable. None may create an independent persistence system or silently assert retrieved/inferred content as authored fact.
- Model observations, sources, evidence, financial profiles, and representations with Nodes, Relations, and Revisions. Extend the existing operation/data shapes rather than adding a storage subsystem, identity scheme, or revision mechanism.

## Boundaries and operation protocol

- Keep Factbase focused on the knowledge layer: Nodes, Relations, ObjectRefs, Store/Revisions, application operations, retrieval/reasoning indexes, and adapters. Project management, research workflow orchestration, and Agent decisions about source truth or research conclusions belong to the consuming project or skill.
- Preserve the dependency direction: adapters (CLI, SDK, API, MCP) translate input/output and share application semantics; they must not duplicate domain logic or transaction rules. Hosted HTTP/MCP services remain host responsibilities and must reuse the application service when added.
- Keep one authoritative fact layer. External databases and resources enter through bounded providers/connectors or explicit representations; indexes, exports, caches, and integrations reuse Store identity and revisions rather than creating a second source of facts.
- Use `Intent → optional Plan → Operation → Result` when adding or exposing capabilities. Plans are optional; operations are the executable application contract and results must remain serializable and consistent across adapters. The canonical `OperationSpec` is produced by the existing decorator/registry path and is the sole source for name, description, parameters, mode, and handler metadata consumed by Factbase schema and CLI. Its description is concise Agent-facing guidance: what problem the operation solves, when to choose it, and the important input/output contract; do not turn every description into a tutorial. Future extensions reuse these operation and transaction semantics.
- Keep retrieval and reasoning separate. Exact/fuzzy search, `find`/`query`, navigation, and vector recall retrieve bounded candidates or projections. Graph traversal and bounded RDF/RDFS/OWL-style reasoning may derive explainable entailments; search results and entailments never replace canonical Nodes or write facts implicitly. Full OWL-DL, enterprise data-platform concerns, SHACL, PROV runtime, SPARQL, federation, permissions, automatic unit conversion, and conflict arbitration remain outside the core.

## Result and safety conventions

- Preserve progressive disclosure: discovery and summary results expose compact existing fields; deep fields, bodies, evidence, traces, and resources require explicit expansion/read operations.
- Omit absent or empty optional fields instead of inventing placeholders. Preserve established defaults and make default behavior explicit at the operation boundary; do not change a default merely to simplify an adapter.
- Keep limits, depth, offsets, row/byte/time budgets, `truncated`, `next_offset`, `missing`, and `unindexed` diagnostics visible and bounded. Fail near the operation or adapter boundary that owns the invalid input, with stable actionable errors; do not add broad defensive layers that obscure the source.
- Preserve exact numeric semantics: use `Decimal` or decimal strings, never floats for business quantities. Keep content hashes separate from source-file byte hashes, and keep evidence/reference revisions pinned when the contract requires them.
- Treat `factbase://ID#REV` and resolved `ObjectRef` values as canonical identity. Aliases, paths, and metadata IDs are resolution inputs, not new identities; provider parameters are execution inputs and must not alter identity.
- Treat `as_of` and explicit revisions as fixed historical selectors. They must not refresh resources, reinterpret dynamic metadata, or resolve aliases/components beyond the selected boundary; live provider output must be captured as a new revision when persistence is intended.
- Treat registered Markdown and external files as representations whose bytes are hash-verified by the Store. Do not read around the Store, mutate source files outside its staging/atomic replacement path, or conflate a file representation with a second entity model.
- Treat extensions as trusted code under current permissions, not as a sandbox. Preserve review/fingerprint/trust behavior and the safe mode; do not imply that loading a provider proves external truth.

## Change discipline

- Prefer narrow interfaces and reuse existing primitives, operations, and validation. Keep `docs/architecture*.md`, `docs/semantic-contract*.md`, schemas, adapters, and implementation aligned; verify claims against the current modules rather than documenting intended architecture as fact.
- Do not add CLI tutorials, user workflows, benchmarks, or production-code changes to this file. Commit verified changes to the current branch; do not push unless explicitly requested.
