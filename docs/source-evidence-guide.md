# Sources, evidence, revisions, and quality checks

[中文版本 / Chinese version](source-evidence-guide_CN.md)

This guide describes the current Factbase CLI surface for recording source-backed knowledge and inspecting its provenance. It is deliberately narrower than a research workflow: Factbase stores supported facts, relations, evidence, and explicit derived conclusions. It does not store research gaps, open questions, placeholders, coverage results, or “not found” states.

## Before writing

Discover the installed contract rather than relying on a remembered command list:

```sh
$FB schema --json
$FB <command> --help
```

A record is ready to write only when the claim has a supported subject (and object, for a relation), applicable time/version where relevant, and evidence that can be inspected. Registering a source is not proof that its claims are true. Do not silently select a winner when source-backed claims conflict.

## Source representations

A source representation is the carrier from which a fact can be inspected: a registered Markdown/file resource, a record, PDF, image, URL citation, or another supported representation. It is not the same thing as the entity or assertion extracted from it. Entity content hashes and file-byte `sha256` values are separate.

Register an existing project file with:

```sh
$FB resource sources/report.md
$FB resource sources/report.pdf --media-type application/pdf --representation-kind pdf
```

`resource` accepts a path and optional `--id`, `--expected`, `--media-type`, `--representation-kind`, `--derived-from`, and `--locator`. Registered files are hash-verified by Store; source bytes should be changed through Factbase's managed write/sync path, not around it. A resource may be moved and re-identified, but an alias or path is not a new identity.

Use `cite` when the source is an independent URL or a pinned object:

```sh
$FB cite 'https://example.test/report' --locator 'page=3' \\
    --metadata '{"publisher":"Example","accessed":"2026-12-22"}'
```

`cite` captures the citation, locator, and collection metadata. It registers a URL; it does **not** fetch or verify the URL's external contents. A citation therefore records where a claim is said to come from, not external truth.

## Citation and locator

A citation is a separate evidence record. Attach or reference it per fact or relation rather than using one citation for an unbounded paragraph. A locator narrows the evidence to a source position, such as a page, line, quote, offset, or other supported locator value. Internal quote/offset references are checked when the referenced content is available; a URL locator cannot be content-checked by `cite` because URLs are not fetched.

Keep source identity, citation identity, and the claim's Factbase revision distinct. When a source representation changes, the old revision remains the historical evidence context; do not rewrite history to make an old citation point at new bytes.

## Writing and read-back

Use the application write operations and retain the returned revision:

```sh
$FB write COMPANY --data '{"name":"Example Co"}' --expected 0
$FB write COMPANY --body '...' --path notes/company.md --expected 2
$FB update COMPANY 2 '{"data":{"name":"Example Co"}}'
```

`write` replaces supplied fields; `--expected 0` requires creation. `update` replaces only named `data`, `body`, or `path` fields and verifies the stored revision. Both use the transaction boundary and return read-back data. An `expected` mismatch is an optimistic conflict: reread the current object, inspect the competing revision, and submit an intentional update; do not overwrite blindly.

Read the exact object, field, or revision explicitly:

```sh
$FB read COMPANY --rev 2 --json
$FB read 'factbase://COMPANY#2' --json
$FB describe COMPANY --rev 2 --json
```

`read` accepts an ID, path, or `@ID#REV` form; `--line`/`--page` are one-based excerpt selectors and `--count` bounds the excerpt. `--as-of` selects a fixed historical boundary. It does not refresh a resource or reinterpret dynamic metadata. Use `--expand` or `--trace` only when the deeper fields or dependency traversal are needed.

## Revisions, history, and conflicts

A revision is an immutable append-only change envelope. The current object is only one revision, not the whole record. Deletes append a tombstone; recovery creates a new revision. A live provider result becomes persistent only when explicitly captured:

```sh
$FB capture PROVIDER_ID --name captured-name
```

Inspect all revisions, including tombstones:

```sh
$FB history COMPANY --json
$FB history COMPANY --as-of SNAPSHOT_NAME --json
```

Compare two revisions of one object:

```sh
$FB diff COMPANY 1 2 --json
```

`diff` compares content and metadata; it is not a semantic conflict arbiter. If two sources disagree, preserve both source-backed assertions with their provenance, scope, and dates. A reconciliation may be stored only as a separate conclusion whose premises and rule are explicit.

Name the last committed sequence for a stable read boundary:

```sh
$FB snapshot before-import --json
```

A snapshot names a committed sequence. It is a selector for repeatable inspection, not a copy of every object and not a new source of truth. Use explicit revisions or `--as-of` when a claim must remain pinned.

## Trace and dependency inspection

`trace` traverses dependencies or consumers; it does not invent provenance and does not write facts:

```sh
$FB trace COMPANY --direction upstream --depth 3 --limit 50 --budget 1000 --json
$FB trace COMPANY --relation supports --kind evidence --json
```

Available bounds are `--direction`, `--relation`, `--kind`, `--depth`, `--limit`, `--budget`, and `--as-of`. Read and trace output is bounded; retain diagnostics such as `truncated`, `missing`, or `next_offset` when present. Formula/source/revision dependencies can be exposed through `read --trace`; a derived result remains distinct from an authored observation.

## Quality checks

Run the integrity audit after a write batch and before treating a record as ready:

```sh
$FB check --json
$FB check --as-of before-import --json
```

`check` audits integrity, references, citations, formulas, and document drift. It is an audit result, not a fact to store in Factbase and not a substitute for deciding whether an external source is authoritative. Review reported broken references, invalid internal locators, formula errors, hash/document drift, and bounded diagnostics; then repair through a new explicit revision or relation change and read back the result.

## What this surface does not do

- It does not fetch or validate the contents of independent URLs.
- It does not prove that a registered source or citation is externally true.
- It does not automatically arbitrate conflicting sources, recompute dependents, or reinterpret historical revisions.
- It does not turn search hits, connector rows, vector candidates, formula output, or logical entailments into authored facts.
- It does not provide full SHACL/PROV runtime behavior, unrestricted reasoning, or a second persistence system.
- It must not receive `unavailable`, `not_applicable`, missing-field markers, gap lists, open questions, source plans, placeholders, tentative leads, or “not found” declarations. If a source explicitly states a bounded absence, store only that source-backed statement with exact wording, scope, date/version, and provenance.

For exact parameters and output fields, use the installed `$FB schema --json` and each command's `--help`; this page intentionally documents only the behavior verified by that surface.
