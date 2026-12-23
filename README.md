# Factbase

Factbase is a local-first, file-bound knowledge layer. It stores typed nodes and subject-predicate-object relations in project files, keeps an append-only SQLite index under `.factbase`, records evidence and file locations, and exposes bounded search, reads, writes, and change history. Git is an optional external collaboration tool.

[中文完整指南 / Chinese guide](README_CN.md) · [SDK and application boundaries](references/sdk.md)

## What it provides

- Structured node and relation modeling with stable IDs, evidence, file locations, and revisions.
- Markdown and structured file writes through one Store boundary with hash-verified reads.
- Python knowledge entities: a registered project file whose `get(context, params)` returns live data, such as query results from a project database, when the entity is read.
- Separate entity search and document full-text search. Entity search does not fall back to document bodies.
- Exact decimal observations and bounded FEL evaluation.
- A rebuildable SQLite index and read-only connector projection. The index is not a second fact store.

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
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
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
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
$FB search rain --scope entity --limit 20
$FB full-text-search rain --pattern '**/*.md' --limit 20
$FB list /files --json
$FB relate measurement observes rain station --evidence '[{"id":"proof","rev":1}]'
$FB read rain --json
$FB register entities/sqlite_example.py
$FB read sqlite_example --params '{"limit": 5}' --json
$FB log rain --json
$FB apply '{"operation":"put","params":{"name":"wind","type":"observation","content":{"value":"3","value_type":"decimal"},"id":"wind","expected":0}}'
```

`search` returns structured entity candidates and `list` returns one directory level. `register` registers a declared Python entity and a live `read` runs it with `--params`; copy the [reference template](references/templates/research-project/) into the project to try `sqlite_example`. `full-text-search` handles Markdown and PDF bodies. Read `total`, `truncated`, `next_offset`, `missing`, and `unindexed` before claiming completeness.

## CLI contract

All commands use `$FB [global options] <operation> ...`. The authoritative operation list is `$FB schema --json`, and each operation's `--help` is authoritative for parameters and errors. The public surface covers project initialization, node and relation writes, evidence, search, reads, single-payload `apply`, and a simple change log, with bounded ontology, formula, view, and connector support.

## Development

```sh
cd fb-cli
python3.11 -m pip install -e '.[pdf]' pytest ruff
cd ..
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates --output-format concise
.venv/bin/python -m ruff format --check fb-cli/src fb-cli/tests
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates
```

- [AGENTS.md](AGENTS.md) · [SKILL.md](SKILL.md)
- [API reference](references/api-reference.md) · [SDK reference](references/sdk.md)
- [Python entities](references/python-entities.md) · [Database examples](references/database-examples.md) · [Template export](references/template-export.md)
- [Architecture](docs/architecture.md) · [Semantic contract](docs/semantic-contract.md)
- [Chinese guide](README_CN.md) · [中文架构](docs/architecture_CN.md)
