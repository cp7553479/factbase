# Record a filing and inspect its evidence

Follow [Install](../../README.md#install) to set `FB` and `FB_ROOT`, then run these blocks in the same shell. This exercise uses an Apple filing as the source for a company profile and a net sales observation. The commands record a URL and its locators without fetching it. Review the source and its scope yourself before using the data in a real project.

## Start

```sh
D=$(mktemp -d)
"$FB" --project "$D" init --template basic-project
cat "$D/types/Observation.md" "$D/types/MoneyObservation.md"
"$FB" --project "$D" register types/Observation.md --expected 0
"$FB" --project "$D" register types/MoneyObservation.md --expected 0
"$FB" --project "$D" find apple --json
```

`init --template basic-project` prepares storage and copies missing [Markdown files](../../templates/basic-project/types/README.md). Only the two explicit registrations supply the type definitions. The first `find` shows what the project already holds. Use `init --template research-project` to include the [database examples](../entities/database-examples.md) and [pages](../projects/web-server.md#templates). You can also start from an [exported template](../projects/template-export.md).

## Write from material

Files, pasted text, images, and pages the Agent opens are all material. Take one statement at a time, settle its identity, and write it with the place it came from.

1. Register the company from a local Markdown file. The YAML header supplies the name and aliases.

```sh
mkdir -p "$D/entities"
printf '%s\n' '---
name: Apple Inc.
description: Consumer electronics company; fiscal year ends in late September
keywords: [consumer electronics, iPhone, fiscal year]
aliases: [AAPL]
---
# Apple Inc.

Apple Inc. designs, manufactures and markets smartphones, personal computers, tablets, wearables and accessories, and sells a variety of related services.' > "$D/entities/apple.md"
"$FB" --project "$D" register entities/apple.md
```

2. Record separate locators for the company description and the net sales line.

```sh
"$FB" --project "$D" cite "https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm" --locator '{"document": "apple", "quote": "Apple Inc. designs, manufactures and markets smartphones"}' --id apple_10k_fy2024
"$FB" --project "$D" cite "https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm" --locator '{"section":"Consolidated Statements of Operations","row":"Total net sales","period":"FY2024"}' --id sales_source
```

3. Record the reporting period, currency and scale. The original value is in millions of US dollars (`百万美元`). Pin the citation revision returned above.

```sh
"$FB" --project "$D" put "Apple net sales FY2024" money_observation '{"value":{"subject":"apple","metric":"net_sales","value":"391035","period":"FY2024 ended 2024-09-28","currency":"USD","unit":"百万美元"}}' --id apple_net_sales_fy2024 --evidence '[{"id":"sales_source","rev":1}]'
```

4. Connect the profile and the observation to their respective evidence records.

```sh
"$FB" --project "$D" add apple_10k_fy2024 supports apple
"$FB" --project "$D" add sales_source supports apple_net_sales_fy2024
"$FB" --project "$D" add apple reports apple_net_sales_fy2024
"$FB" --project "$D" triples --subject apple_10k_fy2024 --predicate supports --object apple --json
"$FB" --project "$D" subjects --predicate supports --object apple
```

For a live database query, use the separate [Python entity exercise](../entities/python-entities.md) or [one entity per metric](../entities/database-examples.md#one-entity-per-metric). Keep the filing observation pinned to its source.

## Read back and continue

```sh
"$FB" --project "$D" check
"$FB" --project "$D" find apple --json
"$FB" --project "$D" ls /files/entities --json
"$FB" --project "$D" read apple --expand --json
"$FB" --project "$D" read '@apple_net_sales_fy2024#1' --field value --json
"$FB" --project "$D" read '@apple_net_sales_fy2024#1' --trace --json
"$FB" --project "$D" log apple_net_sales_fy2024
"$FB" --project "$D" log apple
```

`check` audits integrity, references, citations and file drift. Use `ls` to browse files and `find` to locate nodes. `read --expand` includes direct neighbors. `read --trace` adds pinned evidence. The excerpt contains `391035`. The URL citation remains `verified=false`. To correct a record, use `put` with its ID, current `--expected` revision, complete fields and supporting evidence.

## What stays out

Gaps, to-do lists, coverage tables, open questions, and unsourced conclusions belong in the report or the project's own notes, not in Factbase. See [what is worth writing](knowledge-methodology.md) for source and modeling decisions.
