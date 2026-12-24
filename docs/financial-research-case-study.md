# Anthropic as a private company: an evidence-first research case study

This exercise separates public disclosures, external reporting and research hypotheses. Follow [Install](../README.md#install), then run the blocks in order in the same shell. The exercise uses a new temporary directory and fictional financial amounts. A URL citation records a pointer without downloading or checking the page.

## Research question and scope

The research question is not “what is Anthropic worth?” It is a set of testable questions:

- What do dated primary sources say about products, models, distribution, governance, and safety?
- Which cloud, chip, distribution, and enterprise relationships are explicitly documented?
- What can be said about capital formation and infrastructure access without turning a headline into company accounts?
- Which commercial and financial variables are not disclosed in the collected record?
- Which investment hypotheses follow from the evidence, and what evidence would falsify them?

The first research note records scope, collection date, and exclusions. It is not a fact about Anthropic. A small ontology is sufficient: `Company`, `Product`, `Model`, `Partner`, `FundingEvent`, `money_observation`, `Source`, `Claim`, `Risk`, and `Market`. Create an object only when it has a stable identity and a reason to exist in the argument.

## 1. Build the source ledger before the factbase

Collect permitted copies or notes from Anthropic's newsroom and product documentation, model and system cards, partner announcements, relevant partner filings, public records, and carefully attributed reporting. Record publication date, access date, author, source type, version, and the exact passage used. A URL is a pointer, not verification; `cite` records provenance but does not fetch or validate the page.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
"$FB" schema --json
"$FB" put --help
"$FB" register --help
"$FB" add --help
"$FB" cite --help
```

Look for existing sources. In a new project the result is empty.

```sh
"$FB" find source --source-kind entity --limit 50
```


1. **Official disclosure** — a statement by Anthropic or a partner about that party's own action.
2. **External report** — a dated, attributed statement from independent reporting or a public record.
3. **Research inference** — a conclusion whose premises and reasoning are explicit.
4. **Undisclosed in this record** — a boundary of the collection, never a zero or placeholder value.

“Not found in the collected public material” is a research status. It is not evidence that the number does not exist.

## 2. Atomize the record

A press release should not become one oversized company fact. Split it into independently supportable assertions: announcement date, named model, availability, named counterparty, stated use case, policy statement, and any commercial term. Keep an event, an amount, and an estimate as separate objects.

```sh
"$FB" put anthropic company '{"value":{"legal_name":"Anthropic PBC","status":"private"}}' --id anthropic
"$FB" put claude product '{"value":{"owner":"anthropic","description":"Anthropic Claude product family"}}' --id claude
"$FB" put aws partner '{"value":{"relationship":"cloud and distribution relationship"}}' --id partner-aws
"$FB" put anthropic-amazon-event funding_event '{"value":{"announced_date":"2023-09-25","status":"reported event"}}' --id anthropic-amazon-event
```

Record an amount only when the source identifies the issuer, amount, currency, unit, period and scope. This commitment belongs to the fictional `demo_issuer`. Copy the [type files](../templates/basic-project/types/README.md), inspect them and register the parent before the money type.

```sh
"$FB" init --template basic-project
cat types/Observation.md types/MoneyObservation.md
"$FB" register types/Observation.md --expected 0
"$FB" register types/MoneyObservation.md --expected 0
"$FB" put 'Example issuer' company '{"value":{"scope":"exercise"}}' --id demo_issuer
printf '%s\n' 'demo_issuer 2023-09-25 commitment USD 123.45 million' > pledge.md
"$FB" register pledge.md
"$FB" cite '@pledge#1' --id pledge_line --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer 2023-09-25 commitment USD 123.45 million"}'
"$FB" put 'Sample commitment' money_observation '{"value":{"subject":"demo_issuer","metric":"commitment","period":"2023-09-25","value":"123.45","currency":"USD","unit":"百万美元"}}' --id demo_commitment --evidence '[{"id":"pledge_line","rev":1}]'
"$FB" read demo_commitment --view types --json
```

The currency is `USD` and the unit is millions of US dollars (`百万美元`). The value stays `123.45`. Review the scale yourself. Factbase performs no conversion.

## 3. The company template

Use the same template for every company page, but leave unsupported cells empty in the narrative:

- identity, legal form, stated mission, leadership, and headquarters;
- products and model families, with release dates and capability claims separated;
- distribution: direct product, API, cloud channels, and named enterprise arrangements;
- partners: counterparty, predicate, date, announcing party, and source class;
- market: buyer problem, substitutes, competitors, adoption signals, and regulation;
- capital and infrastructure: event, counterparty, stated commitment, and exact wording;
- financial boundary: metric, reporting entity, period, accounting definition, and missing fields;
- governance and safety: policy, evaluation, incident, control, criticism, and date;
- hypotheses: premises, contrary evidence, and a test that could change the view.

The template is not permission to fill revenue, margin, valuation, customer concentration, ownership, or cost per token with estimates disguised as facts.

## 4. Facts, relations, and evidence are one unit

Keep the smallest supported fact and its evidence on a node. Connect node IDs with `add SUBJECT PREDICATE OBJECT`. Check the underlying source before relying on a connection.

```sh
"$FB" cite 'https://www.anthropic.com/news/claude-3-family' --id src-claude-3
"$FB" put claude-3 model_release '{"value":{"company":"anthropic","announced_date":"2024-03-04","claim":"model family announced"}}' --id claude-3 --evidence '["src-claude-3"]'
"$FB" add anthropic develops claude-3
"$FB" add claude-3 supported-by src-claude-3
"$FB" add anthropic works-with partner-aws
"$FB" triples --subject anthropic --json
```

A source saying that Amazon and Anthropic announced a relationship supports that bounded edge. It does not, without another source, support exclusivity, all compute supply, customer volume, economics, or ownership.

Keep finance in separate layers:

- `funding-event-2023`: the announced event and source wording;
- `investor-amazon`: the counterparty;
- `reported-amount`: only when exact and scoped;
- `capital-intensity-hypothesis`: an inference linked to infrastructure and development premises.

The last item belongs in the inference layer, not the direct-observation layer.

## 5. Retrieval and review

Start with candidates, then inspect selected objects:

```sh
"$FB" find Anthropic --limit 20
"$FB" find compute --limit 20 --budget 500 --json
"$FB" find --type money_observation --where '{"subject":"demo_issuer"}'
"$FB" read anthropic --json
"$FB" read '@claude-3#1' --field claim --line 1 --count 20
"$FB" path anthropic partner-aws --depth 3 --budget 100
"$FB" trace claude-3 --direction out --relation supported-by
```

Before calling a result complete, inspect `total`, `truncated`, `next_offset`, `missing`, and `unindexed`. Semantic search, when configured, is candidate recall rather than evidence. OWL reasoning belongs to external tools; Factbase does not resolve conflicting sources.

## 6. Commercial model: follow the evidence chain

Write the commercial section in this order:

1. **Product:** what Anthropic says a dated model or product does.
2. **Distribution:** which channels and partners are named, by whom.
3. **Buyer problem:** what use cases the sources actually describe.
4. **Competition:** documented capabilities, price pages, or distribution—not invented share.
5. **Economics:** published prices or terms only; list price is not gross margin.
6. **Durability:** whether capability, trust, distribution, switching costs, or infrastructure access could matter, with premises and counterevidence.

This structure lets the reader see the business model without a promotional conclusion. A partner edge may show an available channel; it does not prove that the channel is exclusive or profitable. Contradictory reports remain separate, dated assertions until a reconciliation states its rules.

## 7. Compute and capital: a constrained evidence problem

Infrastructure is central to the business question, but public material rarely supplies a complete cost ledger. Track only named cloud or chip partners, announced commitments, the party making each statement, model and product scale signals, and any public price or capacity figure with unit and period. Label external estimates as estimates and never merge them into company accounts.

Do not derive compute cost from parameter count, token guesses, a headline, or an industry curve. Do not turn a strategic commitment into Anthropic's recognized capital expenditure. The defensible conclusion may be that infrastructure access appears strategically material while the cost burden remains an untested hypothesis. List the missing disclosures required to test it.

## 8. Financial disclosure boundary

Maintain three ledgers:

- **Direct disclosure:** precise amount, period, currency, definition, and reporting entity supported by a source.
- **External report:** attributed financing or commercial statement, not automatically audited accounts.
- **Research judgment:** capital intensity, possible operating leverage, dilution, governance, or valuation scenarios, each with premises and uncertainty.

Never add separate announcements into “total raised” unless scope is consistent and the calculation is transparent and reproducible. Never infer revenue from usage, pricing pages, partner scale, or customer announcements. Never infer profit, free cash flow, valuation, ownership percentage, customer concentration, or compute cost from silence.

Use two observations for the same fictional issuer, period and currency. Keep both input revisions for any external calculation.

```sh
printf '%s\n' 'demo_issuer FY2024 revenue USD 45.00 million' > revenue.md
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 27.50 million' > cost.md
"$FB" register revenue.md
"$FB" register cost.md
"$FB" cite '@revenue#1' --id revenue_line --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 revenue USD 45.00 million"}'
"$FB" cite '@cost#1' --id cost_line --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 27.50 million"}'
"$FB" put 'Sample revenue' money_observation '{"value":{"subject":"demo_issuer","metric":"revenue","period":"FY2024","value":"45.00","currency":"USD","unit":"百万美元"}}' --id demo_revenue --evidence '[{"id":"revenue_line","rev":1}]'
"$FB" put 'Sample cost of sales' money_observation '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"27.50","currency":"USD","unit":"百万美元"}}' --id demo_cost --evidence '[{"id":"cost_line","rev":1}]'
"$FB" read '@demo_revenue#1' --field value --json
"$FB" read '@demo_cost#1' --field value --json
"$FB" read '@demo_revenue#1' --trace --json
"$FB" read '@demo_cost#1' --trace --json
"$FB" log demo_revenue --json
```

Check the two amounts and their periods. These values have no connection to Anthropic’s accounts.

## 9. Governance, risk, and investment hypotheses

Record policies, evaluations, system cards, incidents, organizational changes, and criticism as dated objects. Possible risk objects include misuse, infrastructure concentration, supply-chain dependence, regulation, safety-governance execution, information asymmetry, and partner dependence. A policy promise is not proof of realized safety; one incident is not a universal product claim.

Use the recorded links to find material to inspect. Keep hypotheses and the evidence that could disprove them in the research notes.

```sh
"$FB" objects --subject anthropic --predicate works-with --json
"$FB" subjects --predicate develops --object claude-3 --json
"$FB" triples --subject claude-3 --predicate supported-by --json
"$FB" read src-claude-3 --json
```

## 10. Revision and evidence read-back

Research changes when a source is corrected, a model is superseded, or a report clarifies an earlier statement. Read the current revision before editing:

```sh
"$FB" log claude-3
"$FB" read claude-3 --json
"$FB" edit claude-3 'model family announced' 'model family release announced' 1 --field claim --reason correction
"$FB" read claude-3 --rev 2 --json
"$FB" log claude-3 --json
"$FB" check
```

For every important conclusion, read back source, locator, fact or edge, revision, valid time, and classification. If evidence conflicts, preserve both claims and explain the reconciliation rather than overwriting history.

## 11. The final research memo

Organize the finished memo into **observed**, **externally reported**, **inferred**, **undisclosed**, **investment hypotheses**, and **next tests**. The reader should be able to move from a judgment to its premises, from each premise to an atomized fact, and from that fact to an exact source passage. The private-company boundary should remain visible throughout: missing numbers stay missing, and uncertainty becomes a question to test rather than a number to manufacture.
