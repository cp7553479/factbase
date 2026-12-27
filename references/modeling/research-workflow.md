# Record a filing and inspect its references

Follow [Install](../../README.md#install) to set `FB` and `FB_ROOT`, then run these blocks in the same shell. This exercise uses an Apple filing as the source for a company profile and a net sales observation. The commands record a URL and its locators without fetching it. Review the source and its scope yourself before using the data in a real project.

## Start

```sh
D=$(mktemp -d)
"$FB" --project "$D" init
mkdir "$D/types"
cp "$FB_ROOT/references/modeling/Observation.md" "$FB_ROOT/references/modeling/MoneyObservation.md" "$D/types/"
cat "$D/types/Observation.md" "$D/types/MoneyObservation.md"
"$FB" --project "$D" register types/Observation.md --expected 0
"$FB" --project "$D" register types/MoneyObservation.md --expected 0
"$FB" --project "$D" find apple --json
```

`init` prepares storage. Only the two explicit registrations supply the [type definitions](observation-types.md). The first `find` shows what the project already holds. For [local pages](../projects/web-server.md#templates), run `"$FB" --project "$D" init --template Normal`. See the [database examples](../entities/database-examples.md) for live queries or [export your own template](../projects/template-export.md).

## Write from material

Files, pasted text, images, and pages the Agent opens are all material. Take one statement at a time, settle its identity, and write it with the place it came from.

1. Register the company from a local Markdown file. The YAML header supplies the name and aliases.

```sh
mkdir -p "$D/entities"
printf '%s\n' '---
rdfs:label: Apple Inc.
rdfs:comment: Consumer electronics company; fiscal year ends in late September
keywords: [consumer electronics, iPhone, fiscal year]
aliases: [AAPL]
---
# Apple Inc.

Apple Inc. designs, manufactures and markets smartphones, personal computers, tablets, wearables and accessories, and sells a variety of related services.' > "$D/entities/apple.md"
"$FB" --project "$D" register entities/apple.md
```

2. Write the filing as a source node and pin it on the company profile with a locator. The URL is recorded and never fetched.

```sh
"$FB" --project "$D" write '{"value":{"url":"https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm"}}' --id apple_10k_fy2024 --rdfs-label 'Apple Form 10-K FY2024'
"$FB" --project "$D" write --id apple --expected 1 --dcterms-references '[{"id":"apple_10k_fy2024","rev":1,"locator":{"document": "apple", "quote": "Apple Inc. designs, manufactures and markets smartphones"}}]'
```

3. Record the reporting period, currency and scale. The original value is in millions of US dollars (`百万美元`). The reference locates the net sales line in the filing.

```sh
"$FB" --project "$D" write '{"value":{"subject":"apple","metric":"net_sales","value":"391035","period":"FY2024 ended 2024-09-28","currency":"USD","unit":"百万美元"}}' --rdf-type money_observation --id apple_net_sales_fy2024 --rdfs-label 'Apple net sales FY2024' --dcterms-references '[{"id":"apple_10k_fy2024","rev":1,"locator":{"section":"Consolidated Statements of Operations","row":"Total net sales","period":"FY2024"}}]'
```

4. Connect the profile and the observation, then list what the filing supports.

```sh
"$FB" --project "$D" add apple reports apple_net_sales_fy2024
"$FB" --project "$D" triples --subject apple --predicate reports --json
"$FB" --project "$D" references apple_10k_fy2024 --direction in
```

For a live database query, use the separate [Python entity exercise](../entities/python-entities.md) or [one entity per metric](../entities/database-examples.md#one-entity-per-metric). The profile and the observation each pin `apple_10k_fy2024#1` with their own locator.

## Read back and continue

```sh
"$FB" --project "$D" check
"$FB" --project "$D" find apple --json
"$FB" --project "$D" ls /files/entities --json
"$FB" --project "$D" read apple --view table --json
"$FB" --project "$D" read '@apple_net_sales_fy2024#1' --field value --json
"$FB" --project "$D" references '@apple_net_sales_fy2024#1' --json
"$FB" --project "$D" log apple_net_sales_fy2024
"$FB" --project "$D" log apple
```

`check` audits integrity, references and file drift. Use `ls` to browse files and `find` to locate nodes. `--view table` lists direct neighbors. The excerpt contains `391035`. The URL source is recorded, not fetched. To correct a record, use `write` with its ID, current `--expected` revision and complete fields. Omitted references are kept.

## What stays out

Gaps, to-do lists, coverage tables, open questions, and unsourced conclusions belong in the report or the project's own notes, not in Factbase. See [what is worth writing](knowledge-methodology.md) for source and modeling decisions.
