# Factbase product overview

Factbase is a local-first knowledge base for research and project work. It keeps human-readable Markdown, structured entities, registered files, relations, evidence, formulas, and revision history in one project-local fact layer.

It is useful when a project needs to move from a folder of source material to a set of inspectable claims: each claim has an identity, a revision or time context, and a trace to the source representation or evidence that supports it.

## Where it fits

Factbase fits work such as:

- research that combines notes, source files, observations, and structured records;
- project knowledge that must remain readable in Markdown while also being searchable and addressable as entities;
- financial or operational records where values need explicit units, periods, quality status, and provenance;
- evidence review where a claim needs a pinned source or locator;
- reports and derived values that must be recalculated from recorded inputs;
- local projects that need bounded graph traversal, reasoning, or RDF export without introducing a second fact store.

It runs against a selected project directory. The current store is SQLite under `.factbase/facts.sqlite`, alongside project files. Git can be used for collaboration, but it is not Factbase’s storage or revision mechanism.

## The core model

A **Node** is a persisted knowledge unit. It can represent a structured entity, an observation, a source, evidence, or a Markdown representation. A **Relation** is a typed directed edge between nodes. An **ObjectRef** identifies a node and, where needed, a specific revision using the form `factbase://ID#REV`.

The Store owns persistence and immutable, append-only revisions. Updates create new revisions; history, diffs, snapshots, tombstones, recovery, and read-back checks operate on that same store. Registered files are represented with verified byte hashes. Entity content hashes and file-byte `sha256` hashes remain separate.

The CLI and SDK use the same `Factbase` application service. Adapters translate input and output; they do not define a second domain model or transaction system.

## From material to traceable knowledge

The path is explicit and reviewable:

1. **Set a bounded question.** Define the subject, time range, and type of answer the project needs. Scope belongs to the research or project workflow, not to the Factbase store.
2. **Register source material.** Keep source files in the project and register them with `resource`, `sync`, or `import-text`. Markdown and supported metadata can be scanned; Python metadata is read as a literal declaration and is not executed. Registering a source does not verify its claims, and `cite` registers URLs without fetching them.
3. **Choose a small model.** Create only the entities, relation types, attributes, and evidence records needed for the question. Stable IDs distinguish identities from aliases and names.
4. **Atomize supported claims.** Store independently supportable facts as nodes or observations. Keep measurements, definitions, events, relationships, and derived values distinct. For observations, record applicable time, unit, currency where relevant, and quality status; Factbase does not perform automatic unit or currency conversion.
5. **Attach evidence.** Use `cite` for a URL or a pinned Factbase object. Internal citations can include a quote, line, or offset. Relations and conclusions can point to evidence and to the revisions they rely on.
6. **Add relations and formulas.** `relate` and `link` create edges. FEL formulas reference recorded fields and use decimal arithmetic. Formulas are evaluated on read and can be inspected with their dependencies; they do not rewrite the source record.
7. **Read back and validate.** Search or discover candidates first, then use `read`, `fetch`, `trace`, or a bounded graph operation for detail. Writes use revision checks, commit through the Store, and are read back before a result is returned. `check` validates the project’s references, formulas, and related consistency rules.
8. **Preserve change over time.** Use `history`, `diff`, snapshots, `revert`, and `recover` to inspect or repair revisions. A correction remains part of the history rather than silently replacing it.

This path keeps acquisition, source judgment, authored facts, evidence, and derived conclusions distinguishable. A search hit, connector row, vector candidate, or logical entailment is returned with its status; it is not silently written as an authored fact.

## Retrieval and presentation

Factbase uses progressive disclosure. `search`, `discover`, and views return compact existing fields and bounded diagnostics. `read` and `fetch` are explicit deep reads for bodies, fields, evidence, or registered file bytes. Exact search is the default; fuzzy search is opt-in. Semantic search is optional, budgeted vector candidate recall and requires an embedding provider.

Graph traversal and reasoning are bounded by depth or budget. RDF export produces bounded Turtle and reports losses where the representation is incomplete. Connectors expose read-only, budgeted projections; their rows are not persisted automatically. These features help inspect and navigate the fact layer without creating a competing source of truth.

## Core boundaries

Factbase is the knowledge layer and its local application protocol. It does not decide a project’s research question, judge whether an external source is authoritative, write a report, or orchestrate a full research workflow.

The current repository does not provide a hosted HTTP or MCP service, Postgres storage, federation, permissions, automatic conflict arbitration, automatic unit conversion, SPARQL execution, full OWL-DL, or full SHACL validation. Extensions declared in `.factbase/plugins.json` are validated declarations; registration does not install, authenticate, launch, or health-check a service. Extensions run with the current process permissions, and `--safe` skips them.

For the current operation surface, use `factbase schema --json` and the relevant command’s `--help`. See the [architecture map](architecture.md), [semantic contract](semantic-contract.md), and [financial research case study](financial-research-case-study.md) for the implementation model and a worked path.
