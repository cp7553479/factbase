# Sources, references, revisions, and quality checks

[中文版本 / Chinese version](source-evidence-guide_CN.md)

Use this guide to attach a source to a company record, update the record and inspect both revisions. You can create a node without a reference. Add references when readers need to check a claim.

## Before writing

Set `FB` using the [installation guide](../README.md#install), then run the following commands in an empty directory.

```sh
"$FB" schema --json
"$FB" write --help
```

Before relying on a claim, check who it concerns, when it applies and what the source actually says. If two accounts conflict, keep their attributions separate.

A URL source is a node that records the address together with the access details. Factbase does not fetch the page:

```sh
"$FB" write '{"value":{"url":"https://example.test/report","publisher":"Example","accessed":"2026-12-22"}}' --id source --rdfs-label 'Example report'
```

## Reference and locator

A reference belongs to the record it supports. It names the source node, pins its revision and may carry a `note` and a `locator`, such as a page, line, quote, offset, or other locator value. Factbase checks that the target and its revision exist when the reference is written. It records the locator as given and does not compare a quote or offset with the source content.


## Writing and read-back

Use the application write operations and retain the returned revision:

```sh
"$FB" write '{"value":{"rdfs:label":"Example Co"}}' --rdf-type company --id COMPANY --rdfs-label 'Example Co' --dcterms-references '[{"id":"source","rev":1,"locator":{"page":3}}]'
"$FB" write '{"value":{"rdfs:label":"Example Co","rdfs:comment":"Issuer"}}' --id COMPANY --expected 1
"$FB" add source supports COMPANY
"$FB" triples --predicate supports --object COMPANY --distinct subject
```

Use `register PATH` to bind an existing file in place. With `write`, `--expected 0` requires creation. Supply the latest revision for an update and inspect the competing revision on a conflict. Omitted aspects keep their stored values, so the second write keeps the reference. A triple records the current link between two nodes. A reference belongs to the record that makes the claim.

Read the exact object, field, or revision explicitly:

```sh
"$FB" read COMPANY --rev 2 --json
"$FB" read 'factbase://COMPANY#2' --json
"$FB" read COMPANY --rev 2 --view types --json
"$FB" references COMPANY --rev 2 --json
```

`read` accepts an ID, path, or `@ID#REV` form; `--line`/`--page` are one-based excerpt selectors and `--count` bounds the excerpt. `--as-of` selects a fixed historical boundary. It does not refresh a resource or reinterpret dynamic metadata. Page direct neighbors with `triples`.

## Revisions, history, and conflicts

```sh
"$FB" log COMPANY --json
```

Use `read` with an explicit `--rev` to inspect a fixed historical revision. `log` lists the immutable revisions for one object. These operations do not arbitrate semantic conflicts. If two sources disagree, preserve both source-backed assertions with their provenance, scope, and dates. A reconciliation may be stored only as a separate conclusion whose premises and rule are explicit.

## Trace and dependency inspection

`trace` traverses relations; it does not invent provenance and does not write facts:

```sh
"$FB" trace COMPANY --direction in --depth 3 --limit 50 --budget 1000 --json
"$FB" trace COMPANY --relation supports --json
```

## Quality checks

Run the integrity audit after writing and before treating a record as ready:

```sh
"$FB" check --json
"$FB" check --as-of 2026-12-22 --json
```

`check` audits integrity, references, and document drift. It is an audit result, not a fact to store in Factbase and not a substitute for deciding whether an external source is authoritative. Review reported broken references, hash/document drift, and bounded diagnostics; then repair through a new explicit revision or relation change and read back the result.

## What this surface does not do

- It does not fetch or validate the contents of independent URLs.
- It does not prove that a registered source is externally true.
- It does not automatically arbitrate conflicting sources, recompute dependents, or reinterpret historical revisions.
- It does not turn search hits, vector candidates, or logical entailments into authored facts.
- It does not provide full SHACL/PROV runtime behavior, unrestricted reasoning, or a second persistence system.
- It must not receive `unavailable`, `not_applicable`, missing-field markers, gap lists, open questions, source plans, placeholders, tentative leads, or “not found” declarations. If a source explicitly states a bounded absence, store only that source-backed statement with exact wording, scope, date/version, and provenance.

For exact parameters and output fields, use the installed `$FB schema --json` and each command's `--help`; this page intentionally documents only the behavior verified by that surface.
