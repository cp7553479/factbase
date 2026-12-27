# Factbase

Factbase is a local knowledge base for researchers and AI assistants. When you record a claim, cite the passage and the version you used so you can recover the exact wording even after the source changes.

Suppose you write in a report that Alder Optics was founded on April 11, 2019, citing the company profile. The company later corrects the date to April 18. **What did the profile say at the time? Should you amend the report?**

- **First time using Factbase?** [Install Factbase](#install) and follow the [quick start](#quick-start) to search a plain Markdown note and recover its earlier wording. You can start without defining any types.
- **Already have a project or a folder of notes?** [Work with your own files](#work-with-your-own-files) or [explore connections in a browser](#serve-pages).
- **Working with an AI assistant?** [Give it a source to check](#ask-an-ai-assistant-to-check-a-source).

[中文指南](README_CN.md) · [Documentation](docs/README.md) · [Python SDK](references/sdk/README.md) · [API reference](references/sdk/api-reference.md)

![A highlighted passage in a source document leads to a record linked to other entries.](docs/images/factbase/overview.png)

## Install

You’ll need Git, a shell such as Bash or Zsh and Python 3.11 or later. Run `python3 --version`. If it reports 3.11 or later, you can use `python3` in place of `python3.11` below. If you already have a checkout, start in its root and skip the first two lines.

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

Run the blocks in order in the same terminal. The system may clear the temporary directory `$PROJECT`, so use it only for this exercise. The `>` operator overwrites an existing file of the same name. For lasting storage, see [Work with your own files](#work-with-your-own-files).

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

### Cite the source as you write

Suppose you’re drafting a report. You’ll save one claim from it here, leaving the full report in your own files. A Markdown mention such as `[[cite:founding]]` appears in `cite` results but doesn’t pin a version. Use `--dcterms-references` to record the source revision, line and quotation for the claim.

```sh
"$FB" write '{"value":{"date":"2019-04-11"}}' \
  --id alder_founding --rdfs-label 'Alder Optics founding date' --rdf-type claim \
  --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019."}}]'
```

The claim has ID `alder_founding` and stores the date in `value`. We chose the type name `claim` for this example. Factbase creates it implicitly on first use, with no required fields.

### Keep the earlier wording

The company now gives April 18 as its founding date. Factbase doesn’t watch your editor, so register the file again after making the correction.

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
```

Which version does the claim still cite? Check its reference, then compare the original text with the current wording.

```sh
"$FB" references alder_founding
"$FB" log founding
"$FB" read '@founding#1'
"$FB" read founding
```

The reference still points to `founding`, revision 1, with the quotation from line 1. The log lists both source revisions. The last two commands print the following text.

```text
founding · entity [founding#1]
Alder Optics was founded on 11 April 2019.

founding · entity [founding#2]
Alder Optics was founded on 18 April 2019.
```

Only the April 18 wording remains on disk in `founding.md`. SQLite keeps both registered versions. Edits made and discarded between registrations never enter the history.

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

### Recover the original citation

The claim and the source have independent revision histories. Their numbers happen to match here. Select revision 1 of the **claim** with `--rev 1`, then use the source ID and revision returned by that lookup.

```sh
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

The old citation still leads to `founding#1` and April 11. A citation added today cannot establish which source the author used at the time.

Run the company, revenue and web examples in the same temporary directory you used for the quick start. Keep them out of your own notes directory. If you’ve opened a new terminal and `PROJECT` is unset, restore the environment variables from Install and repeat the quick start first.

## Link the claim to the company

Register the company, then link the claim to it. Both nodes must exist, but you can choose a name like `describes` without declaring it first. A pinned citation doesn’t create this link.

```sh
printf '%s\n' '# Alder Optics' > alder.md
"$FB" register alder.md
"$FB" add alder_founding describes alder
"$FB" triples --subject alder_founding
```

The query returns `alder_founding → describes → alder` in `items`.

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

Complete the [quick start](#quick-start), then use the same terminal to open the example with the `Normal` template. Serve only trusted projects. `serve` imports every registered web app with your permissions and doesn’t accept `--safe`.

```sh
cd "$PROJECT"
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

Running `init` again fills in only missing files. Use a temporary registry to leave your existing `repositories.json` untouched. The key `library` sets the URL path to `/library/`.

```sh
REGISTRY=$(mktemp)
"$PYTHON" -c 'import json, pathlib; print(json.dumps({"library": str(pathlib.Path.cwd())}))' > "$REGISTRY"
"$FB" serve --registry "$REGISTRY"
```

Open the [star map](http://127.0.0.1:8000/library/) or go straight to the [original claim](http://127.0.0.1:8000/library/@alder_founding?rev=1). Expand the annotations and click **查看引用记录** (View referenced record). The source page `founding.md?rev=1` shows `11 April 2019`. Historical pages show the earlier fields and body alongside the current graph.

Click a node for details, double-click to center it and use ＋ and − to expand or collapse neighbors. Press Ctrl+C to stop the server. If the port is busy, append `--port 8001` to the launch command and use 8001 in the URL.

![Star map with related nodes grouped by type around Alder Optics.](docs/images/factbase/graph.png)

*This larger fictional project illustrates the star map. The template copies the web app and optional [financial database files](templates/Normal/database/README.md) without loading demo data. See the [server guide](references/projects/web-server.md) for multi-project setup.*

## Work with your own files

For an existing knowledge base, [back up the whole project](#keep-a-project), including the hidden `.factbase/` directory. For a new collection, choose a permanent directory outside the checkout and copy your notes there. The `notes/` subdirectory is just an example. Keep the originals because `delete` can remove a registered Markdown file.

**Project code runs with your permissions.** Most commands load `.factbase/app.py`, including top-level `--help` and `schema`. To browse an unfamiliar project, use `"$FB" --safe ls`. Safe mode skips extensions and blocks live Python entries. It still permits writes.

Work from the project root or pass `--project DIR` before the command. The wrong directory can leave you with an empty project. In a new directory, run `"$FB" init`.

On first registration, `--id` and the note’s front matter `id` take precedence over the filename and must agree if both are present. Without either, the ID defaults to the filename without its extension. Give same-named notes distinct IDs first, for example `"$FB" register notes/east/visit.md --id east_visit`.

Run `"$FB" register notes --recursive` to register notes and declared Python entries. After edits, use `check` to spot changes and repeat the command. Each registered path keeps its ID. Unchanged files with the same effective metadata keep their revision. If you move and rename a note, [register the new path](references/entities/markdown-entities.md) with the original ID.

## Ask an AI assistant to check a source

For the example, finish the [quick start](#quick-start) through the correction of `alder_founding`. For your own research, go to the project root and substitute your claim ID and revision number in the request below.

From the project root, print the absolute paths to the project and CLI and give them to an assistant with local access. In a fresh terminal, first rerun the `export FB=...` line from [Install](#install) in the Factbase checkout, then return to the project root.

```sh
printf 'PROJECT=%s\nFB=%s\n' "$PWD" "$FB"
```

> Use the CLI at FB to inspect PROJECT without changing anything. Pass the project path with `--project` and use `--safe` before each command. Use `references` and `read` to check revision 1 and the current revision of `alder_founding`. For each, give the claim and source IDs, both revision numbers, the passage location and the exact quotation. Flag missing evidence and leave it missing.

See the [agent workflow (Chinese)](SKILL.md) and [Python SDK](references/sdk/README.md).

## Keep a project

**Back up the project files together with Factbase’s internal database, `.factbase/facts.sqlite`.** Registering files again cannot restore structured records, history or relations. Manage Git yourself if you use it. Only `init --git` attempts to initialize a repository, and Factbase never commits for you.

Factbase rejects unsupported database schemas. Use the [migration script](references/sdk/references.md#迁移旧版项目) for schemas 8 and 9 to convert into a new directory. See [recovery notes](docs/architecture.md#state-and-identity).

### Project files and ontology

If you need shared definitions for relations, declare properties in `ontology.ttl` at the project root. Domain and range let Factbase infer which classes the endpoints belong to. To reject invalid connections on write, put [SHACL constraints](references/sdk/vocabulary.md) in `shapes.ttl` alongside it.

![How project files, internal SQLite storage and query interfaces fit together.](docs/images/factbase/architecture.en.svg)

### Remove relations and delete entries

- Relations have no history. To remove only the example link, use `remove --subject alder_founding --predicate describes --object alder`. **Unfiltered `remove` clears every explicit relation in the project.** Nodes, body mentions and pinned references remain.
- Before `delete ID --expected REV`, remove incoming and outgoing relations. Deletion records a revision and removes the registered Markdown file itself if unchanged. A modified file blocks deletion.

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
