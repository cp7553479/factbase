---
name: factbase
description: "Use for project knowledge in Factbase. Register Markdown or Python files, connect entities through SQLite triples, inspect evidence, work with formulas, retrieve local knowledge with the CLI or SDK, and serve a knowledge base's pages with factbase serve."
---

# Factbase agent workflow

Follow [Install](README.md#install) or [安装](README_CN.md#安装) to set `FB`, `FB_ROOT` and `PYTHON`. Run commands in the consuming project, or put `--project DIR` before the operation. Use `"$FB" --safe schema --json` to inspect the core operations without loading project extensions.

For a self-contained exercise, run the blocks below in order. They use an empty temporary directory and synthetic values.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
"$FB" --safe schema --json
```

`init` prepares local storage. `--git` optionally attempts local Git initialization, and `--template NAME` also copies the files of a Skill template that the project lacks. Use Git directly for history. Back up `.factbase/facts.sqlite` along with project files. SQLite holds the authored graph and node revisions, so re-registering files alone cannot restore a project. If the [database schema](docs/architecture.md#state-and-identity) is unsupported, preserve the original project and use a separate directory for a new one.

## Bind knowledge to files

Write one source-backed entity per Markdown file or declare `FACTBASE_ENTITY` as a top-level Python dict literal. Use `register` on an existing project-relative path. It keeps the file in place, including its original header, comments and line endings.

```sh
mkdir notes entities
printf '%s\n' '---' 'name: Sales report' '---' 'Quarterly sales summary.' > notes/report.md
printf '%s\n' 'FACTBASE_ENTITY = {"name": "Sales", "keywords": ["quarterly"]}' \
  'def get(context, params):' '    return {"period": params["period"], "amount": "12.50"}' > entities/sales.py
"$FB" register notes/report.md --id report
"$FB" register entities/sales.py --id sales
"$FB" register notes --recursive
```

- A declared `id` and `--id` must agree. Reuse the path's existing ID on subsequent registrations. A new file without an ID uses its stem. Supply an explicit ID when a stem is invalid or shared.
- Declare a type ID with `type` in Markdown front matter or `FACTBASE_ENTITY`. Both reject `kind`. Use `--type` for a one-time override. Only the default `entity` can fall back to `type:entity` when its ID is occupied. Passing back the resolved ID keeps the existing revision if the file and metadata are unchanged.
- No name or description is required. The display name falls back to the ID. The file path supplies `url`. Add `description`, `keywords` and `aliases` for discovery.
- After an external edit, register the same path again. Pass `--expected REV` to require a particular revision or `--expected 0` for creation only. Recursive registration skips ordinary Python helpers, symlinks and runtime directories. A broken declaration on an already registered Python entity aborts the whole batch.
- Only a live `read` runs a registered Python entity. Review the code first. Pass a JSON object for `--params` and a nonnegative `--max-rows`. A field excerpt, `--raw`, `--rev` or `--as-of` keeps the entity inactive. `--safe` skips extensions and refuses live execution. Keep credentials in the environment or an ignored project-local file.

## Connect entities

Use `add` on live IDs. Predicate domain and range constraints match type IDs along the pinned inheritance chain. The same triple can be added repeatedly without duplication. Use `triples` for matching rows and `subjects`, `predicates` or `objects` for distinct IDs. Every omitted filter is a wildcard. Page with `--offset` and `--limit` until `truncated` is false.

```sh
"$FB" add report cites sales
"$FB" triples --subject report --json
"$FB" subjects --predicate cites --object sales
"$FB" predicates --subject report --object sales
"$FB" objects --subject report --predicate cites
```

Expect one triple, `report → cites → sales`. Edges live only in the current SQLite graph. Keep evidence, qualifications, dates and confidence on the claim node. Re-registering a file preserves its edges. Before deleting a node, remove its incoming and outgoing triples.

## Discover, read and revise

Browse first, then read the selected entity. Here the raw read returns the stored declaration. The live read returns `data.amount` as `"12.50"`. The final `remove` targets one triple. **With no filters it clears every triple.**

```sh
"$FB" ls /files/notes --json
"$FB" find quarterly --source-kind python --json
"$FB" --safe read sales --raw --json
"$FB" read sales --params '{"period":"Q1"}' --json
"$FB" remove --subject report --predicate cites --object sales
"$FB" check --json
```

- Browse registered directories with `ls`. Use `find` for nodes and `full-text-search` for document snippets. `find --type company` selects an effective type ID. `find --source-kind python` inspects declarations without running them. Use `query` for exact record values and `discover`, `view-schema` or `view-query` for allowlisted projections.
- Inspect each hit's metadata and custom `properties`. `triples` returns matches in `items` and endpoints in `nodes`. A node's `edges` lists its direct incoming and outgoing triples. To continue that page, pass `edges.next_offset` as `--edge-offset` with the same `--edge-limit`. See [retrieval](references/retrieval.md) for independent paging and live read limits.
- `resolve` finds names and aliases. `describe` reads pinned definitions. `validate` checks kind. `path` and `trace` follow bounded connections. Inspect source files, evidence and locator positions before relying on a candidate. Check `truncated`, `next_offset`, `missing` and `unindexed`.
- `put` stores a typed value or creates managed Markdown. `apply` accepts one completed creation payload for `put`. `update` replaces named fields and `edit` replaces a unique literal. Use the revision you read. `delete` tombstones a node and can remove its Markdown file. `log` lists node revisions. Run `check` to diagnose broken references, file drift, constraints and formulas.
- `cite` records a URL or a pinned object with a locator. It never fetches the URL. `observe` stores exact decimals and `derive-observation` stores an expression. `eval` computes FEL and `render` evaluates Markdown without changing its source.
- `type-define`, `type-list`, `type-describe`, `property-define`, `property-list`, `property-describe`, `relation-define`, `relation-list` and `relation-describe` manage lightweight definitions. `vocabulary` describes predicate and codec policies. `connector-describe` and `connector-query` expose a bounded read-only SQLite projection.
- Use `schema` with `--json` and an operation's `--help` for parameters and defaults. Research gaps, placeholders, source assessment and report preparation belong to the consuming workflow.

## Serve pages

- [Initialize a knowledge base and its pages together](references/web-server.md#templates) with `"$FB" --project DIR init --template research-project`.
- [Register one or more knowledge bases](references/web-server.md#register) by editing `$FB_ROOT/repositories.json`. Keep existing entries. Each name becomes a URL prefix on the same port.
- [Start the server](references/web-server.md#start) with `"$FB_ROOT/bin/factbase" serve`. Review the registered applications first. They run with your permissions.
- [Customize or run one application](references/web-server.md#write-pages) in `.factbase/web/`. Keep the default pages read-only.
- [Refresh data or reload code](references/web-server.md#refresh) after a change.

## References

- [Markdown and records](references/markdown-entities.md) · [Python entities](references/python-entities.md) · [Database helpers](references/database-examples.md) · [One entity per metric](references/database-examples.md#one-entity-per-metric) · [Template export](references/template-export.md)
- [Directory browsing](references/directory-browsing.md) · [Retrieval](references/retrieval.md) · [FEL](docs/formulas-fel.md)
- [Filing example](references/research-workflow.md) · [Methodology](references/knowledge-methodology.md) · [Modeling](references/knowledge-modeling.md) · [Evidence and integrity](references/provenance-and-integrity.md)
- [SDK](references/sdk.md) · [Operation reference](references/api-reference.md) · [Projections](references/retrieval-projections.md) · [Extensions](references/extensions-and-adapters.md) · [Web server](references/web-server.md)
