# Factbase

Factbase is a local knowledge base for research that must withstand scrutiny. It is intended for work such as financial analysis, due diligence and engineering postmortems, where conclusions are revisited long after they are written and the basis for each claim should remain inspectable.

![A highlighted passage in a source document leads to a record linked to other entries.](docs/images/factbase/overview.png)

Four ideas shape the tool. A user-defined **ontology** gives entries, fields and relations a shared meaning. **Provenance** binds each claim to the passage and revision it came from. Two kinds of knowledge coexist. Reported values are recorded exactly as disclosed; dynamic values are read from a database at the time they are requested. All data remains **local**, consisting of plain Markdown files and a single SQLite file beside them, with no account and no cloud service.

The command line supports ad hoc lookups, the Python SDK supports scripted queries, and a local star map renders the ontology for interactive exploration, from a company to its products, customers and the filings behind them. The [financial research case study](docs/financial-research-case-study.md) demonstrates the complete workflow.

[中文指南](README_CN.md) · [Install](#install) · [Quick start](#quick-start) · [Documentation](docs/README.md) · [Agent workflow (Chinese)](SKILL.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## An ontology that grows with your domain

Use [standard RDF terms](references/sdk/vocabulary.md) in project declarations. `schema` lists classes and properties from registered nodes and `ontology.ttl`. `triples --semantic` distinguishes explicit statements from inferred ones. Add `shapes.ttl` to validate writes with pySHACL, installed with Factbase.

A project may begin with plain notes, and no vocabulary is required initially. When a distinction recurs across records, define it once rather than restating it in each note.

A **type** is an editable Markdown file that declares its required fields, such as subject, period or unit, according to the needs of the domain. An object property names a directed relation. Its domain and range imply class membership. Use [SHACL shapes](references/sdk/vocabulary.md) to reject invalid connections. Types can extend other types, so `money_observation` inherits every field of `numeric_observation` and adds a currency. Once definitions are registered, records written against them share the same field names and constraints. Free text without this shared structure diverges; `revenue`, `Revenue` and `total revenue` accumulate as distinct strings that no filter can reconcile. With it, a filter, a comparison or a graph query retains its meaning for the life of the project.

`init --template` copies starter ontologies into the project. They fill in missing files only and perform no registration; review the definitions, adjust any that do not fit, and register those you intend to use.

| Template | What it gives you |
| --- | --- |
| `basic-project` | Numeric and money observation types, with period, unit and currency |
| `tech-company` | Companies, people, products and models, plus source and metric directories wired to the star map browser |
| `research-project` | Research pages that connect an investment judgment to the records it draws on |
| `Normal` | Read-only graph browser and an optional [financial disclosure database](templates/Normal/database/README.md) |

## Auditable provenance

Every claim can carry its basis. A Markdown statement mentions its source with `[[cite:ID]]` beside it, and `cite` lists those targets. A record references a source node as a whole: `write --dcterms-references` pins the source revision and may carry a note and a position within the source. `references` lists the references of a node and the nodes that reference it. If a source file is edited afterwards, `check` reports the drift until the file is registered again.

History is maintained per record, so a fixed read such as `@alder_founding#1` returns exactly what a memo cited months earlier, including the sentence, the fields and the value. When the source is later corrected, the correction becomes revision 2 beside it. Both the memo and the current filing remain checkable, and the difference between them is recorded in `log`.

One boundary deserves emphasis. Factbase keeps the reference to the revision that was read; it does not evaluate whether a statement is true or whether the source supports it. That judgment remains with the author. What the record adds is that any reader can read the same revision and see whether the source still states the same thing.

Recording who made a statement is the closest practicable substitute for verifying it. An issuer projection, a counterparty account of the same arrangement, a court filing and a journalist summary are four distinct claims. Fields are user-definable, so the disclosure nature should be recorded on the entry. A projection, read beside a signed contract, supports conclusions that neither document supports on its own.

## Reported values and dynamic values

Research projects contain two kinds of values, and they require different treatment.

A value reported once, such as quarterly revenue, a purchase commitment or a headcount, belongs in a **record**, an entry carrying its period, unit and currency, preserved as an exact decimal string. Units are stored as printed; Factbase does not convert currencies or units. A type may declare these fields required, in which case a record missing its period cannot be written.

Totals require the same discipline. An issuer stated total and a sum computed from its line items are different facts with different scopes, since filing totals may include items that no line item names. Record each figure as printed, and where an aggregate is required, store it as a separate record with its own basis and reference.

A value that changes continuously does not belong in a record. A small **Python entry** reads it from the database at the time it is requested, so the figure is current whenever it is viewed. The entry's file remains unchanged; the returned value follows the data.

The general principle is to record values as they were reported and to query values that must remain current. To reproduce an earlier memo, read the record revision the memo cited; live reads serve only the present. Live reads execute with the user's permissions, `--raw` displays the stored registration instead, and `--safe` skips all extensions.

![Factbase architecture showing how a local project stores and serves knowledge.](docs/images/factbase/architecture.en.svg)

*The project files and SQLite database together form the knowledge base.*

## A workflow for research under scrutiny

```mermaid
flowchart TD
    A["Select evidence and<br/>register the source"]:::source --> B["Write a claim and pin<br/>the source revision.<br/>Link entities and<br/>reuse records in queries."]:::record
    B --> C["Weigh the evidence and<br/>draw a conclusion"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

*You decide which evidence supports each claim and what conclusions it warrants.*

The distinctions that safeguard a conclusion are established at recording time. Register the filing, transcript or specification as a source. Store the figure as an observation with its period, unit and a reference to the source revision. A corrected filing then leaves the earlier reference intact, and the gap between what was read and what the company currently states remains visible in `log`. Connect the parties with directed relations, such as company to product, investor to company or supplier to capacity agreement, so that direction is a property of the data and can be verified at a glance. The tech-company template adds a convention for tying each relation to its supporting passage, with the disclosure nature recorded alongside, so that projected figures remain distinguishable from contracted obligations.

When a figure in a record is questioned, `references` names the source revision that was actually read, and a fixed read returns it. This distinguishes defending the work from repeating it.

The same practices scale to automated pipelines. Capture workers deliver raw extracts; a single writer stores records with references attached; `check` reports every entry whose file no longer matches its registration; and a fixed read-back precedes publication. The gate is identical whether the writer is a person or a script.

[Trace a corrected financial figure](docs/financial-research-case-study.md) applies this workflow to a gross-profit question. [The public filing walkthrough](references/modeling/research-workflow.md) records a filing URL and its locators without fetching anything, so the exercise can be completed offline. When the question is whether a decision still holds, [revisit a release decision](docs/release-decision.md) combines recorded evidence with live test results.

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

Keep this shell open. `FB` points to the installed command, `FB_ROOT` is the checkout used by the examples to find templates, and `PYTHON` runs scripts in the same environment. Keep the knowledge base in its own directory, outside the checkout; the examples below create one in a temporary directory. For PDF text search, install `'./fb-cli[pdf]'` in place of `'./fb-cli'`.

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

`find` returns the note with a matching snippet, and `read` displays its body. The filename provides the note with its ID, `notes`. The next four sections build on this project.

### Keep the earlier wording

History is maintained per record. Correct the note and register it again; both versions remain readable.

```sh
printf '%s\n' '# Project notes' 'Keep the original records; review after the audit.' > notes.md
"$FB" register notes.md
"$FB" log notes --json
"$FB" read '@notes#1' --field body --json
"$FB" read notes --field body --json
```

`log` lists revisions 1 and 2. The fixed read with `@notes#1` returns the original sentence, and the ordinary read returns the current one. Nothing was overwritten.

### Reference a source from a statement

A claim can reference the passage it came from. Register a source file and the subject it describes, then write the claim with a reference to the source revision and the quoted line.

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
printf '%s\n' '# Alder Optics' 'An optics company kept as the example subject.' > alder.md
"$FB" register alder.md
"$FB" write '{"value":{"date":"2019-04-11"}}' --rdfs-label 'Alder Optics founding date' --rdf-type claim --id alder_founding --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019"}}]'
"$FB" add alder_founding describes alder
"$FB" references alder_founding
```

`write` pins the claim’s `dcterms:references` to revision 1 of `founding`. `references` shows the pinned revision and the quoted line. Separately, `add` records the directed relation `alder_founding → describes → alder`. Both nodes must already exist.

### Correct a statement

After registering the corrected source, decide whether the claim needs to change. Here the new date warrants a second revision of the claim.

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019"}}]'
"$FB" log alder_founding
"$FB" read '@alder_founding#1' --field date
```

`--expected 1` tells `write` which revision is believed to be current. If another terminal has already written revision 2, the write fails with a revision conflict and no data changes. `log` lists both revisions. The fixed read still returns `2019-04-11`.

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

*Each claim revision on the left points to its pinned source revision on the right. After reviewing the corrected source, the author changed the founding date from 2019-04-11 to 2019-04-18.*

### Record a reported value

Give reported figures a shared structure so that filters and comparisons remain possible later. Copy the observation types into the project, register one, then write a figure with its reference.

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
printf '%s\n' 'Alder Optics reported second-quarter revenue of 42.0 million USD.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' --rdfs-label 'Alder Q2 revenue' --rdf-type numeric_observation --id alder_q2_revenue --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" references alder_q2_revenue
```

The type requires subject, metric, period, value and unit; a record missing any of them cannot be written. Amounts remain decimal strings; `"42.0"` reads back as `"42.0"`. The `money_observation` type extends `numeric_observation` and adds a required currency.

## Know before you write

- A project is its files plus `.factbase/facts.sqlite`. Back up both. Registering the files again cannot rebuild relations, structured records or history.
- Relations have no history. Only the current set is stored, and `remove` without filters deletes all of it.
- `delete` removes the node's file when the file is unchanged since it was registered. This includes files you registered in place.
- The database schema is versioned. Factbase refuses a database written by an unsupported schema. Convert schema 8 or 9 into a new directory using the [migration script](references/sdk/references.md#迁移旧版项目).
- `find --rdf-type` matches the declared type exactly; subtypes are not included.
- A command run in a directory without `.factbase/` creates an empty project there. Start in the project directory or pass `--project DIR`.
- Project code runs with your permissions. Most operations load `.factbase/app.py` first, including top-level `--help` and `schema`, and a live read runs its Python entry. Pass `--safe` before a command to skip both.

## Everyday commands

| You want to | Use |
| --- | --- |
| Browse registered files | `ls` |
| Find an item by text, field or filter | `find` |
| Resolve a name or alias to IDs | `resolve` |
| Write a record, a Markdown body or a file reference | `write` |
| Match a relation, or list one end of one | `triples`, with `distinct` |
| List body mentions or whole-node references | `cite`, `references` |
| Walk several hops, or find a path | `trace`, `path` |
| Read a field or an old revision | `read`, with `@ID#REV` to pin |
| List changes, check the project | `log`, `check` |

The [retrieval guide](references/retrieval/retrieval.md) explains filters, paging and snippets with runnable examples.

## Serve pages

To open your project in a browser, install the web dependencies and copy the page template into the project.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

The [Normal template (Chinese guide)](templates/Normal/README.md) installs the browser under `.factbase/web/` and optional assets under `database/`. To enable financial queries, follow the [setup guide](templates/Normal/database/README.md). Initialization only copies files. It does not load demo data, create financial tables or register queries. Follow the [server guide](references/projects/web-server.md) to add the project to `repositories.json` and start the server at `http://127.0.0.1:8000/NAME/` (replace `NAME` with your registry key). Only serve projects you trust. Startup imports each registered web app.

The home page and each node’s page open a star map. It groups the central node’s immediate neighbors by type.

![Star map with related nodes grouped by type around the central node.](docs/images/factbase/graph.png)

*This demo uses the Normal template to show the fictional company Alder Optics and its connections.*

Click a node to read its fields and body, with its references shown as source cards in an annotations panel and its body mentions listed with its relations. Double-click a node to center it. Use ＋ and − to expand and collapse its direct relations in place. Clicking an edge names its subject, predicate and object and lists the relation records behind it with their references, and the type view displays fields, supertypes and direct instances with inheritance indicated.

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="The original founding date in alder_founding#1 and the passage it quotes from founding#1."></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Synthetic quarterly revenue and profit for Alder Optics in millions of US dollars."></a>
</p>

*The left panel shows the founding date before correction (`2019-04-11`) and its source (`founding#1`). On the right, a dynamic node runs a read-only query for four quarters of synthetic revenue and profit figures.*

Each node has its own address, the project-relative path of its file or `@ID` for a node without one, so the page reloads on the same node and Back and Forward return to earlier views. Search, keyboard navigation and a light and dark theme are provided by the template.

## Keep a project

Back up the project files **together with `.factbase/facts.sqlite`**. The files alone cannot restore relationships, structured records or history. [Recovery notes](docs/architecture.md#state-and-identity) explain what to keep. Manage file history with Git yourself. Only `init --git` attempts to initialize a local Git repository.

## Where to go next

**Worked examples**

- [Find a patent and follow its relationships](docs/patent-lookup.md)
- [Trace a corrected financial figure](docs/financial-research-case-study.md), then the [public filing walkthrough](references/modeling/research-workflow.md)
- [Revisit a release decision](docs/release-decision.md) with live test results

**Handbooks**

- [Markdown entries and front matter](references/entities/markdown-entities.md), and [search, filters and paging](references/retrieval/retrieval.md)
- [References and integrity checks](references/modeling/provenance-and-integrity.md), with a shorter [source guide](docs/source-evidence-guide.md)
- [Measurement types (Chinese)](references/modeling/observation-types.md) and [CLI guide (Chinese)](docs/cli-guide_CN.md)

**Templates**

- [Normal template (Chinese guide)](templates/Normal/README.md), [tech company ontology (Chinese guide)](templates/tech-company/README.md) and the [measurement types it builds on (Chinese)](templates/basic-project/types/README.md)

**Comparisons and design**

- [Where Factbase fits](docs/product-overview.md), [how it compares with graph databases and wikis](docs/ontology-comparisons.md), and the [architecture](docs/architecture.md) behind it

**For agents and scripts**

- [Agent workflow (Chinese)](SKILL.md) and the [Python SDK](references/sdk/README.md) with its [operation reference](references/sdk/api-reference.md)

## Development

Contribute through [issues](https://github.com/cp7553479/factbase/issues) and [pull requests](https://github.com/cp7553479/factbase/pulls). The [contribution guide](CONTRIBUTING.md) states what a bug report, a documentation issue and a feature request must include.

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
