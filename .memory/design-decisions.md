# Design decisions and review guardrails

## Keep the semantic model small and explicit

- Do not present `components` as a user-facing, Node-native foundational field. Treat it as an implementation-level composition/projection mechanism unless the code and contract establish a different semantic role; documentation must explain that role before exposing the term.
- Express deletion directly with `status=deleted`. A `reason` is not deletion state. Change reasons belong to independent operation/audit history, and the database/Store must retain that history rather than moving it into an external workflow.
- Avoid unexplained “Revision envelope” terminology. Explain revisions in ordinary language as immutable historical records of a node. Authored graph edges represent current state.
- When reviewing future designs, reject abstraction that promotes implementation fields into core concepts, and reject designs that move persistence/history responsibilities outside the database/Store without an explicit reason.
- `confidence` is an optional, non-mandatory attribute attached to a node. Model a qualified relationship with a claim node. Keep it simple; do not replace it with a complex `epistemic_status`/`evidence_strength` system.

## Minimal module boundaries

- [Registration and writes](../AGENTS.md#operations-and-writes) cover file binding, type selection, planned writes and transaction ownership. [Discovery and extensions](../AGENTS.md#discovery-and-extensions) govern metadata and live Python execution.
- [Retrieval boundaries](../references/retrieval-projections.md) govern directory browsing, entity discovery, graph search and explicit provider reads.
- `ConnectorAdapter` remains the compatibility boundary; SQL text remains a SQLite-only capability.
- No `CurrentMaterialization` protocol was added: current materialization is a Store concern, with no separate live-cache contract.
- `PolicyHooks` has a real dispatch path; `ReviewRecord` has a real explicit `Factbase.review_record` path. Neither is removed.
- Lightweight ontology APIs use flat operations (`type-define/list/describe`, `property-define/list/describe`, `relation-define/list/describe`, `validate`) and ordinary Store Nodes. Definitions use explicit `kind` values, preserving inline content compatibility and avoiding a second schema or property store.
