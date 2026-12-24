# Factbase

Factbase is a local knowledge base for research and project work. Register your notes and source files, search them together, and link the records that belong together. When someone needs to check a claim, a citation can take them to the exact passage and version you used.

Keep writing Markdown in the editor you already use. Register a changed file to update the entry and keep its relationships. Use the command line for a lookup, the Python SDK to repeat a query in a script, or the browser to explore the connections.

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Agent workflow (Chinese)](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## What you can do with it

Keep track of sources and corrections in a research project, or connect a project decision with the records that explain it. For metrics, save a reported value with its period and unit, or [read the latest figure from a database](references/entities/database-examples.md#one-entity-per-metric). The [product guide](docs/product-overview.md) explains when to use each approach and what to keep for later.

## Install

Use Git, a POSIX shell and Python 3.11 or later. Substitute your Python executable if needed. If you already have a checkout, start in its root and skip the first two lines.

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

Keep this shell open. `FB` points to the installed CLI. The examples use `FB_ROOT` to find templates and `PYTHON` to run scripts. For PDF text search, install `'./fb-cli[pdf]'` in place of `'./fb-cli'`.

## Quick start

Create a project in a temporary directory, register one Markdown file, then find and read it. To try this with your own files, run the commands in your project directory and use its file paths.

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
printf '%s\n' '# Project notes' 'Keep the original records.' > notes.md
"$FB" register notes.md
"$FB" find 'original records' --field body --json
"$FB" read notes --field body --json
```

`find` returns the note and a matching snippet. `read` shows its body. The filename gives the note its ID, `notes`. After editing the file, register it again to update the entry.

## Where to go next

- [Find a patent and explore its relationships](docs/patent-lookup.md), [trace a financial figure](docs/financial-research-case-study.md) or [revisit a release decision](docs/release-decision.md). You can save notes without evidence and [cite a specific passage](docs/source-evidence-guide.md) when you need a record of the source.
- [Define measurements (Chinese)](references/modeling/observation-types.md) with editable [type files (Chinese guide)](templates/basic-project/types/README.md). Plain `init` skips templates. `init --template basic-project` copies missing files only. Review the definitions and register the ones you want.
- Inspect filters with `"$FB" find --help` or list core operations with `"$FB" --safe schema --json`.

Help and schema commands can run without creating a database. For other operations, start in the project directory or select it with `--project DIR`. By default, top-level help, `schema` and extension command help can run `.factbase/app.py` with your permissions. Use `--safe` before the command to skip extensions and block live [Python reads](references/entities/python-entities.md).

## Keep a project

Back up the project files **together with `.factbase/facts.sqlite`**. The files alone cannot restore relationships, structured records or history. [Recovery notes](docs/architecture.md#state-and-identity) explain what to keep. Manage file history with Git yourself. Only `init --git` attempts to initialize a local Git repository.

## Serve pages

To open your project in a browser, install the web dependencies and copy the page template into the project.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

The [browser template (Chinese guide)](templates/ontology-project/README.md) adds files under `.factbase/web/`. Follow the [server guide](references/projects/web-server.md) to add the project to `repositories.json` and start the server at `http://127.0.0.1:8000/NAME/` (replace `NAME` with your registry key). Only serve projects you trust. Startup imports each registered web app.

## Development

Contribute code or documentation through a [pull request](https://github.com/cp7553479/factbase/pulls). The repository currently has GitHub Issues disabled. For a fix or a bug reproducer, include the steps, expected result and actual result.

Create a branch in your fork or checkout. Follow the [engineering rules](AGENTS.md), keep the change focused and update affected examples and docs. If a public operation changes, update the [API reference](references/sdk/api-reference.md) to match the schema.

The tests live in `fb-cli/tests`. Use the environment from [Install](#install) to run the test suite and check code style.

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

A passing run shows the pytest count and `All checks passed!` from Ruff. `git diff --check` is silent on success.

Push your branch and open the PR against `cp7553479/factbase:main`. Explain what changed and include the checks you ran and their results.

## License

Factbase is licensed under the [Apache License, Version 2.0](LICENSE.md).
