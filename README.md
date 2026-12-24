# Factbase

Factbase helps you turn scattered notes, reports and data into a local knowledge base. Search across the files you register, connect related records and follow a figure or a claim back to the passage you cited.

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Agent workflow](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

- **Research.** Keep reading notes in Markdown. Pin a quotation to the copy you read so you can check it after the report changes.
- **Project handoffs.** Link a design decision to the incident that prompted it. A teammate who finds the decision can read the original incident report.
- **Metrics.** Save a reported value with its period and unit, or [query a database from Python](references/entities/database-examples.md#one-entity-per-metric) when you need the latest figure.

Use the CLI to explore a project and the SDK to reuse the same queries in scripts. You can keep editing files with your usual tools.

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

A colleague remembers a lens assembly but has lost the patent number. Can you find the patent and show which portfolio it belongs to?

### Register the notes

Create a temporary project outside the checkout. These three fictional notes describe the company, its portfolio and the patent.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'name: Alder Optics' 'type: company' 'region: West' '---' 'Alder Optics owns the portfolio.' > notes/alder.md
printf '%s\n' '---' 'name: Patents' 'type: collection' '---' 'Portfolio includes P001.' > notes/patents.md
printf '%s\n' '---' 'name: Lens' 'type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
```

Registration gives each note an ID. Here the filenames supply `alder`, `patents` and `lens`. The reminder about a missing `notes/README.md` is a suggestion to add a directory summary. You can continue without one.

### Find the number

```sh
"$FB" find assembly --field body --json
"$FB" read lens --json
```

`find` returns `lens` with the snippet `Lens assembly.` and `properties.serial` set to `P001`. `read` shows the full note.

## Follow a result

Record the two relationships described in the notes. Then ask how the company connects to the patent.

```sh
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" path alder lens --direction out --json
"$FB" read patents --json
```

The path runs from `alder` through `patents` to `lens`. The portfolio note says `Portfolio includes P001.` That line lets your colleague check the link you added.

After editing a file, register it again to update the text and keep its links. Try [more queries](references/retrieval/retrieval.md) on this project. **Running `remove` without filters deletes every relationship.**

## Where to go next

- [Trace a financial figure](docs/financial-research-case-study.md) or [revisit a release decision](docs/release-decision.md). You can save notes without evidence and [cite a specific passage](docs/source-evidence-guide.md) when you need a record of the source.
- [Define measurements](references/modeling/observation-types.md) with editable [type files](templates/basic-project/types/README.md). Plain `init` skips templates. `init --template basic-project` copies missing files only. Review the definitions and register the ones you want.
- Inspect filters with `"$FB" find --help` or list core operations with `"$FB" --safe schema --json`. The CLI can show help and list operations without creating a database. By default, top-level help, `schema` and extension command help can run `.factbase/app.py` with your permissions. Use `--safe` before the command to skip extensions and block live [Python reads](references/entities/python-entities.md). Add `--raw` to `read` for the stored registration.

## Keep a project

Back up the project files **together with `.factbase/facts.sqlite`**. The files alone cannot restore relationships, structured records or history. [Recovery notes](docs/architecture.md#state-and-identity) explain what to keep. Manage file history with Git yourself. Only `init --git` attempts to initialize a local Git repository.

## Serve pages

To explore the patent portfolio in a browser, install the web dependencies and copy the page files into the temporary project.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

The [browser template](templates/ontology-project/README.md) adds files under `.factbase/web/`. Follow the [server guide](references/projects/web-server.md) to add the project to `repositories.json` and start the server at `http://127.0.0.1:8000/NAME/` (replace `NAME` with your registry key). Only serve projects you trust. Startup imports each registered web app.

## Development

GitHub Issues are disabled for this repository. To report a bug with a fix or a reproducer, include the steps, expected result and actual result in your [pull request](https://github.com/cp7553479/factbase/pulls).

Create a branch in your fork or checkout. Follow the [engineering rules](AGENTS.md), keep the change focused and update affected examples and docs. If a public operation changes, update the [API reference](references/sdk/api-reference.md) to match the schema.

Use the environment from [Install](#install) to run the test suite and check code style.

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

A passing run shows the pytest count and `All checks passed!` from Ruff. `git diff --check` is silent on success.

Push your branch and open the PR against `cp7553479/factbase:main`. Explain what changed and include the checks you ran and their results.
