# Factbase

Factbase gives Markdown files, Python queries and structured records stable IDs. Browse registered directories with `ls`, locate entities with `find` and inspect selected content with `read`. The CLI and Python SDK share one SQLite database for node revisions and the current directed graph.

[中文指南](README_CN.md) · [Agent workflow](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## Install

Run these commands from the repository root with Python 3.11 or later. Extras add `pdf` to read PDF text and `web` to serve pages, as in `'./fb-cli[web]'`. Keep the same shell for the examples.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

The first operation, including `schema`, can load `.factbase/app.py` with your process permissions. Use `"$FB" --safe schema --json` to skip extensions. Safe mode also blocks live Python reads. Use `read ID --raw` for stored content.

`FB` selects the installed command. `"$FB_ROOT/bin/factbase"` runs the checkout using `PYTHON`. Run commands in the project directory or pass `--project DIR` before the operation. In a project, use `"$FB" schema --json` for the operation inventory and `"$FB" find --help` for filters.

## Quick start

This example creates a temporary project with a company, its patent collection and one patent. Each file supplies a node. The file stem supplies its ID when no ID is declared.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'name: Alder Optics' 'type: company' 'region: West' '---' 'Company profile.' > notes/alder.md
printf '%s\n' '---' 'name: Patents' 'type: collection' '---' 'Patent portfolio.' > notes/patents.md
printf '%s\n' '---' 'name: Lens' 'type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" ls /files/notes --json
"$FB" find --type company --where '{"region":"West"}' --json
"$FB" triples --subject alder --json
"$FB" predicates --subject patents --json
"$FB" objects --subject patents --predicate contains --json
"$FB" subjects --predicate owns --object patents --json
"$FB" read lens --json
"$FB" check
```

Expect `find` to return `alder` with `properties.region` set to `West`. The two links are `alder → owns → patents` and `patents → contains → lens`. `objects` returns `lens` and `subjects` returns `alder`. In `triples`, `items` holds matching edges and `nodes` holds the endpoints by ID. Each node's `edges` page includes direct incoming and outgoing triples, without expanding its neighbors.

## Follow a result

Continue in the same project. The first two calls page through the collection's two edges independently of the entity results. The last call removes only its link to the patent.

```sh
"$FB" find Patents --edge-limit 1 --json
"$FB" find --where '{"id":"patents"}' --edge-offset 1 --edge-limit 1 --json
"$FB" find assembly --field body --pattern 'notes/*.md' --json
"$FB" trace alder --direction out --depth 2 --json
"$FB" path alder lens --direction out --json
"$FB" read '@lens#1' --field body --line 1 --count 1 --json
"$FB" remove --subject patents --predicate contains --object lens
```

The first page gives `edges.next_offset=1`. The next page ends the list. The body search finds `Lens assembly.` and the path runs through `patents`. The removal returns `removed=1` and leaves `alder → owns → patents` intact.

- `find` searches stored fields and bodies. Use `--field name`, `--field aliases`, `--field description`, `--field body` or a property path to narrow the search. Phrase hits include a snippet, field, line and optional page. See [retrieval](references/retrieval/retrieval.md) for filters, scores and paging.
- `add` ignores duplicate triples. Omitted filters match any value. **Calling `remove` with no filters clears the graph.** Use `trace` for multiple hops and `path` for a shortest route.
- Register an edited file again to update its node while preserving edges. A single registration accepts `--expected REV`. Unchanged bytes and effective metadata keep the revision. `log` shows node history. Fixed reads omit the current graph.
- A [Python entity](references/entities/python-entities.md) declares `FACTBASE_ENTITY`. Only a live `read` runs its `get(context, params)`. See the [SQLite and database examples](references/entities/database-examples.md).
- For measurements, copy the [type files](templates/basic-project/types/README.md) you need or run `"$FB" init --template basic-project` to fill missing files. Plain `init` skips templates. Review and edit the files, then `register` the numeric type before the optional money type. Use `put` for records. See the [step-by-step guide](references/modeling/observation-types.md) and [filing example](references/modeling/research-workflow.md).

## Keep a project

Back up `.factbase/facts.sqlite` with the files. Re-registering files cannot restore the graph, structured records or history. If the [database schema](docs/architecture.md#state-and-identity) is unsupported, keep the original intact and start any new project in a different directory. Use Git directly for file history. `init --git` optionally attempts local initialization and logs the result in `.factbase/activity.jsonl`. Factbase never stages, commits, pushes or manages branches or remotes.

[Markdown and records](references/entities/markdown-entities.md) · [One entity per metric](references/entities/database-examples.md#one-entity-per-metric) · [Sources and evidence](docs/source-evidence-guide.md) · [Financial research case](docs/financial-research-case-study.md)

## Serve pages

Install `"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"`. Run `"$FB" --project DIR init --template ontology-project` to browse entities, directed relations and sources in the [ontology browser](templates/ontology-project/README.md). Choose [`tech-company`](templates/tech-company/README.md) for the same browser with company and product definitions, or `research-project` for research pages. Templates only fill missing files. Register definitions separately.

Add each reviewed project to `$FB_ROOT/repositories.json`. Run `"$FB_ROOT/bin/factbase" serve` from any directory to open its pages at `http://127.0.0.1:8000/NAME/`. See the [web server guide](references/projects/web-server.md) for the registry format, custom pages and reload behavior.

## Development

Run these commands from the repository root.

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

[Engineering rules](AGENTS.md) · [Architecture](docs/architecture.md) · [Semantic contract](docs/semantic-contract.md) · [Ontology browser](templates/ontology-project/README.md) · [Tech company template](templates/tech-company/README.md) · [Research project template](templates/research-project/README.md) · [Template export](references/projects/template-export.md) · [Web server](references/projects/web-server.md)
