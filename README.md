# Factbase

Factbase is a local knowledge base for keeping source material alongside the decisions it informed. If you work with interviews, due diligence reports or engineering postmortems, you can cite a specific revision and return to the exact wording you read.

Your report says Alder Optics was founded on April 11, 2019. The company later corrects the date to April 18. **What did the source say when you wrote the report?** Compare the two versions, see which one you cited and decide whether to amend the report.

- **New to the command line?** [Install Factbase](#install) and follow the [quick start](#quick-start) to search a plain Markdown note and recover its earlier wording. You can start without defining any types.
- **Already have a project or a folder of notes?** [Work with your own files](#work-with-your-own-files) or [explore connections in a browser](#serve-pages).
- **Working with an AI assistant?** [Give it a source to check](#ask-an-ai-assistant-to-check-a-source).

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

## Install

Use a POSIX shell such as Bash or Zsh, Git and Python 3.11 or later. Substitute your Python executable for `python3.11` if needed. If you already have a checkout, start in its root and skip the first two lines.

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

Keep this terminal open. `FB` points to the installed command, `FB_ROOT` locates the checkout with the templates and `PYTHON` runs scripts in the same environment. For PDF text search, install `'./fb-cli[pdf]'` in place of `'./fb-cli'`.

## Quick start

Run the blocks in order. They create a temporary project outside the checkout and reuse `$PROJECT` throughout. Before trying this on your own files, read about [project directories and permissions](#work-with-your-own-files).

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
```

### Find a note

Save a sentence about a fictional company in a Markdown file. Registering it leaves the file in place and saves a revision of its text.

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
```

Look for `[founding#1]` in the output. That’s revision 1 of the entry with ID `founding`. Search the body by company name, then use the ID to read the note.

```sh
"$FB" find 'Alder Optics' --field body
"$FB" read founding
```

You should see this sentence in the search result’s `snippet` and again in the note.

> Alder Optics was founded on 11 April 2019.

### Keep the earlier wording

The next command overwrites the example file on disk. Register it again to save the correction. Factbase doesn’t watch your editor.

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
```

List the revisions, then read revision 1 and the current version in turn.

```sh
"$FB" log founding
"$FB" read '@founding#1'
"$FB" read founding
```

```text
founding · entity [founding#1]
Alder Optics was founded on 11 April 2019.

founding · entity [founding#2]
Alder Optics was founded on 18 April 2019.
```

Only the April 18 wording remains on disk in `founding.md`. SQLite keeps both registered versions. Edits made and discarded between registrations never enter the history.

## Work with your own files

Keep your knowledge base outside the Factbase checkout. Run commands from the project root or put `--project DIR` before the command. Choosing the wrong directory can create an empty project. [Back up an existing project](#keep-a-project) before making changes.

**Project code runs with your permissions.** Most commands load `.factbase/app.py`, including top-level `--help` and `schema`. To browse an unfamiliar project, use `"$FB" --safe ls`. Safe mode skips extensions and blocks live Python entries. It still permits writes.

- **A folder of notes.** Create a separate temporary project as above, put copies in its `notes/` folder and run `"$FB" register notes --recursive` from the project root. This also picks up Python files with entity declarations. Work on copies because `delete` can remove the registered Markdown file itself.
- **Edits.** Use `check` to spot files that differ from their registrations. Run `register` after editing. Unchanged files with the same effective metadata keep their revision.
- **Names and IDs.** With no ID specified, `founding.md` took its initial ID from the filename stem. Give same-named notes in different folders distinct `id` values in their [front matter](references/entities/markdown-entities.md). If you move and rename a file, register its new path with the original ID, for example `"$FB" register archive/profile.md --id founding`. The old path won’t redirect.

## Ask an AI assistant to check a source

Give an assistant with local access the project directory and ask it to use the CLI or [Python SDK](references/sdk/README.md). The [agent workflow](SKILL.md) is available in Chinese.

> Check the founding date of Alder Optics. Quote the original and corrected sentences with their revision numbers. Tell me which version the report cites. If there’s no reference, say so. Leave the report unchanged.

The assistant can use `find` to locate the source, `references` to inspect the report and `read` to retrieve a specific revision. Here’s how to leave that evidence for a future reader.

## Trace a claim to its source

![A highlighted passage in a source document leads to a record linked to other entries.](docs/images/factbase/overview.png)

Suppose you’re adding the original report to the quick start project after the company issued its correction. Choose what to record based on the question you want to answer.

| Question | What to record |
| --- | --- |
| Where does the text mention the source? | Write “See the company profile `[[cite:founding]]`” in Markdown. `cite` lists mentions. A mention doesn’t pin a revision. |
| Which version supported the report? | Use `write --dcterms-references` to pin the source revision for the whole record. You can include a line number and quotation. |
| Which company does the claim describe? | Use `add` to link the claim to the company. Neither a mention nor a pinned reference creates this relation. |

### Reference a source from a statement

Put the date from the report in `value`, name the record `alder_founding` and explicitly cite the earlier source, `founding#1`. We chose the type name `claim` for this project. Factbase creates it implicitly on first use, with no required fields.

```sh
cd "$PROJECT"
"$FB" write '{"value":{"date":"2019-04-11"}}' \
  --id alder_founding --rdfs-label 'Alder Optics founding date' --rdf-type claim \
  --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019."}}]'
"$FB" references alder_founding
```

`references` shows revision 1 and the quoted line. A correction to the source leaves the recorded claim and its reference intact.

### Correct a statement

Once you’ve reviewed the correction, you can adopt it by updating both the date and its supporting reference.

```sh
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 \
  --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019."}}]'
"$FB" read '@alder_founding#1' --field date
"$FB" read alder_founding --field date
```

`--expected 1` refers to the **claim’s** current revision. If someone else has changed it, the write fails with a conflict. This write keeps the type and label and replaces the entire `value` and reference list. The reads return `2019-04-11` and `2019-04-18`, respectively.

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

### Link the claim to the company

Notes and structured records both appear as nodes in the graph. Register the company, then link the claim to it. Both endpoints must exist. You can choose a relation name like `describes` without declaring it first.

```sh
printf '%s\n' '# Alder Optics' > alder.md
"$FB" register alder.md
"$FB" add alder_founding describes alder
```

## Record a reported value

To compare quarterly revenue across filings, require the same five fields on each record. The `basic-project` template copies missing files and leaves registration to you.

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
```

The [type file](templates/basic-project/types/Observation.md) declares a class with `rdf:type: owl:Class`. Its header gives the ID to use below, `id: numeric_observation`. A reminder about the directory’s unregistered README doesn’t prevent registration of the type.

```sh
printf '%s\n' 'Alder Optics reported revenue of 42.0 million USD for Q2 2027.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' \
  --id alder_q2_revenue --rdf-type numeric_observation \
  --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" read alder_q2_revenue --field value
```

This fictional observation requires a subject, metric, period, value and unit. The decimal string preserves `"42.0"` as printed. Factbase doesn’t convert units or currencies. To require a currency too, register `types/MoneyObservation.md` next. Its `money_observation` type inherits the five fields and adds `currency`.

If you need shared definitions for relations, declare properties in `ontology.ttl` at the project root. Domain and range let Factbase infer which classes the endpoints belong to. To reject invalid connections on write, put [SHACL constraints](references/sdk/vocabulary.md) in `shapes.ttl` alongside it.

## Reported values and dynamic values

A pinned revision tells you what the filing said. To see what a database returns today, register a [Python entry](references/entities/python-entities.md) in the project. On a live read, your code connects to a source you choose, such as a separate financial database. The result is only as current as that source. Use `"$FB" --safe read ID --raw` to inspect the stored registration without loading extensions or running the query.

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="The original founding date in alder_founding#1 and the passage it quotes from founding#1."></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Four quarters of synthetic revenue and profit for Alder Optics in millions of US dollars."></a>
</p>

*On the left, you can retrieve the quoted passage by revision. The synthetic figures on the right came from a live query. Factbase doesn’t automatically archive query results.*

To cite a query result, save a copy with the time, source and scope, then register and reference it. Keep a company’s reported total separate from a sum you calculate from the line items. You decide whether the evidence supports the conclusion.

```mermaid
flowchart LR
    A["Register the source"]:::source --> B["Record the claim and cite<br/>the source revision"]:::record
    B --> C["Weigh the evidence and<br/>draw a conclusion"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

## Serve pages

Open the quick start project in a browser with the `Normal` template. Serve only trusted projects. The server imports every web app in its registry with your permissions. `serve` doesn’t accept `--safe`.

```sh
cd "$PROJECT"
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

Create a temporary registry that maps just this project to `library`. This leaves your usual `repositories.json` untouched.

```sh
REGISTRY=$(mktemp)
"$PYTHON" -c 'import json, pathlib; print(json.dumps({"library": str(pathlib.Path.cwd())}))' > "$REGISTRY"
"$FB" serve --registry "$REGISTRY"
```

Open [http://127.0.0.1:8000/library/](http://127.0.0.1:8000/library/). Click a node to inspect its fields, body and references. Double-click to center it. Use ＋ and − to expand and collapse neighbors, or click a connection to see its direction. Press Ctrl+C to stop the server. If the port is busy, append `--port 8001` to the launch command and use 8001 in the URL.

![Star map with related nodes grouped by type around Alder Optics.](docs/images/factbase/graph.png)

*This larger fictional project illustrates the star map. The template copies the web app and optional [financial database files](templates/Normal/database/README.md) without loading demo data. See the [server guide](references/projects/web-server.md) for multi-project setup.*

## Keep a project

**Back up the project files together with Factbase’s internal database, `.factbase/facts.sqlite`.** Registering files again cannot restore structured records, history or relations. Manage Git yourself if you use it. Only `init --git` attempts to initialize a repository, and Factbase never commits for you.

![How project files, internal SQLite storage and query interfaces fit together.](docs/images/factbase/architecture.en.svg)

- Relations have no history. To remove only the example link, use `remove --subject alder_founding --predicate describes --object alder`. **Unfiltered `remove` clears every explicit relation in the project.** Nodes, body mentions and pinned references remain.
- Before `delete ID --expected REV`, remove incoming and outgoing relations. Deletion records a revision and removes the registered Markdown file itself if unchanged. A modified file blocks deletion.
- Factbase rejects unsupported database schemas. Use the [migration script](references/sdk/references.md#迁移旧版项目) for schemas 8 and 9 to convert into a new directory. See [recovery notes](docs/architecture.md#state-and-identity).

## Everyday commands

| You want to | Use |
| --- | --- |
| Browse registered files | `ls` |
| Find an item by text, field or filter | `find` |
| Resolve a name or alias to IDs | `resolve` |
| Write a record, a Markdown body or a file reference | `write` |
| Match a relation, or list one end of one | `triples`, with `--distinct` |
| List body mentions or whole-node references | `cite`, `references` |
| Walk several hops, or find a path | `trace`, `path` |
| Read a field or an old revision | `read`, with `@ID#REV` to pin |
| List changes, check the project | `log`, `check` |

`find --rdf-type` matches only the specified type, excluding subtypes. Use `schema` to inspect declarations and `triples --semantic` to distinguish explicit relations from inferred ones.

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

- `basic-project` defines numeric and monetary observations. [`research-project`](templates/research-project/) provides pages for investment decisions and their evidence.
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
