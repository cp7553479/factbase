# Factbase

Factbase is a local knowledge base for research that gets challenged. Financial analysis, due diligence, engineering postmortems — anywhere a number or a decision will eventually be questioned, the question "how do you know?" needs an answer your notes can give.

The pain is rarely in finding the information. It shows up afterward, quietly. A figure you quoted from a filing gets corrected, and the memo keeps citing something that no longer exists. A supplier relationship points the wrong way in your notes and nobody notices until the model breaks. A total you summed from line items turns out to include items the table never listed. A conviction you hold can no longer be reconstructed, because the notes kept the conclusion and dropped the passage behind it.

Four ideas shape the tool. An **ontology** you define gives entries, fields and relations a shared meaning. **Provenance** ties every claim to the passage and revision it came from. **Two kinds of knowledge** sit side by side: reported values recorded exactly as disclosed, and living values read from your database at the moment you ask. And everything stays **local** — plain Markdown files you own, one SQLite file beside them, no account and no cloud.

Work on the command line, repeat a query from a script through the Python SDK, or open the project in a local graph browser and walk from a company to its products, its customers and the filings behind them. If you read filings and write memos, [trace a corrected financial figure](docs/financial-research-case-study.md) to see the whole loop in one sitting.

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Agent workflow (Chinese)](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## An ontology that grows with your domain

You can start with plain notes. No vocabulary is required, and the first week of a project usually does not need one. When the same distinction keeps coming up, define it once instead of restating it in every note.

A **type** is an editable Markdown file that names its required fields — subject, period, unit, whatever your domain needs. A **predicate** is a named, directed relation that can declare which types it connects, and `add` refuses a connection that breaks the rule. Types can extend other types, so `money_observation` inherits every field of `numeric_observation` and adds a currency. Once definitions are registered, records written against them share the same field names and constraints. Without that shared shape, free text quietly forks: `revenue`, `Revenue` and `total revenue` pile up as different strings, and no filter can bring them back together. With it, a filter, a comparison or a graph query written six months later still means what it meant the day you wrote it.

`init --template` copies starter ontologies into the project. They fill in missing files only and register nothing; read the definitions, edit what does not fit, and register the ones you want.

| Template | What it gives you |
| --- | --- |
| `basic-project` | Numeric and money observation types, with period, unit and currency |
| `tech-company` | Companies, people, products and models, plus source and metric directories wired to the graph browser |
| `research-project` | Research pages that connect an investment judgment to the records it draws on |
| `ontology-project` | The read-only ontology browser on its own |

## Provenance you can audit

Every claim can carry its evidence. `cite` records a quote and its position inside a specific revision of a source file. `put --evidence` attaches that citation to the record, and `read --trace` shows the passage with a `verified` flag telling you whether the quote still sits at the recorded position. If a source file is edited later, `check` reports the drift until the file is registered again.

History is kept per record, so a fixed read such as `@alder_founding#1` returns exactly what a memo cited months ago — the sentence, the fields, the value. When the filing is later corrected, the correction becomes revision 2 beside it. The memo and the current filing are both checkable, and the difference between them sits in `log` rather than in someone's memory.

One line matters here. Factbase verifies wording and position, and it never judges whether a sentence is true. That judgment stays yours. What changes is that anyone can now inspect what you read, when you read it, and whether the source still says the same thing.

## Reported values and living values

Two kinds of numbers live in a research project, and they need different treatment.

A value that was reported once — quarterly revenue, a purchase commitment, a headcount — belongs in a **record**: an entry with its period, unit and currency, kept as an exact decimal string. The unit goes in as printed; Factbase never converts currencies or units for you. A type can make these fields required, so a record without its period fails to write.

Aggregation hides a second trap. An issuer's stated total and your sum of its line items are different facts with different scopes — filing totals can include items no line item names. Record each figure as printed, and when you genuinely need an aggregate, write it as its own record with its own basis and its own citation. Nothing blends silently.

A value that keeps changing does not belong in a record at all. Copying it guarantees staleness — someone has to remember to refresh it, and every reader has to guess how old it is. A small **Python entry** reads it from your database at the moment you ask, so there is nothing to refresh and nothing to doubt. The entry's file stays the same; the answer moves with the data.

The rule of thumb is simple. Record what was reported, query what is true now. To reproduce an earlier memo, read the record revision the memo cited — live reads serve only the present. Live reads run with your permissions, `--raw` shows the stored registration instead, and `--safe` skips all extensions.

## Made for research that gets challenged

Each of these failures has a matching habit. Register the filing, transcript or spec sheet as a source, cite the sentence a figure came from, and store the figure as an observation with its period and unit — so a corrected filing leaves your citation intact, and the gap between what you read and what the company says now is visible in `log`. Connect the actors with directed relations — company to product, investor to company, supplier to capacity agreement — so a swapped direction is a visible statement you can fix, not a half-remembered sentence in prose. The tech-company template adds a convention for tying each relation to its supporting passage, with the nature of the disclosure recorded alongside, so an issuer projection never sits in your notes disguised as a signed contract.

When someone challenges a number in your memo, `read --trace` walks from the number to the sentence, in the version you actually read. That single command is the difference between defending the work and re-doing it.

[Trace a corrected financial figure](docs/financial-research-case-study.md) runs this loop on a gross-profit question. [The public filing walkthrough](references/modeling/research-workflow.md) records a filing URL and its locators without fetching anything, so the exercise works offline. When the question is whether a decision still holds, [revisit a release decision](docs/release-decision.md) mixes recorded evidence with live test results.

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

`find` returns the note with a matching snippet, and `read` shows its body. The filename gives the note its ID, `notes`. The next four sections build on this same project.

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

`cite` stores the quote and its position, pinned to revision 1 of `founding`. `put` writes the claim record with that citation attached, and `add` records a directed relation; both endpoints must already exist. `read --trace` lists the citation with `verified: true`, which means the quote was found at the given position in that revision.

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

### Record a reported value

Give reported numbers a shared shape so filters and comparisons work later. Copy the observation types into the project, register one, then put a figure with its citation.

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
printf '%s\n' 'Alder Optics reported second-quarter revenue of 42.0 million USD.' > revenue.md
"$FB" register revenue.md
"$FB" cite '@revenue#1' --id revenue_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics reported second-quarter revenue of 42.0 million USD"}'
"$FB" put 'Alder Q2 revenue' numeric_observation '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' --id alder_q2_revenue --evidence '[{"id":"revenue_line","rev":1}]'
"$FB" read alder_q2_revenue --trace
```

The type requires subject, metric, period, value and unit, so a record without one of them fails to write. Amounts stay decimal strings — `"42.0"` remains `"42.0"` when you read it back. Money adds a required currency through the `money_observation` type, which extends `numeric_observation`.

## Know before you write

- A project is its files plus `.factbase/facts.sqlite`. Back up both. Registering the files again cannot rebuild relations, structured records or history.
- Relations have no history. Only the current set is stored, and `remove` without filters deletes all of it.
- `delete` removes the node's file when the file is unchanged since it was registered. This includes files you registered in place.
- The database schema is versioned and there is no automatic migration. Factbase refuses a database written by an unsupported schema.
- `find --type` matches the declared type exactly; subtypes are not included.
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

## Serve pages

To open your project in a browser, install the web dependencies and copy the page template into the project.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

The [browser template (Chinese guide)](templates/ontology-project/README.md) adds files under `.factbase/web/`. Follow the [server guide](references/projects/web-server.md) to add the project to `repositories.json` and start the server at `http://127.0.0.1:8000/NAME/` (replace `NAME` with your registry key). Only serve projects you trust. Startup imports each registered web app.

The graph view renders your ontology as it is. Clicking a node shows its fields and body, with the citations and source links collected in an annotations panel; clicking an edge names its subject, predicate and object and lists the evidence records behind it. A plus sign on a node expands all of its direct neighbors, and the type view shows fields, supertypes and direct instances with inheritance drawn in. Search, keyboard navigation and deep links to `?node=ID` come with the template.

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

**Templates**

- [Tech company ontology (Chinese guide)](templates/tech-company/README.md) and the [measurement types it builds on (Chinese)](templates/basic-project/types/README.md)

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
