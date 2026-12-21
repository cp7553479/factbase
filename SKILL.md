---
name: factbase
description: Use when reading or updating a Factbase project: entities, relations, Markdown, evidence, formulas, history, views, or bounded external data. Use the bundled CLI with Python 3.11+.
---

# Factbase agent workflow

[中文版本 / Chinese version](README_CN.md) · [semantic contract](docs/semantic-contract.md)

Factbase is a local, revisioned knowledge base. The CLI and SDK share one application service. Verify exact operations with `schema --json` and `--help`; do not invent commands or options.

## Start

```sh
FB=/path/to/factbase/bin/factbase
export PYTHON=/path/to/factbase/.venv/bin/python
$FB --project DIR --safe schema --json
$FB --project DIR init
```

Install once from the checkout: `python3.11 -m venv .venv && .venv/bin/python -m pip install './fb-cli'`. Omit `--project` to use the current directory.

## Build knowledge

1. Keep source files in a project directory (`notes/`, `sources/`, `scripts/`). Run `init`, then `sync --directory DIR` to register files. OKF scans `.md` and `.py`; Markdown needs YAML `type`; Python needs a literal `FACTBASE_ENTITY`/`ENTITY` declaration. Scanning never executes Python.
2. Use `put NAME TYPE JSON` for structured entities and `write ID --path PATH --body BODY` for Markdown. Use `update`/`edit` with the latest expected revision; read back the new revision.
3. Use `relate` for revision-aware relations or `link` for a simple directed edge. Use `cite` for a separate evidence record; internal quotes/offsets are checked, URLs are registered but not fetched.
4. Use inline `` `= expression` `` or a `fel` fence for FEL. `read`, `render`, and `eval` compute formulas without rewriting source. Keep raw observations distinct from derived values.
5. Use `history`, `diff`, `snapshot`, `revert`, `recover`, and `check` to inspect and validate revisions, references, formulas, and drift.

## Read progressively

Start with `search`, `discover`, or `view-query`; then `read` the selected object and use `--field`, pagination, or `fetch` only as needed. Results are bounded summaries (`name`, optional `summary`, `id`, `type`, `ref`) and omit missing fields. Always inspect `total`, `truncated`, `next_offset`, `missing`, and `unindexed` before claiming completeness. `trace` exposes formula/source/revision dependencies; `path` and `infer` are budgeted graph operations.

## Optional boundaries

`semantic-search` is budgeted vector candidate recall and requires an embedding provider; it does not write facts or replace exact search. `reason --json` exposes bounded RDFLib/OWL-RL logical entailment with `budget`, `depth`, and optional `explain`; its compact result uses `source: logical_entailment` and omits explanations unless requested. It accepts structured graph relations only, not natural-language queries. `rdf-export --json` produces bounded Turtle with namespace, revision, and `losses`; use dedicated RDF/OWL/SHACL/SPARQL tools for full processing. `connector-describe` and `connector-query` are read-only, budgeted projections and never persist results. Keep external data in place.

## Formula limits

FEL supports decimal literals, references such as `@OBJECT.FIELD` and `@OBJECT#REV.FIELD`, arithmetic, and `sum`, `min`, `max`, `abs`, `round`, and `format`. It is not a general programming language: no strings, objects, comparisons, conditionals, exponentiation, modulo, implicit unit conversion, or host-language execution. Incompatible units, periods, or dimensions fail explicitly.

## Safety and compact output

Extensions in `.factbase/app.py` run with current permissions. Review them, run `fingerprint`, then `trust DIGEST`; use global `--safe` to skip extensions. Templates are data, not instructions. Keep agent responses compact: report the selected IDs/revisions, bounded diagnostics, and the next explicit deep-read or write action. Never present vector hits, connector rows, or formula results as original facts without their status.

Registered operations include `apply`, `capture`, `check`, `cite`, `connector-describe`, `connector-query`, `delete`, `derive-observation`, `describe`, `diff`, `discover`, `draft`, `edit`, `eval`, `fetch`, `find`, `glob`, `grep`, `history`, `import-text`, `infer`, `init`, `link`, `ls`, `okf-catalog`, `okf-export`, `okf-import`, `path`, `pdf`, `present`, `put`, `query`, `rdf-export`, `read`, `reason`, `recover`, `relate`, `render`, `reindex`, `resolve`, `resource`, `revert`, `schema`, `search`, `semantic-search`, `snapshot`, `sync`, `trace`, `tree`, `unlink`, `update`, `view-query`, `view-schema`, `vocabulary`, `write`, `observe`, `plugin-list`, `plugin-register`, and `plugin-remove`. Confirm the installed inventory with `$FB schema --json`.

For generated signatures use `$FB <command> --help` and `$FB schema --json`.