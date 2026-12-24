# Why did gross profit fall by $500,000 in our memo?

[中文](financial-research-case-study_CN.md) · [All guides](README.md)

On Monday an analyst sent a memo showing $17.50 million in gross profit. On Friday a colleague got $17.00 million from the same folder. The analyst also had a press release about a much larger funding commitment. Which figures went into the memo, and what changed?

Follow [Install](../README.md#install) and run the blocks in order in one shell. All figures and the issuer are fictional. The exercise uses local excerpts so you can reproduce both calculations offline.

## Give the figures a common scale

The extracts use millions of US dollars. Inspect the [measurement definitions](../templates/basic-project/types/README.md) that the template copies. Register the numeric type before the money type that extends it.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init --template basic-project
cat types/Observation.md types/MoneyObservation.md
"$FB" register types/Observation.md --expected 0
"$FB" register types/MoneyObservation.md --expected 0
"$FB" put 'Example issuer' company '{"value":{"scope":"exercise"}}' \
  --id demo_issuer
```

The project now has two measurement types and a company called `demo_issuer`. The company record needs no citation for this exercise. For each amount we'll keep the exact line that supplied it.

## Set aside the press release

The first excerpt describes a commitment on a particular date. Capture that wording before deciding whether the figure belongs in the calculation.

```sh
printf '%s\n' 'demo_issuer 2023-09-25 commitment USD 123.45 million' > pledge.md
"$FB" register pledge.md
"$FB" cite '@pledge#1' --id pledge_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer 2023-09-25 commitment USD 123.45 million"}'
"$FB" put 'Sample commitment' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"commitment","period":"2023-09-25","value":"123.45","currency":"USD","unit":"million"}}' \
  --id demo_commitment --evidence '[{"id":"pledge_line","rev":1}]'
```

The record identifies the metric as `commitment` and points to line 1 of `pledge` at revision 1. Nothing in that line identifies the amount as sales. Keep it out of revenue.

The same distinction matters with public sources. A [product announcement](https://www.anthropic.com/news/claude-3-family) can document a launch. Estimating sales from it would require separate assumptions. When you cite a URL, Factbase records the address without fetching or checking the page.

## Reconstruct Monday's memo

The analyst used two FY2024 extracts. Give each a citation so a reviewer can inspect either input independently.

```sh
printf '%s\n' 'demo_issuer FY2024 revenue USD 45.00 million' > revenue.md
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 27.50 million' > cost.md
"$FB" register revenue.md
"$FB" register cost.md
"$FB" cite '@revenue#1' --id revenue_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 revenue USD 45.00 million"}'
"$FB" cite '@cost#1' --id cost_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 27.50 million"}'
"$FB" put 'Sample revenue' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"revenue","period":"FY2024","value":"45.00","currency":"USD","unit":"million"}}' \
  --id demo_revenue --evidence '[{"id":"revenue_line","rev":1}]'
"$FB" put 'Sample cost of sales' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"27.50","currency":"USD","unit":"million"}}' \
  --id demo_cost --evidence '[{"id":"cost_line","rev":1}]'
```

The amounts are stored as decimal strings. The currency and scale are separate fields. Check both before subtracting, since Factbase doesn't convert units.

```sh
"$FB" find --type money_observation --where '{"subject":"demo_issuer","period":"FY2024"}' --json
"$FB" read '@demo_revenue#1' --trace --json
"$FB" read '@demo_cost#1' --trace --json
```

The filter returns `demo_revenue` and `demo_cost`. Look in `provenance.citations` for the quoted lines and source revisions. Monday's calculation was **45.00 − 27.50 = 17.50 million USD**. Keep the input references `@demo_revenue#1` and `@demo_cost#1` with that calculation in the memo.

## Find Friday's correction

Suppose the issuer replaces the cost extract. Update the file and compare it with the copy Monday's analyst saw.

```sh
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 28.00 million' > cost.md
"$FB" register cost.md
"$FB" read cost --json
"$FB" read '@cost#1' --json
```

The latest cost is 28.00 million. The original still reads 27.50 million. Updating the source leaves the recorded observation unchanged until you revise it. After checking the correction, cite the new line and update the observation.

```sh
"$FB" cite '@cost#2' --id corrected_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 28.00 million"}'
"$FB" put 'Sample cost of sales' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"28.00","currency":"USD","unit":"million"}}' \
  --id demo_cost --evidence '[{"id":"corrected_line","rev":1}]' --expected 1
"$FB" read demo_cost --trace --json
"$FB" check
```

The second revision of `demo_cost` points through `corrected_line` to source revision 2. The integrity check returns `ok: true`. The analyst still has to decide whether the figures are comparable.

Friday's memo can now explain the difference in one sentence. “FY2024 gross profit fell from $17.50 million to $17.00 million in our calculation because the issuer raised reported cost of sales by $0.50 million, with revenue unchanged.” Cite `@demo_revenue#1` and `@demo_cost#2` alongside it. For an example using a public filing, see the [filing walkthrough](../references/modeling/research-workflow.md).
