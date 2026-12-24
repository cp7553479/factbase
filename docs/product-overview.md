# Factbase product overview

Factbase is a local-first knowledge base for research and project work. It keeps human-readable Markdown, structured entities, registered files, relations, evidence, formulas, and revision history in one project-local fact layer.


## Where it fits

Factbase fits work such as:

- research that combines notes, source files, observations, and structured records;
- project knowledge that must remain readable in Markdown while also being searchable and addressable as entities;
- financial or operational records where values need explicit units, periods, quality status, and provenance;
- evidence review where a claim needs a pinned source or locator;
- reports and derived values that must be recalculated from recorded inputs;
- local projects that need bounded graph traversal and reasoning without introducing a second fact store.

It runs against a selected project directory. The current store is SQLite under `.factbase/facts.sqlite`, alongside project files. Git can be used for collaboration, but it is not Factbase’s storage or revision mechanism.

## The core model

`register` binds existing Markdown and declared Python files to stable node IDs. The database holds node revisions and the current set of triples. Back up both the files and `.factbase/facts.sqlite`.

The CLI and SDK use the same `Factbase` application service. Adapters translate input and output; they do not define a second domain model or transaction system.

## From material to traceable knowledge

The path is explicit and reviewable:

1. **Set a bounded question.** Define the subject, time range, and type of answer the project needs. Scope belongs to the research or project workflow, not to the Factbase store.
2. **Register source files.** Bind each Markdown or Python entity with `register` and retain its ID.
3. **Choose a small model.** Create only the entities, relation types, attributes, and evidence records needed for the question. Stable IDs distinguish identities from aliases and names.
4. **Atomize supported claims.** Store independently supportable facts as nodes or observations. Keep measurements, definitions, events, relationships, and derived values distinct. For observations, record applicable time, unit, currency where relevant, and quality status; Factbase does not perform automatic unit or currency conversion.
5. **Attach evidence.** Use `cite` for a URL or a pinned Factbase object. Internal citations can include a quote, line, or offset. Record evidence on claim nodes and pin the source revision when needed.
6. **Add relations and formulas.** `add` connects two IDs. `triples` matches edges by subject, predicate or object. FEL formulas reference recorded fields and use decimal arithmetic. Formulas are evaluated on read and can be inspected with their dependencies; they do not rewrite the source record.
7. **Read back and validate.** Search or discover candidates first, then use `read`, `trace`, or a bounded graph operation for detail. Writes use revision checks, commit through the Store, and are read back before a result is returned. `check` validates the project’s references, formulas, and related consistency rules.

This path keeps acquisition, source judgment, authored facts, evidence, and derived conclusions distinguishable. A search hit, connector row, vector candidate, or logical entailment is returned with its status; it is not silently written as an authored fact.


Factbase uses progressive disclosure. `find` returns metadata, custom properties and paged direct edges. `discover` and views return selected short fields. `read` is the explicit deep read for bodies, fields, evidence, and file-backed content. Exact search is the default; fuzzy search is opt-in. Semantic search is optional, budgeted vector candidate recall and requires an embedding provider.


## Core boundaries

Factbase is the knowledge layer and its local application protocol. It does not decide a project’s research question, judge whether an external source is authoritative, write a report, or orchestrate a full research workflow.

The current repository does not provide a hosted HTTP or MCP service, Postgres storage, federation, permissions, automatic conflict arbitration, automatic unit conversion, SPARQL execution, full OWL-DL, or full SHACL validation. Trusted extensions in `.factbase/app.py` run with current process permissions, and `--safe` skips them.

For the current operation surface, use `factbase schema --json` and the relevant command’s `--help`. See the [architecture map](architecture.md), [semantic contract](semantic-contract.md), and [financial research case study](financial-research-case-study.md) for the implementation model and a worked path.
