# Factbase

Factbase registers project files under stable IDs. Use `ls` to browse directories, `find` to locate entities and `read` to inspect content. The CLI and Python SDK share one SQLite database for node revisions and a directed RDFLib graph.

[中文指南](README_CN.md) · [Agent workflow](SKILL.md) · [Python SDK](references/sdk.md) · [API reference](references/api-reference.md)

## Install

From the repository root, use Python 3.11 or later. Install the `./fb-cli[pdf]` extra if you need PDF text.

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB="$PWD/.venv/bin/factbase"
```

You can also run `bin/factbase` from the checkout with the dependencies installed. Set `PYTHON` to the interpreter you want it to use. Select a project with `"$FB" --project DIR` or work from its directory. Check the installed contract with `"$FB" schema --json` and `"$FB" find --help`.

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

`alder` owns the collection `patents`. The collection contains `lens`. The display name “Patents” identifies neither the direction nor the predicate. In `triples`, `items` holds matching edges and `nodes` holds the endpoints by ID. The `properties` on `alder` include `region`. Each node's `edges` page includes direct incoming and outgoing triples, without expanding its neighbors.

## Follow a result

Continue in the same project. The first two calls page through the collection's two edges independently of the entity results. The last call removes only its link to the patent.

```sh
"$FB" find Patents --edge-limit 1 --json
"$FB" find --where '{"id":"patents"}' --edge-offset 1 --edge-limit 1 --json
"$FB" full-text-search assembly --pattern 'notes/*.md' --json
"$FB" trace alder --direction out --depth 2 --json
"$FB" path alder lens --direction out --json
"$FB" read '@lens#1' --field body --line 1 --count 1 --json
"$FB" remove --subject patents --predicate contains --object lens
```

- `find` defaults to metadata. Its explicit modes are `fulltext`, `semantic` and `hybrid`. `full-text-search` returns document snippets and locators. See [retrieval](references/retrieval.md) for filters, scores and paging.
- `add` ignores duplicate triples. Omitted filters match any value. **Calling `remove` with no filters clears the graph.** Use `trace` for multiple hops and `path` for a shortest route.
- Register an edited file again to update its node while preserving edges. A single registration accepts `--expected REV`. Unchanged bytes and effective metadata keep the revision. `log` shows node history. Fixed reads omit the current graph.
- A [Python entity](references/python-entities.md) declares `FACTBASE_ENTITY`. Only a live `read` runs its `get(context, params)`. See the [SQLite and database examples](references/database-examples.md).
- Use `observe` for exact decimal observations. [FEL](docs/formulas-fel.md) evaluates bounded formulas with `eval` and renders Markdown with `render`.

Back up `.factbase/facts.sqlite` with the files. Re-registering files cannot restore the graph, structured records or history. Use Git directly for file history. `init --git` optionally attempts local initialization and logs the result in `.factbase/activity.jsonl`. Factbase never stages, commits, pushes or manages branches or remotes.

## Development

Run these commands from the repository root.

```sh
.venv/bin/python -m pip install -e './fb-cli[pdf]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates
git diff --check
```

[Engineering rules](AGENTS.md) · [Architecture](docs/architecture.md) · [Semantic contract](docs/semantic-contract.md) · [Template export](references/template-export.md)
