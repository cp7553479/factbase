---
name: docs-writer
description: Use when creating or updating Factbase documentation. Keep docs focused, accurate, and usable.
---

# Factbase documentation writing

## Boundary

- `docs/` stores only user manuals, developer manuals, and usage cases. API references, CLI guides, architecture explanations, durable comparisons, and case studies must fit one of those categories.
- Put task results, temporary evaluations, audit procedures, worker status, verification logs, and delivery reports somewhere appropriate other than `docs/`.
- Do not turn research workflow state, placeholders, gap lists, or unverified conclusions into product documentation.

## Writing standards

- Write for a named audience and a concrete task; state prerequisites and expected outcome.
- Preserve the project’s canonical concepts and existing terminology. Verify commands, options, paths, and behavior from the implementation or authoritative help; never invent an interface.
- Prefer progressive disclosure: concise overview first, then prerequisites, steps, examples, caveats, and troubleshooting where useful.
- Keep examples minimal, runnable, and consistent with current behavior. Distinguish source-backed facts, derived results, and illustrative text.
- Link to the canonical document instead of duplicating guidance. When moving or renaming documentation, update README indexes and links.
- Review affected documentation after code changes and keep this skill concise; extend an existing rule rather than repeating it.
