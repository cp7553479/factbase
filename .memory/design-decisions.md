# Design decisions and review guardrails

## 2026-12-22 — Keep the semantic model small and explicit

- Do not present `components` as a user-facing, Node-native foundational field. Treat it as an implementation-level composition/projection mechanism unless the code and contract establish a different semantic role; documentation must explain that role before exposing the term.
- Express deletion directly with `status=deleted`. A `reason` is not deletion state. Change reasons belong to independent operation/audit history, and the database/Store must retain that history rather than moving it into an external workflow.
- Avoid unexplained “Revision envelope” terminology. Explain revisions in ordinary language as immutable historical records of a Node or Relation, then introduce implementation names only where useful.
- When reviewing future designs, reject abstraction that promotes implementation fields into core concepts, and reject designs that move persistence/history responsibilities outside the database/Store without an explicit reason.
- `confidence` is an optional, non-mandatory attribute that may be attached to either a Node or a Relation. Keep it simple; do not replace it with a complex `epistemic_status`/`evidence_strength` system.

These are documentation and design guardrails, not a request for broad refactoring. Preserve existing APIs unless a separate contract requires a change.
