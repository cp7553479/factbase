# Research workflow

A request such as `research Apple` names a subject, not a schema. Start from the material at hand, write what it supports, and let the knowledge base grow one supported statement at a time. The example below builds a small project for Apple from a filing excerpt and an internal database; substitute the subject's own sources.

## Start

```sh
FB=/path/to/factbase/bin/factbase
D=/path/to/research/apple
$FB --project "$D" init
$FB --project "$D" search apple --json
```

`init` creates the project directory and its `.factbase/` storage. The first search shows what the project already holds. When a template fits the task, start from it instead: copy the [reference template](database-examples.md) or an [exported one](template-export.md) and fill it in.

## Write from material

Files, pasted text, images, and pages the Agent opens are all material. Take one statement at a time, settle its identity, and write it with the place it came from.

1. Write an entity as Markdown when the source supports a description. Metadata goes in the YAML header:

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
$FB --project "$D" register entities/apple.md
```

2. Record the evidence with a locator a reader can open:

```sh
$FB --project "$D" cite "https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019324000123/aapl-20240928.htm" --locator '{"document": "apple", "quote": "Apple Inc. designs, manufactures and markets smartphones"}' --id apple_10k_fy2024
```

3. Write an exact number as an observation, with its period and unit:

```sh
$FB --project "$D" observe "Apple net sales FY2024" apple net_sales 391035 '{"type": "interval", "start": "2023-10-01", "end": "2024-09-28"}' USD million --id apple_net_sales_fy2024
```

4. Connect what was written:

```sh
$FB --project "$D" add apple_10k_fy2024 supports apple
$FB --project "$D" subjects --predicate supports --object apple
```

5. Register a Python entity when live database data answers part of the goal. [database-examples](database-examples.md) shows the shared helper behind this file:

```sh
$FB --project "$D" register entities/apple_china_revenue.py
$FB --project "$D" read apple_china_revenue --params '{"year": "FY2024"}' --json
```

## Read back and continue

```sh
$FB --project "$D" check
$FB --project "$D" search apple --json
$FB --project "$D" list /files/entities --json
$FB --project "$D" read apple --expand --depth 1
$FB --project "$D" log apple
```

`check` audits integrity, references, citations, formulas, and file drift. `search` and `list` return candidates with `name`, `url`, and `description` when present; `read` returns the entity and, with `--expand`, its evidence and relations. On the next request start again from `search` and `list`, add only what the new material supports, and revise earlier statements with `update`, which keeps every revision.

## What stays out

Gaps, to-do lists, coverage tables, open questions, and unsourced conclusions belong in the report or the project's own notes, not in Factbase. [knowledge-methodology](knowledge-methodology.md) says what makes a statement worth writing.
