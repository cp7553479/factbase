# Factbase

Factbase is a local knowledge management system for researchers and AI agents. It lets you link a claim to a specific passage in a source document. When the document changes, the pinned reference still points to the version you used.

Use the CLI or Python API to define types, register sources and query the graph. With [Normal](templates/Normal/README.md), you can explore the graph in a browser.

[Install](#install) · [Ask an AI assistant](#ask-an-ai-assistant-to-check-a-source) · [Example prompts](#everyday-commands) · [Quick start](#quick-start) · [Work with your own files](#work-with-your-own-files) · [Documentation](docs/README.md) · [中文](README_CN.md)

![A highlighted passage in a source document leads to a record linked to other entries.](docs/images/factbase/overview.png)

## Core features

- **Search Markdown in place.** Text matches include a snippet and line number so you can check the surrounding passage in the original file.
- **Trace a claim to its source.** SQLite preserves separate histories for claims and sources. Follow a reference from an earlier claim to the cited revision and any recorded location and quotation.
- **Model research data.** Define classes and properties with RDF and OWL terms. Factbase checks writes against field definitions and SHACL constraints.
- **Explore relationships.** Follow directed edges across several nodes or find a shortest path between two records.
- **Run live queries.** Reading a Python entry can run a query defined by the project, such as fetching the latest report from an external database.

## Install

Use Git, Bash or Zsh, and Python 3.11 or later. Substitute `python3` for `python3.11` if `python3 --version` meets that requirement. With an existing checkout, start at its root and skip the first two lines. For PDF text search, install `'./fb-cli[pdf]'` in place of `'./fb-cli'`.

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

Keep this shell open for the examples. `FB_ROOT` locates the checkout and its templates. `PYTHON` and `FB` point to the interpreter and CLI in the virtual environment.

## Quick start

Run the examples in order through [Serve pages](#serve-pages) in one temporary project, `$PROJECT`. They use records for a fictional company, Alder Optics. **`>` overwrites files and the system may clear the temporary directory.** Keep [your own files](#work-with-your-own-files) in a separate, permanent project.

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
```

### Register and search a note

Save the company profile as Markdown and register it in place. Plain notes need no type declaration.

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
```

`[founding#1]` identifies the first revision of `founding`. Search the body by company name, then read the note by ID.

```sh
"$FB" find 'Alder Optics' --field body
"$FB" read founding
```

Both the search `snippet` and the note contain `11 April 2019`.

### Cite a source

Store the founding date in the `value` of a claim called `alder_founding`. Use `--dcterms-references` to cite `founding#1` and quote the first line of its body.

```sh
"$FB" write '{"value":{"date":"2019-04-11"}}' \
  --id alder_founding --rdfs-label 'Alder Optics founding date' --rdf-type claim \
  --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019."}}]'
```

`claim` is a type name chosen for this example. Factbase creates it on first use with no required fields.

### Update the source

Change the date in the profile to April 18 and register it again. Registration captures the file at that point. Edits overwritten between registrations are lost.

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
```

Inspect the claim’s reference and the source history, then compare the original and current text.

```sh
"$FB" references alder_founding
"$FB" log founding
"$FB" read '@founding#1'
"$FB" read founding
```

`references` still points to `founding#1`. The log lists both revisions, though only the latest text remains in `founding.md`.

```text
founding · entity [founding#1]
Alder Optics was founded on 11 April 2019.

founding · entity [founding#2]
Alder Optics was founded on 18 April 2019.
```

### Update the claim

To adopt the correction, update the date and citation together. `--expected 1` checks the current revision of the **claim**. A concurrent change to the claim causes a write conflict.

```sh
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 \
  --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019."}}]'
"$FB" read '@alder_founding#1' --field date
"$FB" read alder_founding --field date
```

This write preserves the label and type and replaces the entire `value` and reference list. Revision 1 still shows `2019-04-11`. The current revision shows `2019-04-18`.

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

### Recover the original citation

Claim and source revisions are numbered independently. Select the claim with `--rev 1`, then read the source using the ID and revision returned by `references`.

```sh
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

`founding#1` still says April 11. A citation added later cannot establish which source the author consulted at the time. Researchers still need to assess whether the passage supports the claim.

## Link the claim to the company

Stay in the temporary project. If `PROJECT` is unset in a new shell, restore the variables from [Install](#install) in the checkout and repeat the quick start first.

| Link | What it records | Query |
| --- | --- | --- |
| Inline mention `[[cite:founding]]` | A link in the body with no revision specified | `cite` |
| Whole-node reference `dcterms:references` | A fixed source revision with an optional location and quotation | `references` |
| Directed edge written with `add` | A current relationship between two live nodes | `triples` |

Neither a mention nor a pinned reference creates a graph edge. Register the company before connecting the claim to it. The predicate `describes` needs no prior declaration here.

```sh
printf '%s\n' '# Alder Optics' > alder.md
"$FB" register alder.md
"$FB" add alder_founding describes alder
"$FB" triples --subject alder_founding
```

The query returns `alder_founding → describes → alder` in `items`.

## Record a reported value

Copy the [measurement examples](references/modeling/observation-types.md) into your project and register the numeric type to require consistent fields across quarterly revenue records.

```sh
mkdir -p types
cp -n "$FB_ROOT/references/modeling/Observation.md" "$FB_ROOT/references/modeling/MoneyObservation.md" types/
"$FB" register types/Observation.md
```

[Observation.md](references/modeling/Observation.md) declares `numeric_observation` as an `owl:Class` with five required fields — subject, metric, period, value and unit. A reminder about a missing `types/README.md` does not affect registration.

```sh
printf '%s\n' 'Alder Optics reported revenue of 42.0 million USD for Q2 2027.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' \
  --id alder_q2_revenue --rdf-type numeric_observation \
  --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" read alder_q2_revenue --field value
```

The decimal string `"42.0"` preserves the trailing zero. Factbase performs no unit or currency conversions. To require a currency, register [MoneyObservation.md](references/modeling/MoneyObservation.md) next. Its `money_observation` type inherits all five fields and adds `currency`.

## Reported values and dynamic values

A live read of a [Python entry](references/entities/python-entities.md) calls `get(context, params)`. The result is as current as the underlying data source. Historical reads never run the query. Use `"$FB" --safe read ID --raw` to inspect the registration without loading project extensions or executing the query.

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="The original founding date in alder_founding#1 and the passage it quotes from founding#1."></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Four quarters of synthetic revenue and profit for Alder Optics in millions of US dollars."></a>
</p>

*The left panel shows a passage retrieved by revision. The right panel shows synthetic financial data from a live query.*

Factbase does not archive query results automatically. To cite a result, save it with the query time, source and scope, then register and cite that copy. Record reported totals separately from sums calculated from individual items.

```mermaid
flowchart LR
    A["Register the source"]:::source --> B["Record the claim and cite<br/>the source revision"]:::record
    B --> C["Weigh the evidence and<br/>draw a conclusion"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

## Serve pages

Install the web dependencies and apply the `Normal` template in the [quick start](#quick-start) project. **Serve only trusted projects.** `serve` imports every web app in the registry with your permissions and rejects `--safe`.

```sh
cd "$PROJECT"
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

This temporary registry mounts only the example project and leaves `$FB_ROOT/fb-cli/repositories.json` untouched. The key `library` sets the URL prefix `/library/`.

```sh
REGISTRY=$(mktemp)
"$PYTHON" -c 'import json, pathlib; print(json.dumps({"library": str(pathlib.Path.cwd())}))' > "$REGISTRY"
"$FB" serve --registry "$REGISTRY"
```

Open the [original claim](http://127.0.0.1:8000/library/@alder_founding?rev=1), expand its annotations and click **查看引用记录** (View referenced record). The source page `founding.md?rev=1` shows `11 April 2019`. **Historical pages show the selected revision’s fields and body alongside the current graph.**

On the [star map](http://127.0.0.1:8000/library/), click a node for details, double-click to center it and use ＋ and − to expand or collapse its neighbors.

![The star map groups nodes connected to Alder Optics by type.](docs/images/factbase/graph.png)

*This map shows a larger fictional project. The template includes the web app and optional [financial database files](templates/Normal/database/README.md) without the illustrated data.*

Press Ctrl+C to stop the server. If the port is busy, append `--port 8001` to the launch command and change the URL accordingly. See the [server guide](references/projects/web-server.md) to host several projects.

## Work with your own files

[Back up an existing project](#keep-a-project), including the hidden `.factbase/` directory. For a new project, copy notes into a permanent directory outside the checkout. Keep the originals because `delete` can remove a registered Markdown file.

**Project code runs with your permissions.** Most commands load `.factbase/app.py`, including top-level `--help` and `schema`. Browse unfamiliar projects with `"$FB" --safe ls`. Safe mode skips extensions and blocks live Python execution. It still allows writes.

The examples use `notes/` as a subdirectory of the project. Replace it with the path to your own notes.

1. Work from the project root or pass `--project DIR` before the command. Choosing the wrong directory can create an empty project. Run `"$FB" init` for a new project.
2. On first registration, `--id` and the front matter `id` must agree if both are present. Omit both to use the filename without its extension. Assign distinct IDs to same-named notes first, as in `"$FB" register notes/east/visit.md --id east_visit`.
3. Run `"$FB" register notes --recursive` for Markdown and declared Python files under `notes/`. After edits, run `check` to locate changes and register again. Each path keeps its ID. Unchanged files with the same effective metadata keep their revision. After moving and renaming a file, [register the new path with the original ID](references/entities/markdown-entities.md).

## Ask an AI assistant to check a source

If you already have a project, choose an assistant that can read local files and run terminal commands. [Install the CLI](#install) if needed. Fill in three absolute paths and replace the topic in angle brackets with your question. You don’t need an entry ID.

```text
Read <path to SKILL.md>. Use <path to the factbase executable> to query <project root>.
If .factbase/facts.sqlite is missing there, tell me and stop. Don’t initialize a project.
Set FB_ROOT to the directory containing SKILL.md. Put --project with the project root and --safe before each subcommand.
Leave files and records unchanged. Search for <the founding date of Alder Optics>.
Check the original text. Give me the answer, entry IDs, source revisions, passage locations and exact quotes.
Tell me if you can’t find supporting evidence.
```

To print the paths, go to the **knowledge base root** in the terminal you used for [installation](#install) and run the following command. In a fresh terminal, first repeat the exports from the checkout root. The assistant may have a separate environment. `--safe` restricts code execution but still allows writes.

```sh
printf 'Skill: %s\nCLI: %s\nProject: %s\n' "$FB_ROOT/SKILL.md" "$FB" "$PWD"
```

If you used the corrected [quick start](#quick-start) project, follow up in the same conversation.

> Why did we originally record 11 April? Put the sentences cited by the first and current revisions of the founding claim side by side. Include both claim and source IDs and revisions, plus line numbers.

`founding#1` says 11 April and `founding#2` says 18 April. The two passages establish that the wording changed. They leave the reason for the correction open.

## Everyday commands

Use each example independently. Carry over only the three paths and replace the text in angle brackets. The read-only request above grants no permission to write or run project code. Authorize those actions explicitly when needed.

### Set up a project and register sources

**`init`** sets up project storage. Choose a directory outside the checkout. A template adds missing files only. Register the declarations you need separately.

> Create a financial research project in `<new directory>` using Normal. List the files it added and the declarations I’ll need to register. Leave the data empty.

**`schema`** describes operations, parameters and the project ontology. Load extensions to inspect their commands only if you trust the project code.

> Which classes and properties can I use to describe revenue here? List their identifiers and definitions and tell me how to query them. Keep proposed additions separate.

**`register`** registers Markdown and declared Python files in place. It can process a directory recursively without running the Python queries.

> Register the existing quarterly reports under `<project-relative directory path>`, including subdirectories. List each path, ID and revision. Flag any unresolved body mentions.

### Find a passage

**`ls`** browses registered directories. Each summary comes from the `README.md` registered directly in that directory.

> Show me the top two levels of this project with any directory summaries. Where should I start looking for quarterly revenue?

**`resolve`** matches a name or alias exactly. More than one entry can match.

> Which entries have “Alder Optics founding date” as a name or alias? List all matching IDs and revisions.

**`find`** searches by phrase or filters by field, path or property. `--rdf-type` matches an exact type and excludes subtypes. Use snippets to locate passages.

> Search the body text for “Alder Optics”. Go through every results page and group snippets and line numbers by file. Only flag material as unindexed if the search explicitly reports it that way.

**`read`** retrieves fields or passages by ID or path, optionally at a particular revision or point in time. It can also show the type definition and parent types pinned to that revision.

The revenue examples use revenue.md from [Record a reported value](#record-a-reported-value).

> Quote the revenue sentence in revenue.md. List the quarter, amount and unit separately. Keep the original decimal places.

For live data, review the [Python entry](references/entities/python-entities.md) and project extensions first. Omit `--safe` for a live read only when you trust the code and authorize execution. A historical revision cannot reproduce past external data.

> Run the query I reviewed, `<registered revenue query ID>`, for Alder Optics in Q2 2027. Compare the sum of the line items with the disclosure in revenue.md. Include the query time, available record keys, units and any differences in scope. If access is missing, stop without signing in.

### Check sources and revisions

**`cite`** lists `[[cite:ID]]` mentions in a Markdown revision or finds entries that mention an ID. A mention leaves the target revision open.

> List the IDs mentioned in the body of revision 1 of `<registered quarterly brief ID>`. Flag unresolved mentions. Which notes mention the brief in their current text?

**`references`** follows pinned whole-node references in either direction. Omitting the source revision when writing a reference pins the revision current at write time.

> Which revision of the disclosure did alder_q2_revenue cite? Quote the sentence from that revision. Distinguish the location recorded in the reference from any location you found today.

**`log`** lists node revisions, including deletions. Read individual revisions to compare their contents. Historical reads exclude the current graph.

> When did the founding date change in the company profile (founding) and in the research record (alder_founding)? Show each revision time and the dates before and after the change.

### Record and correct a figure

**`write`** creates records or Markdown entries and updates them against an expected revision. A supplied value or reference list replaces that component in full. For a single text edit, give the exact phrase that occurs once and its replacement.

> Extract revenue from `<path to a newly registered quarterly report>`. If a record already covers the same company, quarter and accounting basis, give me its ID. Otherwise use the registered numeric_observation type to record the company, metric, period, amount and unit. Pin the source revision and quote the sentence.

> Check `<revenue observation ID>` against `<registered correction notice ID>`. Update only if the company, metric, period and accounting basis all match. Cite the notice and keep other fields and valid citations. Write against the revision you just read and show me the changes. On conflict, reread and report the differences without overwriting anything.

### Connect records and follow relationships

These examples use the [claim and company](#link-the-claim-to-the-company). Neither a body mention nor a pinned reference creates an authored edge.

**`add`** records a directed edge between two live nodes. Adding it again creates no duplicate. See [project files and ontology](#project-files-and-ontology) for custom predicates and write constraints.

> Check which company the founding claim describes. If it’s Alder Optics, link alder_founding to alder with describes. Tell me whether you added the edge or found it already there.

> I want reportsRevenue to point from a company to a revenue observation. Draft the predicate and a SHACL constraint that would reject an ordinary note as the target. List any missing types and leave the project unchanged.

**`triples`** queries current authored edges by direction. `--distinct` lists unique IDs in one position. `--semantic` distinguishes explicit statements from inferences.

> Which claims have an explicit describes edge pointing to alder today? List each claim ID once and show the direction of each edge.

**`trace`** explores a bounded neighborhood from one node. It can also follow derived links such as references.

> Start at alder and go two hops in either direction. Group claims and sources by hop count. Separate authored edges from citations and flag any truncation.

**`path`** finds one shortest route between two nodes. A truncated search can miss a connection.

> How can I get from alder to founding? Allow travel in either direction. Draw one shortest route with each arrow pointing in its original direction. If you can’t find a route, tell me how far the search got.

### Check a project

**`check`** audits file changes, references, relationships and constraints. Assessing a claim still requires reading the evidence.

> Check this project for changed files, reference problems and constraint violations. Group the affected paths or IDs by issue and suggest fixes. Leave everything as is.

### Remove relations and delete entries

**`remove`** removes matching authored edges and leaves nodes, mentions and pinned references intact. Each omitted position is a wildcard. **Omitting all filters clears every authored edge.**

Use the disposable project from [Link the claim to the company](#link-the-claim-to-the-company).

> Look up the describes edge from alder_founding to alder. Show me the matches and count. Don’t remove anything.

After confirming the match, follow up.

> In `<absolute path to practice project>` only, remove alder_founding → describes → alder. Specify all three parts. Tell me how many edges you removed.

**`delete`** requires clearing incoming and outgoing edges first. Supply the current revision. Deletion appends a revision and preserves history. **It also deletes the managed Markdown file itself** if unchanged since registration. A changed file blocks deletion.

In a fresh disposable project, create and register a practice file called `scratch.md` with dummy text to get `scratch#1`.

> What would deleting scratch affect? List its revision, file path, incoming and outgoing edges and records that cite it. Leave everything intact.

After checking the file and revision, follow up.

> In `<absolute path to practice project>` only, delete scratch and its practice file scratch.md if they’re still bound together at revision 1. Require revision 1 and stop if there are incident edges or file changes. Report the deletion revision.

### View a project in the browser

**`serve`** is a separate CLI entry point. It loads page code from every project in `fb-cli/repositories.json` by default. You can use a temporary registry as in [Serve pages](#serve-pages). It accepts neither `--project` nor `--safe`.

> Use a temporary registry to serve only this project, which I’ve reviewed. Call it library. Start the service locally, give me links to the graph and revision 1 of alder_founding, and tell me how to stop it.

## Project maintenance

<a name="keep-a-project"></a>

### Backups and migration

**Back up project files and `.factbase/facts.sqlite` together.** Registering the files again cannot recover structured records, revision history or relationships. Manage Git separately. Only `init --git` attempts to initialize a repository, and Factbase never commits changes.

Factbase rejects unsupported database schemas. For schemas 8 and 9, use the [migration script](references/sdk/references.md#迁移旧版项目) to create a project in a new directory. See [storage and recovery](docs/architecture.md#state-and-identity).

### Project files and ontology

Declare properties in `ontology.ttl` at the project root. RDFS domain and range support class inference for the two ends of a relationship. To reject invalid edges on write, put [SHACL constraints](references/sdk/vocabulary.md#validate-a-transaction) in `shapes.ttl` alongside it.

![Project files, internal SQLite storage and query interfaces.](docs/images/factbase/architecture.en.svg)

## Where to go next

- **Examples** · [Patent lookup](docs/patent-lookup.md) · [Corrected financial figures](docs/financial-research-case-study.md) · [Public filings](references/modeling/research-workflow.md) · [Release decisions](docs/release-decision.md)
- **Guides** · [CLI (Chinese)](docs/cli-guide_CN.md) · [Markdown front matter](references/entities/markdown-entities.md) · [Search and paging](references/retrieval/retrieval.md) · [Source evidence](docs/source-evidence-guide.md) · [Reference integrity](references/modeling/provenance-and-integrity.md) · [Measurement types (Chinese)](references/modeling/observation-types.md)
- **Time** · [Query time roles](templates/Time/temporal/README.md) by instant or interval and combine publication cutoffs with local history.
- **Template** · [Normal](templates/Normal/README.md) is for financial research on companies. `init --template Normal` copies missing files. Register declarations separately.
- **Design** · [Product overview](docs/product-overview.md) · [Factbase, wikis, Wikibase, Neo4j and RDF systems](docs/ontology-comparisons.md) · [Architecture](docs/architecture.md)
- **Automation** · [Agent workflow (Chinese)](SKILL.md) · [Python SDK](references/sdk/README.md) · [Operation reference](references/sdk/api-reference.md)

## Development

Follow the [contribution guide](CONTRIBUTING.md) for [issues](https://github.com/cp7553479/factbase/issues) and [pull requests](https://github.com/cp7553479/factbase/pulls). Work on a branch, follow the [engineering rules](AGENTS.md) and update affected examples and docs. Keep the operation reference in sync with the public schema.

Run the tests and style checks in the environment from [Install](#install).

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

Open the PR against `cp7553479/factbase:main` and include a summary of the change and the results of the checks.

## License

Factbase is licensed under the [Apache License, Version 2.0](LICENSE.md).
