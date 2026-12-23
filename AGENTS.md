# Factbase engineering rules

Factbase is a local-first knowledge layer. Keep this file limited to implementation constraints; project introduction and command usage belong in `README.md`, agent workflows in `SKILL.md`, and the architectural explanation in `docs/architecture.md` / `docs/architecture_CN.md`.

## Canonical concepts

- `Factbase` is the runtime infrastructure facade; `Operation` is the serializable application command/result boundary. A business `Project` is the consuming repository context, not a Factbase domain object.
- `Node` is the persisted knowledge unit; `Relation` is a typed edge between nodes; `ObjectRef`/`Locator` identify a node or bounded source position. `evidence` and `source` are distinct representations/claims, not synonyms for `Relation`.
- `Store` owns persistence; a revision is an immutable historical record of a Node or Relation. `Provider` supplies live representations, `Connector` exposes bounded read-only projections, and `Index` is a rebuildable search/cache projection. OWL/RDFS reasoning belongs to external extensions; Factbase retains structured relation retrieval and RDF/OWL export.

## Product design philosophy

Factbase is a local-first, document-oriented ontology knowledge-base system. Its ontology layer is intentionally lightweight: the current implementation provides `type`, `property`, and `relation` definitions with bounded validation and constraints, not a complete OWL/SHACL/SPARQL stack.

Factbase follows one compact mental model: **write knowledge → read knowledge → search knowledge**. The three actions are different views of one revisioned knowledge layer, not separate products or truth systems.

- **Knowledge modeling** gives the layer its shape: `Node`, `Relation`, `Property`, `Type`, evidence, and `Revision` make knowledge identifiable, connected, inspectable, and historically traceable. Keep the ontology light; use existing primitives and provenance rather than adding parallel schemas.
- **Deep-dive knowledge mining** starts with search candidates and proceeds through explicit reads, evidence/locator inspection, relation expansion, and bounded validation before forming traceable knowledge. Search discovers; reads and evidence establish what can be understood or written. Candidates, projections, and entailments are not authored facts by themselves.
- **Self-evolution** means revising knowledge when new evidence arrives: preserve history, adjust `confidence` where appropriate, and update models or relations through explicit revisions. It does not mean autonomous truth-making or unsupervised self-rewriting.
- **Dynamic knowledge entities** let a trusted Python `Provider` refresh the current result on each call. A live result is a dynamic representation, not a persisted fact; Historical reads must remain pinned and must not refresh the provider.

These layers reinforce one another: modeling defines what can be stored, deep dives turn bounded discovery into inspectable understanding, revisions make change accountable, and providers extend the current view without erasing the boundary between live results and durable facts.

## Semantic model and ownership

- Treat `Node`, `Relation`, and `ObjectRef` as the shared semantic primitives. In the current Python implementation, `store.Node`/`store.Revision` are persistence envelopes, `Entity` and `Relation` are domain values, `KnowledgeObject` is the protocol, and `ObjectRef` is the endpoint reference. Do not introduce a parallel object or identity model.
- `Store` and its append-only revision history are the only persistence and version source. SQLite, registered files, snapshots, tombstones, atomic replacement, and read-back checks are Store concerns; indexes and exports are projections or caches, never a second truth store. Deletion is represented directly by `status=deleted`; a change reason is audit/history data, not deletion state.
- Route business behavior through `Factbase` operations and `dispatch`/`Transaction`. A write must use the existing transaction boundary, optimistic revision checks, rollback behavior, and read-back verification; post-commit failures must remain distinguishable as `CommittedError`.
- Keep `Provider`, `Connector`, and `Index` as adapters/extensions over the same model. Providers may produce live nodes; connectors are bounded read-only projections; vector indexes are optional candidate caches. External processors must not create an independent persistence system or silently assert retrieved content as authored fact.
- Keep entity metadata generic: `name`, `description`, and the file `url` are the public discovery fields, `keywords` and `aliases` are recommended, and every other field is extensible. None is required: a missing, blank, or non-string `name` falls back to the ID, such a `description` is omitted from results, and `url` is the registered path. No semantic `type` is mandatory, and domain schemas belong to the consuming project or skill.
- A Python knowledge entity is the public Provider path and a registered project file. Its top-level `FACTBASE_ENTITY` dict literal supplies the entity metadata (a declared `url` equals the registered path, and a declared `kind` is rejected because the Store reads `kind` as the type) and is stored as revision metadata; the marker `provider=python` is runtime data on the file's revisions, never the semantic `type`. Only a live `read` executes `get(context, params)` and accepts `params`, on Store-verified bytes in a child process whose working directory and import root is the project root. Database and network access lives in ordinary project-local helper modules; do not add a connector registry, credential store, database abstraction, or plugin loader for Python entities, and never execute an undeclared `.py` file.
- Model observations, sources, evidence, financial profiles, and representations with Nodes, Relations, and Revisions. Extend the existing operation/data shapes rather than adding a storage subsystem, identity scheme, or revision mechanism.

## Boundaries and operation protocol

- Keep Factbase focused on the knowledge layer: Nodes, Relations, ObjectRefs, Store/Revisions, application operations, retrieval/reasoning indexes, and adapters. Project management, research workflow orchestration, and Agent decisions about source truth or research conclusions belong to the consuming project or skill.
- Factbase stores only source-backed facts and relations, together with evidence-backed conclusions. Missing research dimensions, evidence gaps, placeholders, and absence claims are audit metadata for the consuming research workflow and must remain outside Factbase rather than being stored as facts.
- Preserve the dependency direction: adapters (CLI, SDK, API, MCP) translate input/output and share application semantics; they must not duplicate domain logic or transaction rules. Hosted HTTP/MCP services remain host responsibilities and must reuse the application service when added.
- Keep one authoritative fact layer. External databases and resources enter through bounded providers/connectors or explicit representations; indexes, exports, caches, and integrations reuse Store identity and revisions rather than creating a second source of facts.
- Use `Intent → optional Plan → Operation → Result` when adding or exposing capabilities. Plans are optional; operations are the executable application contract and results must remain serializable and consistent across adapters. The canonical `OperationSpec` is produced by the existing decorator/registry path and is the sole source for name, description, parameters, mode, and handler metadata consumed by Factbase schema and CLI. Its description is concise Agent-facing guidance: what problem the operation solves, when to choose it, and the important input/output contract; do not turn every description into a tutorial. Future extensions reuse these operation and transaction semantics.
- Keep retrieval separate from external processors. Exact/fuzzy `search`, `query`, navigation, relation traversal, and vector recall retrieve bounded candidates or projections. RDF/OWL export is an interoperability boundary; external engines may derive results, which never replace canonical Nodes or write facts implicitly. Full OWL-DL, enterprise data-platform concerns, SHACL, PROV runtime, SPARQL, federation, permissions, automatic unit conversion, and conflict arbitration remain outside the core.
- `search` retrieves entities through structured fields and graph-aware relations. `full_text_search` is the separate Markdown/PDF FTS operation. Vector recall participates only when both provider and index are available, returns `SearchHit` with `source_kind=semantic` and score metadata, and must never block ordinary search. Entity `scope` provides (`all`, `entity`, `python`, `semantic`) with stable `source_kind` values.

## Result and safety conventions

- Preserve progressive disclosure: discovery and summary results expose compact existing fields (`name`, `description`, `url`, declared `keywords` and `aliases`); deep fields, bodies, evidence, traces, and resources require explicit expansion/read operations, and discovery never executes a Python entity.
- Omit absent or empty optional fields instead of inventing placeholders. Preserve established defaults and make default behavior explicit at the operation boundary; do not change a default merely to simplify an adapter.
- Keep limits, depth, offsets, row/byte/time budgets, `truncated`, `next_offset`, `missing`, and `unindexed` diagnostics visible and bounded. Fail near the operation or adapter boundary that owns the invalid input, with stable actionable errors; do not add broad defensive layers that obscure the source.
- Preserve exact numeric semantics: use `Decimal` or decimal strings, never floats for business quantities. Keep content hashes separate from source-file byte hashes, and keep evidence/reference revisions pinned when the contract requires them.
- Treat `factbase://ID#REV` and resolved `ObjectRef` values as canonical identity. Aliases, paths, and metadata IDs are resolution inputs, not new identities; provider parameters are execution inputs and must not alter identity.
- Treat `as_of` and explicit revisions as fixed historical selectors. They must not refresh resources, reinterpret dynamic metadata, or resolve aliases/components beyond the selected boundary; persistence occurs through explicit writes.
- Treat registered Markdown and external files as representations whose bytes are hash-verified by the Store. Do not read around the Store, mutate source files outside its staging/atomic replacement path, or conflate a file representation with a second entity model.
- Treat extensions as trusted code under current permissions, not as a sandbox. Preserve review/fingerprint/trust behavior and the safe mode; do not imply that loading a provider proves external truth.

## Change discipline

- `docs/` 只存放用户手册、开发手册和使用案例。API 参考、CLI 指南、架构说明、长期有效的比较文章和案例研究属于这三类。
- 任务结果、临时评估、审计过程、worker 状态、验证流水和交付报告不得写入 `docs/`；删除或迁移后同步 README 索引与链接。
- 代码变更后检查受影响文档；需要同步就同步；确认无需同步再完成提交。

## Product positioning

Factbase is a local file-first knowledge modeling, indexing, and location layer. Nodes, relations, evidence references, type and property definitions, and observations belong in project files. SQLite is a rebuildable index and location layer. Factbase provides explicit manual file binding, structured retrieval, and location lookup. Agents read project files themselves and use Git directly for history.

Factbase does not manage Git history, remotes, branches, or commits. External content becomes knowledge only through explicit, source-backed writes.
