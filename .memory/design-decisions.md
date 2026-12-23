# Design decisions and review guardrails

## 2026-12-22 — Keep the semantic model small and explicit

- Do not present `components` as a user-facing, Node-native foundational field. Treat it as an implementation-level composition/projection mechanism unless the code and contract establish a different semantic role; documentation must explain that role before exposing the term.
- Express deletion directly with `status=deleted`. A `reason` is not deletion state. Change reasons belong to independent operation/audit history, and the database/Store must retain that history rather than moving it into an external workflow.
- Avoid unexplained “Revision envelope” terminology. Explain revisions in ordinary language as immutable historical records of a Node or Relation, then introduce implementation names only where useful.
- When reviewing future designs, reject abstraction that promotes implementation fields into core concepts, and reject designs that move persistence/history responsibilities outside the database/Store without an explicit reason.
- `confidence` is an optional, non-mandatory attribute that may be attached to either a Node or a Relation. Keep it simple; do not replace it with a complex `epistemic_status`/`evidence_strength` system.

These are documentation and design guardrails, not a request for broad refactoring. Preserve existing APIs unless a separate contract requires a change.

## 2026-12-22 — Minimal module boundaries

- `SearchHit` is a flat JSON-ready result envelope; search keeps existing matching, ranking, pagination, and optional fields.
- `DocumentSearch` names the Markdown/local-file search boundary without moving grep semantics. `ProviderExecutor` names the explicit Python provider read boundary and preserves current limits and errors.
- Search dispatch is intentionally split into `DatabaseSearch`, `DocumentSearch`, and `PythonCacheSearch`: dynamic candidates are re-executed before returning and the single current value is replaced, with no TTL or history.
- `ConnectorAdapter` remains the compatibility boundary; SQL text remains a SQLite-only capability.
- No `CurrentMaterialization` protocol was added: current materialization is a Store concern, with no separate live-cache contract.
- `PolicyHooks` has a real dispatch path; `ReviewRecord` has a real explicit `Factbase.review_record` path. Neither is removed.
- Unified `search` keeps all sources enabled by default; optional `type`, `source_kind`, `path`, `sort`, `offset`, `limit`, and `page_size` refine one stable result set. Dynamic Python providers execute afresh on every search before filtering and pagination.
- Unified `search` optionally merges vector candidates as `SearchHit` records (`source_kind=semantic`) only when provider and index are configured; provider absence or transient retrieval failure leaves ordinary search intact. `scope` is the minimal source-selection convenience and remains compatible with `source_kind`.
- Lightweight ontology APIs use flat operations (`type-define/list/describe`, `property-define/list/describe`, `relation-define/list/describe`, `validate`) and ordinary Store Nodes. Definitions use explicit `kind` values, preserving inline content compatibility and avoiding a second schema or property store.

## 2026-12-23 — A Python knowledge entity runs only when it is read live

- This supersedes the 2026-12-22 rules that re-executed dynamic Python providers during `search`. `search` and `list` return declared metadata only; a Python entity is executed by `get(context, params)` in a live `read` alone, and `raw`, a fixed revision, `as_of`, and safe mode never execute it and reject `params`.
- The declaration is a dict literal `FACTBASE_ENTITY`. It is read with `ast.literal_eval`, stored as revision metadata, and marked by `provider=python`, which is runtime data on a registered file resource and never the semantic `type`.
- Entity metadata stays generic: `name`, `description`, and the file `url` are the public discovery fields and none is required. Whitespace around them is trimmed and a blank or non-string value counts as absent. A declared `name` names the entity and otherwise the ID does; `url` is the registered path, which a declared `url` must equal; `keywords` and `aliases` are recommended; `author` is optional attribution and no semantic `type` is required. A declared semantic `type` is used unless `register --type` overrides it, and a declared `kind` is rejected because the Store reads `kind` as the type. Database and network access belongs to ordinary project-local helper modules, not to a connector registry, credential store, or plugin loader.
