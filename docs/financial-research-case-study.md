# Why did gross profit fall by $500,000 in our memo?

[中文](financial-research-case-study_CN.md) · [All guides](README.md)

On Monday an analyst sent a memo showing $17.50 million in gross profit. On Friday a colleague got $17.00 million from the same folder. The analyst also had a press release about a much larger funding commitment. Which figures went into the memo, and what changed?

Follow [Install](../README.md#install) and run the blocks in order in one shell. All figures and the issuer are fictional. The exercise uses local excerpts so you can reproduce both calculations offline.

## Give the figures a common scale

The extracts use millions of US dollars. Review the [measurement definitions](../references/modeling/observation-types.md) and register the numeric type before the money type that extends it.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir types
cp "$FB_ROOT/references/modeling/Observation.md" "$FB_ROOT/references/modeling/MoneyObservation.md" types/
cat types/Observation.md types/MoneyObservation.md
"$FB" register types/Observation.md --expected 0
"$FB" register types/MoneyObservation.md --expected 0
"$FB" write '{"value":{"scope":"exercise"}}' --rdf-type company --id demo_issuer --rdfs-label 'Example issuer'
```

The project now has two measurement types and a company called `demo_issuer`. The company record needs no reference for this exercise. For each amount we'll keep the exact line that supplied it.

## Set aside the press release

The first excerpt describes a commitment on a particular date. Capture that wording before deciding whether the figure belongs in the calculation.

```sh
printf '%s\n' 'demo_issuer 2023-09-25 commitment USD 123.45 million' > pledge.md
"$FB" register pledge.md
"$FB" write '{"value":{"subject":"demo_issuer","metric":"commitment","period":"2023-09-25","value":"123.45","currency":"USD","unit":"million"}}' \
  --rdf-type money_observation --id demo_commitment --rdfs-label 'Sample commitment' \
  --dcterms-references '[{"id":"pledge","rev":1,"locator":{"field":"body","line":1,"offset":0,"quote":"demo_issuer 2023-09-25 commitment USD 123.45 million"}}]'
```

The record identifies the metric as `commitment` and references line 1 of `pledge` at revision 1. Nothing in that line identifies the amount as sales. Keep it out of revenue.

The same distinction matters with public sources. A [product announcement](https://www.anthropic.com/news/claude-3-family) can document a launch. Estimating sales from it would require separate assumptions. When you record a URL as a source, Factbase stores the address without fetching or checking the page.

## Reconstruct Monday's memo

The analyst used two FY2024 extracts. Give each a reference so a reviewer can inspect either input independently.

```sh
printf '%s\n' 'demo_issuer FY2024 revenue USD 45.00 million' > revenue.md
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 27.50 million' > cost.md
"$FB" register revenue.md
"$FB" register cost.md
"$FB" write '{"value":{"subject":"demo_issuer","metric":"revenue","period":"FY2024","value":"45.00","currency":"USD","unit":"million"}}' \
  --rdf-type money_observation --id demo_revenue --rdfs-label 'Sample revenue' \
  --dcterms-references '[{"id":"revenue","rev":1,"locator":{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 revenue USD 45.00 million"}}]'
"$FB" write '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"27.50","currency":"USD","unit":"million"}}' \
  --rdf-type money_observation --id demo_cost --rdfs-label 'Sample cost of sales' \
  --dcterms-references '[{"id":"cost","rev":1,"locator":{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 27.50 million"}}]'
```

The amounts are stored as decimal strings. The currency and scale are separate fields. Check both before subtracting, since Factbase doesn't convert units.

```sh
"$FB" find --rdf-type money_observation --where '{"subject":"demo_issuer","period":"FY2024"}' --json
"$FB" references '@demo_revenue#1' --json
"$FB" references '@demo_cost#1' --json
```

The filter returns `demo_revenue` and `demo_cost`. `references` returns the quoted lines and source revisions. Monday's calculation was **45.00 − 27.50 = 17.50 million USD**. Keep the input references `@demo_revenue#1` and `@demo_cost#1` with that calculation in the memo.

## Find Friday's correction

Suppose the issuer replaces the cost extract. Update the file and compare it with the copy Monday's analyst saw.

```sh
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 28.00 million' > cost.md
"$FB" register cost.md
"$FB" read cost --json
"$FB" read '@cost#1' --json
```

The latest cost is 28.00 million. The original still reads 27.50 million. Updating the source leaves the recorded observation unchanged until you revise it. After checking the correction, reference the new line and update the observation.

```sh
"$FB" write '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"28.00","currency":"USD","unit":"million"}}' \
  --id demo_cost --expected 1 \
  --dcterms-references '[{"id":"cost","rev":2,"locator":{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 28.00 million"}}]'
"$FB" references demo_cost --json
"$FB" check
```

The second revision of `demo_cost` references source revision 2. The integrity check returns `ok: true`. The analyst still has to decide whether the figures are comparable.

Friday's memo can now explain the difference in one sentence. “FY2024 gross profit fell from $17.50 million to $17.00 million in our calculation because the issuer raised reported cost of sales by $0.50 million, with revenue unchanged.” Cite `@demo_revenue#1` and `@demo_cost#2` alongside it. For an example using a public filing, see the [filing walkthrough](../references/modeling/research-workflow.md).
