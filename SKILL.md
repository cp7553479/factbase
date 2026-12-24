---
name: factbase
description: "Use when reading or updating a Factbase project: entities, relations, Markdown, Python knowledge entities, evidence, formulas, history, views, or bounded external data. Use the bundled CLI with Python 3.11+."
---

# Factbase agent workflow

[中文版本 / Chinese version](README_CN.md) · [semantic contract](docs/semantic-contract.md) · [SDK, application service, and HTTP/MCP boundaries](references/sdk.md)

Factbase is a local, revisioned knowledge base. The CLI and SDK share one application service. Verify exact operations with `schema --json` and `--help`; do not invent commands or options.

## Mental model

One knowledge layer, three actions: **write knowledge → read knowledge → search knowledge**.

- A knowledge entity is a revisioned `Node`. Each one is returned with its `name` and, when it has one, its `description`; an entity stored in a file also carries `url`, the project-relative path of that file. Add `description`, `keywords`, and `aliases` for discovery; any other field is allowed. No metadata field, semantic `type` included, is mandatory.
- An entity is authored Markdown, a Python file whose `get(context, params)` returns live data, or a record without a file.
- Relations connect entities and evidence supports them. Every change is a new revision, and `factbase://ID#REV` is the stable reference.
- Project files hold the knowledge, `.factbase/` is a rebuildable index, and history belongs to Git.

## Start

```sh
FB=/path/to/factbase/bin/factbase
$FB --project DIR --safe schema --json
$FB --project DIR init
```

Install once from the checkout: `python3.11 -m venv .venv && .venv/bin/python -m pip install './fb-cli'`. Omit `--project` to use the current directory.

## Write knowledge

1. `put` a typed value, `write` a record or a Markdown file, or `register` a Python entity file. Markdown carries its metadata in a YAML header and a Python entity in its `FACTBASE_ENTITY` declaration; its declared `name` and metadata come from the file.
2. `relate` a revision-aware relation or `link` a simple edge. `cite` records evidence with a locator; internal quotes and offsets are checked, URLs are registered but not fetched.
3. `observe` an exact decimal observation, or compute with inline `` `= expression` `` or a `fel` fence. `read`, `render`, and `eval` evaluate formulas without rewriting the source. Keep raw observations distinct from derived values.

Revise with `update` or `edit` and the latest expected revision, then read the new revision back. After writing, run `check`.

## Discover and read

- `search` matches names, descriptions, keywords, aliases, and relations. `--scope python` keeps Python entities, `--scope entity` excludes them, and neither executes code. `full-text-search` covers registered Markdown and PDF bodies.
- `list` shows one directory level of registered knowledge. `/files` follows the project directories; `/entities`, `/relations`, `/types`, `/topics`, and `/views` group the same nodes another way. Each child reports `name`, `url`, `description` when it has one, and whether it is a directory.
- `read` returns what a candidate holds. A live `read` of a Python entity runs `get(context, params)` with `--params` as a JSON object; `--raw` returns the stored registration, and `--rev` or `--as-of` never executes.

Candidates are not facts. Read before relying on a hit or writing from it, and check `truncated`, `next_offset`, `missing`, and `unindexed` before claiming completeness.

## Operating boundaries

- The human or consuming project sets the research goal, scope, source trust, and report audience. Write only source-backed knowledge; gaps, placeholders, audit results, and open questions stay outside Factbase.
- A Python entity is project code and runs with your permissions. It runs only when a registered entity is read live, and `--safe` refuses to execute it.
- Python entities take credentials from environment variables or a Git-ignored `.env`. Factbase stores no credentials and keeps no connector registry.

## Scenario references

Read the reference that matches the task:

- Research goal or material in hand, knowledge base out: [research-workflow](references/research-workflow.md).
- Markdown files and structured records: [markdown-entities](references/markdown-entities.md).
- Python entities that return live data: [python-entities](references/python-entities.md).
- Shared database helper with PostgreSQL, MySQL, and SQLite examples: [database-examples](references/database-examples.md).
- Turning a finished project into a reusable template: [template-export](references/template-export.md).
- Browsing knowledge directory by directory: [directory-browsing](references/directory-browsing.md).
- Choosing between `search`, `list`, `query`, and `read`: [retrieval](references/retrieval.md).
- Judging what is worth writing: [knowledge-methodology](references/knowledge-methodology.md).

Contracts for changing Factbase itself: [knowledge-modeling](references/knowledge-modeling.md), [retrieval-projections](references/retrieval-projections.md), [extensions-and-adapters](references/extensions-and-adapters.md).

## Formula limits

FEL supports decimal literals, references such as `@OBJECT.FIELD` and `@OBJECT#REV.FIELD`, arithmetic, and `sum`, `min`, `max`, `abs`, `round`, and `format`. It is not a general programming language: no strings, objects, comparisons, conditionals, exponentiation, modulo, implicit unit conversion, or host-language execution. Incompatible units, periods, or dimensions fail explicitly.

## Choose an operation by responsibility

Use `<operation> --help` as the authority for inputs, outputs and error behavior. The public schema is the supported CLI contract. Historical revision helpers remain available to the Python implementation for consistency, but they are not public CLI operations.

### Project and contract

- `init` initializes `.factbase` storage. `init --git` may attempt `git init` in the project and records the result in `.factbase/activity.jsonl`. It never stages, commits, pushes, or manages branches or remotes.
- `schema` reports the public operation contract.

### Authoring and revision reads

- `put` writes a structured node.
- `write` creates or replaces structured fields or a Markdown file.
- `register` registers a declared Python entity file; its declared name and metadata come from the file.
- `update` revises selected fields against an expected revision.
- `edit` replaces one unique literal in text or Markdown.
- `delete` appends a tombstone and removes a managed Markdown file.
- `apply` executes one completed `put` or `relate` write atomically.
- `read` reads a node, relation, file excerpt, or fixed revision. A live read of a Python entity executes it and passes `--params`.
- `log` lists the immutable change history for one object.
- `check` audits references, evidence, formulas, and file drift.

### Search and relations

- `search` retrieves structured entity candidates and optional semantic candidates. It does not search document bodies or execute Python entities.
- `full-text-search` searches registered Markdown and PDF bodies.
- `list` lists one directory level of registered knowledge without loading entity data.
- `query` filters live nodes by exact fields.
- `discover`, `view-schema`, and `view-query` expose bounded read-only projections.
- `resolve` finds exact names and aliases. `describe` reads definitions bound to a revision. `validate` checks object kind.
- `relate` writes a subject-predicate-object relation with live or pinned endpoints.
- `link` and `unlink` manage simple directed edges. `cite` writes evidence with a URL or file/object locator.
- `path` and `trace` traverse bounded relation paths.

### Vocabulary and formulas

- `type-define`, `type-list`, and `type-describe` manage lightweight type definitions.
- `property-define`, `property-list`, and `property-describe` manage property definitions.
- `relation-define`, `relation-list`, and `relation-describe` manage relation definitions.
- `vocabulary` inspects active predicate and codec policies.
- `observe` writes exact decimal observations. `derive-observation` writes an expression-backed observation.
- `eval` evaluates FEL without writing. `render` computes Markdown formulas without changing the source.

### SQLite connector

- `connector-describe` exposes the built-in SQLite projection schema.
- `connector-query` runs a bounded read-only `SELECT`. Connector output is a projection and never a second fact store.

### Complete public operation inventory

The current public registry contains `apply`, `check`, `cite`, `connector-describe`, `connector-query`, `delete`, `derive-observation`, `describe`, `discover`, `edit`, `eval`, `full-text-search`, `init`, `link`, `list`, `log`, `observe`, `path`, `property-define`, `property-describe`, `property-list`, `put`, `query`, `read`, `register`, `relate`, `relation-define`, `relation-describe`, `relation-list`, `render`, `resolve`, `schema`, `search`, `trace`, `type-define`, `type-describe`, `type-list`, `unlink`, `update`, `validate`, `view-query`, `view-schema`, `vocabulary`, `write`. Verify the exact parameters with `schema --json` and each operation's `--help`.
