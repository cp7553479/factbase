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
export PYTHON=/path/to/factbase/.venv/bin/python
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

Use `<operation> --help` as the authority for inputs, outputs and error behavior. Describe only what is documented; omit empty parameter, return and error sections. See the [API reference](references/api-reference.md) for context.

### Project extensions

- `init` — Initialize local project storage.
- `schema` — Inspect the installed operation contract.

### Sources and files

- `pdf` — Inspect PDF pages and review mapped claims before approval.
- `ls` — Browse a virtual directory.
- `tree` — Explore the virtual directory hierarchy.
- `glob` — Match registered paths by pattern.
- `fetch` — Retrieve hash-verified resource bytes.

### Discovery and inspection

- `search` — Locate candidates across stored records, documents, Python providers and available semantic indexes.
- `query` — Filter live nodes by exact field matches.
- `discover` — Explore candidates through an approved read-only view.
- `view-schema` — Inspect a view before querying it.
- `view-query` — Filter an approved projection without loading document bodies.
- `resolve` — Disambiguate exact names and aliases.
- `read` — Inspect an object, document excerpt or historical revision.
- `describe` — Inspect the type and inherited definitions bound to a revision.
- `validate` — Check that an object is active and matches the intended kind.

### Authoring and evidence

- `put` — Save typed structured content as a value or expression.
- `write` — Create or replace structured fields or Markdown content.
- `update` — Revise selected fields against a known revision.
- `edit` — Replace a unique literal in text or Markdown.
- `relate` — Maintain an independently versioned relation with live or pinned endpoints.
- `link` — Add a simple typed directed edge.
- `unlink` — Retire a manual edge while preserving its history.
- `cite` — Record independent evidence from a URL or pinned object.

### Vocabulary and constraints

- `vocabulary` — Inspect active predicate policies and content codecs.
- `type-list` — Check existing entity types before adding one.
- `type-describe` — Inspect a specific entity type definition.
- `type-define` — Define an entity type and its properties.
- `property-list` — Review available property definitions.
- `property-describe` — Inspect one property's constraints.
- `property-define` — Define a property's domain, value type and cardinality.
- `relation-list` — Review available relation types.
- `relation-describe` — Inspect a relation type's endpoint constraints.
- `relation-define` — Define a relation type and its domain and range.

### Computation and reasoning

- `observe` — Record an exact decimal financial observation in its original units.
- `derive-observation` — Persist a traceable observation derived with FEL.
- `eval` — Evaluate one FEL expression without recording a new observation.
- `render` — Compute formulas in Markdown without changing the source.
- `path` — Locate a shortest connection within traversal bounds.
- `trace` — Follow dependencies or downstream consumers.

### Revision control and integrity

- `diff` — Compare content and metadata across revisions.
- `check` — Audit project integrity, references, citations, formulas and document drift.

### Exchange and external data

- `connector-describe` — Inspect the built-in SQLite source schema.
- `connector-query` — Run a bounded read-only SQLite query without importing rows.
- `okf-catalog` — Review OKF metadata, links, trust and freshness.
- `okf-import` — Register OKF bundle contents as versioned source nodes.
- `okf-export` — Reproduce an imported bundle or publish current nodes as OKF.

### Complete operation inventory

The installed registry includes `full-text-search`, `put`, `observe`, `derive-observation`, `describe`, `vocabulary`, `init`, `schema`, `write`, `read`, `resolve`, `update`, `delete`, `restore`, `log`, `diff`, `snapshot`, `relate`, `link`, `unlink`, `path`, `trace`, `query`, `connector-describe`, `connector-query`, `discover`, `view-schema`, `view-query`, `apply`, `present`, `cite`, `search`, `edit`, `eval`, `render`, `check`, `type-define`, `type-list`, `type-describe`, `property-define`, `property-list`, `property-describe`, `relation-define`, `relation-list`, `relation-describe`, and `validate`.
