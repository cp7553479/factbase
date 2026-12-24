# Factbase

Factbase is a local knowledge base for research and project work. Your knowledge lives in ordinary Markdown files that stay where they are. Factbase gives each file a stable ID, indexes its text, and keeps relationships, revision history and citations in one SQLite file beside them.

Its premise is that notes contain claims, and claims have to survive scrutiny. A figure copied from a filing is stored with a citation to the sentence it came from, pinned to the revision you read. Months later, anyone can trace the number back to those exact words and see whether the source still says the same thing.

Work on the command line, repeat a query from a script with the Python SDK, or open the project in a local browser and follow the graph by clicking. There is no account and no cloud. Everything stays on your machine.

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Agent workflow (Chinese)](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## Why Factbase

- **Your files stay yours.** Notes remain plain Markdown that you edit with any tool and version with Git. Register a changed file and its entry updates in place; the ID and the relationships survive.
- **Claims carry their evidence.** A citation binds a claim to a quote and its position inside a pinned revision of a source file. `read --trace` shows the passage and whether it still matches.
- **The graph answers questions.** Relations are directed and named, and a predicate can restrict which types it connects. Ask from either end which records a decision depends on, or walk the path between two entries.
- **History is kept per record.** Every change adds a revision. A fixed read such as `@notes#1` returns the entry as it was, and a stale concurrent write fails and changes nothing.
- **Values stay exact.** Records keep numbers as decimal strings next to their period, unit and status. Factbase never converts units or currencies for you.
- **One project, three entrances.** The CLI, the SDK and the browser read the same IDs and the same data, so a note written for people and a value queried by a script live in one place.

## What you can do with it

**Research that has to be checkable.** Copy a figure from a source file, cite the sentence it came from, and store the number as a record with its period and unit. When the source is corrected later, your earlier citation still resolves to the wording you saw, and the correction becomes a new revision. [Trace a financial figure](docs/financial-research-case-study.md) walks through this, and [finding a patent from a note fragment](docs/patent-lookup.md) applies the same habit to prior art.

**Decisions and their context.** Connect the incident that prompted a decision, the decision itself and the metric that shows whether it worked. Whoever picks the work up later starts from one remembered word and follows the trail. [Revisit a release decision](docs/release-decision.md) shows that handoff.

**Numbers that move.** A value reported once belongs in a record. A value that changes every quarter does not need to be copied at all; [a small Python entry can read it from your database](references/entities/database-examples.md#one-entity-per-metric) at the moment you ask.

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

Keep this shell open. `FB` points to the installed command, `FB_ROOT` is the checkout the examples use to find templates, and `PYTHON` runs scripts in the same environment. Keep the knowledge base you work on in its own directory, outside the checkout; the examples below create one in a temporary directory. For PDF text search, install `'./fb-cli[pdf]'` in place of `'./fb-cli'`.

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

`find` returns the note with a matching snippet, and `read` shows its body. The filename gives the note its ID, `notes`. The next two sections build on this same project.

### Keep the earlier wording

History is kept per record. Correct the note, register it again, and both versions stay readable.

```sh
printf '%s\n' '# Project notes' 'Keep the original records; review after the audit.' > notes.md
"$FB" register notes.md
"$FB" log notes --json
"$FB" read '@notes#1' --field body --json
"$FB" read notes --field body --json
```

`log` lists revisions 1 and 2. The fixed read with `@notes#1` returns the original sentence, and the ordinary read returns the current one. Nothing was overwritten.

### Attach evidence to a statement

A claim can point at the passage it came from. Register a source file and the subject it describes, cite the sentence, and write the claim with the citation attached.

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
printf '%s\n' '# Alder Optics' 'An optics company kept as the example subject.' > alder.md
"$FB" register alder.md
"$FB" cite '@founding#1' --id founding_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics was founded on 11 April 2019"}'
"$FB" put 'Alder Optics was founded on 11 April 2019' claim '{"value":{"date":"2019-04-11"}}' --id alder_founding --evidence '[{"id":"founding_line","rev":1}]'
"$FB" add alder_founding describes alder
"$FB" read alder_founding --trace
```

`cite` stores the quote and its position, pinned to revision 1 of `founding`. `put` writes the claim record with that citation attached, and `add` records a directed relation; both endpoints must already exist. `read --trace` lists the citation with `verified: true`, which means the quote was found at the given position in that revision. Factbase checked the wording. It did not judge whether the sentence is true.

### Correct a statement

When the source changes, record the correction and keep the earlier wording readable.

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
"$FB" cite '@founding#2' --id corrected_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics was founded on 18 April 2019"}'
"$FB" put 'Alder Optics was founded on 18 April 2019' claim '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 --evidence '[{"id":"corrected_line","rev":1}]'
"$FB" log alder_founding
"$FB" read '@alder_founding#1' --field date
```

`--expected 1` tells `put` which revision you believe is current. If another terminal wrote revision 2 first, the write fails with a revision conflict and nothing changes. `log` lists both revisions, and the fixed read still returns `2019-04-11`.

## Know before you write

- A project is its files plus `.factbase/facts.sqlite`. Back up both. Registering the files again cannot rebuild relations, structured records or history.
- Relations have no history. Only the current set is stored, and `remove` without filters deletes all of it.
- `delete` removes the node's file when the file is unchanged since it was registered. This includes files you registered in place.
- The database schema is versioned and there is no automatic migration. Factbase refuses a database written by an unsupported schema.
- A command run in a directory without `.factbase/` creates an empty project there. Start in the project directory or pass `--project DIR`.
- Project code runs with your permissions. Most operations load `.factbase/app.py` first, including top-level `--help` and `schema`, and a live read runs its Python entry. Pass `--safe` before a command to skip both.

## Everyday commands

| You want to | Use |
| --- | --- |
| Browse registered files | `ls` |
| Find an item by text, field or filter | `find` |
| Resolve a name or alias to IDs | `resolve` |
| Match a relation, or list one end of one | `triples`, `subjects`, `predicates`, `objects` |
| Walk several hops, or find a path | `trace`, `path` |
| Read a field or an old revision | `read`, with `@ID#REV` to pin |
| List changes, check the project | `log`, `check` |

The [retrieval guide](references/retrieval/retrieval.md) explains filters, paging and snippets with runnable examples.

## Records, metrics and Python-backed entries

Plain notes cover most cases. Add structured records when a value needs its own identity, history or citations. A record type can require fields such as subject, metric, period and unit, and `put` writes with a revision check.

Types are editable files. `"$FB" init --template basic-project` copies the [measurement templates (Chinese guide)](templates/basic-project/types/README.md) into the project; plain `init` skips templates. Review the definitions and register the ones you want. The [measurement guide (Chinese)](references/modeling/observation-types.md) walks through the modeling choices.

An entry can also be a small Python file whose function queries your database at read time, so values that keep changing stay where they change. Live reads execute with your permissions; add `--raw` to `read` to see the stored registration instead.

## Serve pages

To open your project in a browser, install the web dependencies and copy the page template into the project.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

The [browser template (Chinese guide)](templates/ontology-project/README.md) adds files under `.factbase/web/`. Follow the [server guide](references/projects/web-server.md) to add the project to `repositories.json` and start the server at `http://127.0.0.1:8000/NAME/` (replace `NAME` with your registry key). Only serve projects you trust. Startup imports each registered web app.

## Keep a project

Back up the project files **together with `.factbase/facts.sqlite`**. The files alone cannot restore relationships, structured records or history. [Recovery notes](docs/architecture.md#state-and-identity) explain what to keep. Manage file history with Git yourself. Only `init --git` attempts to initialize a local Git repository.

## Where to go next

**Worked examples**

- [Find a patent and follow its relationships](docs/patent-lookup.md)
- [Trace a corrected financial figure](docs/financial-research-case-study.md), then the [public filing walkthrough](references/modeling/research-workflow.md)
- [Revisit a release decision](docs/release-decision.md) with live test results

**Handbooks**

- [Markdown entries and front matter](references/entities/markdown-entities.md), and [search, filters and paging](references/retrieval/retrieval.md)
- [Citations and integrity checks](references/modeling/provenance-and-integrity.md), with a shorter [source guide](docs/source-evidence-guide.md)
- [Measurement types (Chinese)](references/modeling/observation-types.md) and [CLI guide (Chinese)](docs/cli-guide_CN.md)

**Comparisons and design**

- [Where Factbase fits](docs/product-overview.md), [how it compares with graph databases and wikis](docs/ontology-comparisons.md), and the [architecture](docs/architecture.md) behind it

**For agents and scripts**

- [Agent workflow (Chinese)](SKILL.md) and the [Python SDK](references/sdk/README.md) with its [operation reference](references/sdk/api-reference.md)

## Development

Contribute code or documentation through a [pull request](https://github.com/cp7553479/factbase/pulls). The repository currently has GitHub Issues disabled. For a fix or a bug reproducer, include the steps, expected result and actual result.

Create a branch in your fork or checkout. Follow the [engineering rules](AGENTS.md), keep the change focused and update affected examples and docs. If a public operation changes, update the [API reference](references/sdk/api-reference.md) to match the schema, and check whether a test pins the wording of a page you touched.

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
