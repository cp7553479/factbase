# Anthropic as a private company: an evidence-first research case study

This is a worked research notebook, not a valuation and not a claim about Anthropic's undisclosed accounts. The public record is rich in product releases, partner announcements, safety material, and financing reports, while a private company does not provide the same standardized financial statements as a listed issuer. The discipline of the case is therefore as important as its subject: every observation is classified, every relationship has a source path, and every unknown remains an unknown.

## Research question and scope

The research question is not “what is Anthropic worth?” It is a set of testable questions:

- What do dated primary sources say about products, models, distribution, governance, and safety?
- Which cloud, chip, distribution, and enterprise relationships are explicitly documented?
- What can be said about capital formation and infrastructure access without turning a headline into company accounts?
- Which commercial and financial variables are not disclosed in the collected record?
- Which investment hypotheses follow from the evidence, and what evidence would falsify them?

The first research note records scope, collection date, and exclusions. It is not a fact about Anthropic. A small ontology is sufficient: `Company`, `Product`, `Model`, `Partner`, `FundingEvent`, `Observation`, `Source`, `Claim`, `Risk`, and `Market`. Create an object only when it has a stable identity and a reason to exist in the argument.

## 1. Build the source ledger before the factbase

Collect permitted copies or notes from Anthropic's newsroom and product documentation, model and system cards, partner announcements, relevant partner filings, public records, and carefully attributed reporting. Record publication date, access date, author, source type, version, and the exact passage used. A URL is a pointer, not verification; `cite` records provenance but does not fetch or validate the page.

```sh
FACTBASE=/path/to/factbase
FB="$FACTBASE/bin/factbase"
PYTHON="$FACTBASE/.venv/bin/python"
export PYTHON
mkdir -p /tmp/anthropic-research && cd /tmp/anthropic-research
$FB init
$FB schema --json
$FB put --help
$FB observe --help
$FB relate --help
$FB cite --help
```

Register local material only after checking what it is:

```sh
$FB resource sources/anthropic-newsroom.html
$FB resource sources/claude-product-docs.md
$FB sync --directory sources
$FB import-text sources/research-notes.txt
$FB tree sources --depth 2
$FB glob '**/*.md' --limit 50
```

`resource` registers a path; `sync` scans supported local files; `import-text` ingests UTF-8 text. None of these operations says that a sentence is true. Keep four labels in the ledger:

1. **Official disclosure** — a statement by Anthropic or a partner about that party's own action.
2. **External report** — a dated, attributed statement from independent reporting or a public record.
3. **Research inference** — a conclusion whose premises and reasoning are explicit.
4. **Undisclosed in this record** — a boundary of the collection, never a zero or placeholder value.

“Not found in the collected public material” is a research status. It is not evidence that the number does not exist.

## 2. Atomize the record

A press release should not become one oversized company fact. Split it into independently supportable assertions: announcement date, named model, availability, named counterparty, stated use case, policy statement, and any commercial term. Keep an event, an amount, and an estimate as separate objects.

```sh
$FB put anthropic company '{"legal_name":"Anthropic PBC","status":"private"}' --id anthropic
$FB put claude product '{"owner":"anthropic","description":"Anthropic Claude product family"}' --id claude
$FB put aws partner '{"relationship":"cloud and distribution relationship"}' --id partner-aws
$FB put anthropic-amazon-event funding_event '{"announced_date":"2023-09-25","status":"reported event"}' --id anthropic-amazon-event
```

Do not put “reported amount” into an observation until the source supplies a precise decimal, currency, period, reporting entity, and scope. `observe` is for a measured value, not for “unknown”:

```sh
$FB observe 'Reported commitment' anthropic reported_commitment 123.45 '{"type":"instant","date":"2023-09-25"}' USD million --quality-status reported
```

The number above is deliberately illustrative and must not be copied into an Anthropic dataset. A real record would replace it only with the exact source-supported value and preserve the source wording in evidence. No currency or unit conversion is implicit.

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

After choosing a passage, write the smallest fact and attach its evidence. The current CLI requires `relate <id> <type> <source> <target>`; `link` uses `link <source> <target> <relation>`. A relation is not proof by itself.

```sh
$FB put claude-3 model_release '{"company":"anthropic","announced_date":"2024-03-04","claim":"model family announced"}' --id claude-3
$FB cite 'https://www.anthropic.com/news/claude-3-family' --id src-claude-3 --locator '{"quote":"exact source passage","line":1}'
$FB relate rel-anthropic-claude develops anthropic claude-3
$FB relate rel-claude-source supported-by claude-3 src-claude-3
$FB link anthropic partner-aws works-with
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
$FB search Anthropic --limit 20
$FB discover compute --view summary --limit 20 --budget 500 --json
$FB find --kind observation --where '{"company":"anthropic"}' --limit 50
$FB read anthropic --json
$FB read '@claude-3#1' --field body --line 1 --count 20
$FB path anthropic partner-aws --depth 3 --budget 100
$FB trace claude-3 --direction out --relation supported-by
```

Before calling a result complete, inspect `total`, `truncated`, `next_offset`, `missing`, and `unindexed`. Semantic search, when configured, is candidate recall rather than evidence. `connector-query` is bounded and read-only. `reason --json` computes bounded logical entailments; it is not an analyst and does not resolve conflicting sources.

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

FEL can calculate from existing compatible observations, but calculation does not validate inputs and does not convert units:

```sh
$FB derive-observation 'Gross margin scenario' '@reported_revenue - @reported_cost' --unit USD --currency USD
$FB eval '@reported_revenue - @reported_cost'
$FB read gross-margin-scenario --trace
```

These commands are valid only after both observations exist and are source-supported. The output is a scenario, never Anthropic's reported financial result.

## 9. Governance, risk, and investment hypotheses

Record policies, evaluations, system cards, incidents, organizational changes, and criticism as dated objects. Possible risk objects include misuse, infrastructure concentration, supply-chain dependence, regulation, safety-governance execution, information asymmetry, and partner dependence. A policy promise is not proof of realized safety; one incident is not a universal product claim.

```sh
$FB put compute-dependence risk '{"statement":"External infrastructure dependence may constrain scale or economics","status":"hypothesis"}' --id risk-compute-dependence
$FB relate rel-partner-risk contributes-to partner-aws risk-compute-dependence
$FB put infrastructure-hypothesis claim '{"statement":"Infrastructure access is strategically material","status":"research inference"}' --id hypothesis-infrastructure
$FB relate rel-risk-hypothesis tests risk-compute-dependence hypothesis-infrastructure
```

The edges expose reasoning; they do not certify the conclusion. A useful hypothesis is conditional: distribution partnerships may reduce acquisition friction; infrastructure commitments may improve capacity while increasing dependence; safety credibility may affect enterprise adoption; model capability alone may not establish durable returns. For each, write what would strengthen it, weaken it, or falsify it.

## 10. Revision and evidence read-back

Research changes when a source is corrected, a model is superseded, or a report clarifies an earlier statement. Read the current revision before editing:

```sh
$FB history claude-3
$FB read claude-3 --json
$FB update claude-3 1 '{"description":"corrected description"}' --reason correction
$FB diff claude-3 1 2
$FB snapshot before-q2-update
$FB read claude-3 --as-of before-q2-update
$FB check
```

For every important conclusion, read back source, locator, fact or edge, revision, valid time, and classification. If evidence conflicts, preserve both claims and explain the reconciliation rather than overwriting history.

## 11. The final research memo

Organize the finished memo into **observed**, **externally reported**, **inferred**, **undisclosed**, **investment hypotheses**, and **next tests**. The reader should be able to move from a judgment to its premises, from each premise to an atomized fact, and from that fact to an exact source passage. The private-company boundary should remain visible throughout: missing numbers stay missing, and uncertainty becomes a question to test rather than a number to manufacture.

This workflow assumes the current local CLI: revisioned local entities and files, citations, bounded graph traversal, FEL, snapshots, integrity checks, optional vector recall, read-only connectors, and bounded RDF/RDFS/OWL-style reasoning. It does not assume hosted services, silent web refresh, automatic unit conversion, full OWL-DL/SHACL validation, or automatic conflict resolution.
