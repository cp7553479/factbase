---
name: factbase
description: Use when reading or updating a Factbase project: entities, relations, Markdown, evidence, formulas, history, views, or bounded external data. Use the bundled CLI with Python 3.11+.
---

# Factbase agent workflow

[中文版本 / Chinese version](README_CN.md) · [semantic contract](docs/semantic-contract.md) · [SDK, application service, and HTTP/MCP boundaries](references/sdk.md)

Factbase is a local, revisioned knowledge base. The CLI and SDK share one application service. Verify exact operations with `schema --json` and `--help`; do not invent commands or options.

## Start

```sh
FB=/path/to/factbase/bin/factbase
$FB --project DIR --safe schema --json
$FB --project DIR init
```

Install once from the checkout: `python3.11 -m venv .venv && .venv/bin/python -m pip install './fb-cli'`. Omit `--project` to use the current directory.

## Build knowledge

2. Use `put` for structured entities and `write` for Markdown. Use `update`/`edit` with the latest expected revision; read back the new revision.
3. Use `relate` for revision-aware relations or `link` for a simple directed edge. Use `cite` for a separate evidence record; internal quotes/offsets are checked, URLs are registered but not fetched.
4. Use inline `` `= expression` `` or a `fel` fence for FEL. `read`, `render`, and `eval` compute formulas without rewriting source. Keep raw observations distinct from derived values.

### Knowledge methodology and storage boundary



1. **Set the knowledge goal first.** Define the bounded question, subject area, temporal scope, and acceptance criteria before collecting material.
3. **Layer sources.** Record source type, authority, publication/version date, access date, and applicability. Prefer primary or directly accountable sources for claims; use secondary sources for discovery or context and label their role. A source being registered is not proof that its claims are true.
4. **Atomize facts.** Split compound prose into the smallest independently supportable assertions. Separate observation, measurement, definition, event, relationship, and derived value. Give each fact its own evidence locator and provenance rather than one citation covering an unbounded paragraph.
5. **Resolve entity identity.** Reuse stable canonical IDs; distinguish aliases from identities, and do not merge entities on name similarity alone. Do not write an entity or relation until its identity is supported.
7. **Separate assertion levels.** Store direct facts/relations as authored assertions. External derived results remain outside the core fact layer. `confidence` is a simple optional attribute available on both Nodes and Relations; do not introduce an `epistemic_status`/`evidence_strength` taxonomy unless a later contract explicitly requires it. Do not store candidates, retrieval hits, tentative leads, or unverified hypotheses.
8. **Keep conflicts visible.** Preserve materially conflicting source-backed assertions with their provenance, scope, and dates. Do not silently choose a winner or encode an arbitration as fact; a reconciliation is a separate conclusion only when its premises and rule are explicit.
9. **Expand incrementally.** Add only the next ontology term, source, relation, or fact needed by the goal. After each batch, read back revisions, evidence links, identities, and diagnostics; never bulk-import unreviewed prose into the core.
10. **Enforce a quality gate.** Before writing, reject any record that lacks a supported claim, clear subject/object identity, applicable time/version, or per-fact provenance. Reject placeholders, empty-value markers, unsupported absence claims, and conclusions without inspectable premises. After writing, run `check` and read back the exact revision and evidence chain.

The methodology draws on external ideas, not additional Factbase semantics: NeOn's iterative ontology engineering motivates incremental expansion; Nonaka's SECI model informs the conversion from source material to explicit models; FAIR motivates findable, accessible, interoperable, reusable records; W3C PROV informs provenance links; and Sohail Inayatullah's Causal Layered Analysis is a useful frame for checking research depth across surface data, systems, worldviews, and narratives. These are methodological references only. Do not hard-code investment judgments, preferred valuation conclusions, or any other domain-specific decision into the Factbase core.

**Never write these to Factbase:** `unavailable`, `not_applicable`, missing-field markers, gap lists, coverage or audit results, open questions, source plans, placeholders, tentative leads, or “not found” declarations. A source-backed statement that an entity explicitly lacks or does not provide something may be stored only as that bounded source claim, with exact wording, scope, date/version, and provenance; it is not a general absence claim. If a claim is not supported, do not write it.

## Agent use by responsibility

1. A human gives the Agent a research goal, project directory, source material or source locations, and the desired fact, relation, or conclusion to inspect or record. The human or consuming project decides research scope, source trust, and report audience.

## Read progressively

Start with candidate discovery, then inspect selected revisions and source evidence. Check pagination, truncation, missing files and indexing gaps before claiming completeness. Semantic recall requires an embedding provider. Use external tools for RDF/OWL processing.

## Implementation references

Read only the reference that matches the implementation task; these are infrastructure contracts, not domain research workflows:

- Modeling Nodes, Relations, ObjectRefs, Properties, Types, Revisions, or `confidence`: [knowledge-modeling](references/knowledge-modeling.md).
- Search, query, `SearchHit`, catalog/index projections, semantic/vector recall, or dynamic Provider refresh: [retrieval-projections](references/retrieval-projections.md).
- Provider, Connector, OKF, RDF, safe mode, trust, or adapter boundaries: [extensions-and-adapters](references/extensions-and-adapters.md).

Keep the workflow above as the task procedure; do not paste these references into task reports or duplicate their full text in `SKILL.md`.

## Formula limits

FEL supports decimal literals, references such as `@OBJECT.FIELD` and `@OBJECT#REV.FIELD`, arithmetic, and `sum`, `min`, `max`, `abs`, `round`, and `format`. It is not a general programming language: no strings, objects, comparisons, conditionals, exponentiation, modulo, implicit unit conversion, or host-language execution. Incompatible units, periods, or dimensions fail explicitly.

## Safety and compact output


## Choose an operation by responsibility

Use `<operation> --help` as the authority for inputs, outputs and error behavior. The public schema is the supported CLI contract. Historical revision helpers remain available to the Python implementation for consistency, but they are not public CLI operations.

### Project and contract

- `init` initializes `.factbase` storage. `init --git` may attempt `git init` in the project and records the result in `.factbase/activity.jsonl`. It never stages, commits, pushes, or manages branches or remotes.
- `schema` reports the public operation contract.

### Authoring and revision reads

- `put` writes a structured node.
- `write` creates or replaces structured fields or a Markdown file.
- `update` revises selected fields against an expected revision.
- `edit` replaces one unique literal in text or Markdown.
- `delete` appends a tombstone and removes a managed Markdown file.
- `apply` executes one completed `put` or `relate` write atomically.
- `read` reads a node, relation, file excerpt, or fixed revision.
- `log` lists the immutable change history for one object.
- `check` audits references, evidence, formulas, and file drift.

### Search and relations

- `search` retrieves structured entity candidates and optional semantic candidates. It does not search document bodies.
- `full-text-search` searches registered Markdown, PDF, and code bodies.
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

The current public registry contains `apply`, `check`, `cite`, `connector-describe`, `connector-query`, `delete`, `derive-observation`, `describe`, `discover`, `edit`, `eval`, `full-text-search`, `init`, `link`, `log`, `observe`, `path`, `property-define`, `property-describe`, `property-list`, `put`, `query`, `read`, `relate`, `relation-define`, `relation-describe`, `relation-list`, `render`, `resolve`, `schema`, `search`, `trace`, `type-define`, `type-describe`, `type-list`, `unlink`, `update`, `validate`, `view-query`, `view-schema`, `vocabulary`, `write`. Verify the exact parameters with `schema --json` and each operation's `--help`.
