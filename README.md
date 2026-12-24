# Factbase

Factbase binds local Markdown and Python files to stable entity IDs. The CLI and Python SDK share a project database at `.factbase/facts.sqlite` that holds node revisions and the current graph of directed triples.

[中文完整指南 / Chinese guide](README_CN.md) · [SDK and application boundaries](references/sdk.md)

## What it provides

- Revisioned nodes with evidence and file locations. Directed triples connect current node IDs.
- Markdown and structured file writes through one Store boundary with hash-verified reads.
- Python knowledge entities: a registered project file whose `get(context, params)` returns live data, such as query results from a project database, when the entity is read.
- Separate entity search and document full-text search. Entity search does not fall back to document bodies.
- Exact decimal observations and bounded FEL evaluation.
- Indexed lookups and read-only connector projections. Back up the database with the files. Re-registering files cannot recover triples.

Factbase does not manage Git history. `init --git` only attempts local `git init`, records the result in `.factbase/activity.jsonl`, and leaves all later Git work to the user or consuming project. It never stages, commits, pushes, or manages branches or remotes.

## Quick start

The checkout launcher selects an available Python 3.11+ interpreter. It does not require a repository-local virtual environment or a manual `PYTHONPATH`.

```sh
FACTBASE=/path/to/factbase
export FB="$FACTBASE/bin/factbase"
mkdir -p /tmp/factbase-demo
cd /tmp/factbase-demo
$FB init --git
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
mkdir -p notes
printf '%s\n' 'Rain `= @rain.value`' > notes/rain.md
$FB register notes/rain.md --id note
$FB add note describes rain
$FB triples --subject note --json
$FB read rain
$FB log rain
$FB check
```

For a source checkout, the module entry point also works directly from either the repository root or `fb-cli` directory without setting `PYTHONPATH`:

```sh
cd /path/to/factbase
python3.11 -m factbase_cli.cli --project /tmp/factbase-demo --safe schema --json
cd fb-cli
python3.11 -m factbase_cli.cli --project /tmp/factbase-demo --safe schema --json
```

Install dependencies separately when needed with `python3.11 -m venv .venv && .venv/bin/python -m pip install './fb-cli'`.

Use `--project DIR` to select a project. Confirm current commands with `$FB schema --json` and `$FB <command> --help`.

## Common operations

```sh
$FB register notes --recursive
$FB search rain --scope entity --limit 20
$FB full-text-search Rain --pattern '**/*.md' --limit 20
$FB list /files --json
$FB subjects --predicate describes --object rain
$FB predicates --subject note --object rain
$FB objects --subject note --predicate describes
$FB read note --json
$FB remove --subject note --predicate describes --object rain
```

Registration reuses the bound ID. Unchanged bytes and effective metadata keep the revision. Use `--expected REV` on a single file to require a particular revision. Omitted graph filters match any value. **Calling `remove` without filters clears every triple.** Follow `next_offset` while a result is truncated.

`register` also accepts Python files declaring `FACTBASE_ENTITY`. Only a live `read` executes the file. See [Python entities](references/python-entities.md) and [database examples](references/database-examples.md).

## CLI contract

All commands use `$FB [global options] <operation> ...`. The authoritative operation list is `$FB schema --json`, and each operation's `--help` is authoritative for parameters and errors. The public surface covers project initialization, node and relation writes, evidence, search, reads, single-payload `apply`, and a simple change log, with bounded ontology, formula, view, and connector support.

## Development

```sh
cd fb-cli
python3.11 -m pip install -e '.[pdf]' pytest ruff
cd ..
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates
.venv/bin/python -m ruff format --check fb-cli/src fb-cli/tests
git diff --check
```

- [AGENTS.md](AGENTS.md) · [SKILL.md](SKILL.md)
- [API reference](references/api-reference.md) · [SDK reference](references/sdk.md)
- [Python entities](references/python-entities.md) · [Database examples](references/database-examples.md) · [Template export](references/template-export.md)
- [Architecture](docs/architecture.md) · [Semantic contract](docs/semantic-contract.md)
- [Chinese guide](README_CN.md) · [中文架构](docs/architecture_CN.md)
