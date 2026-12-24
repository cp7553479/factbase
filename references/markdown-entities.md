# Register Markdown and write records

## Bind an existing document

In an empty project, create `entities/` and save the following example as `entities/apple.md`. YAML front matter is optional. Use `FB` from the [installation guide](../README.md#install).

```markdown
---
name: Apple Inc.
description: Company profile
keywords: [Apple, iPhone]
aliases: [AAPL]
type: company
---
# Apple

Company profile and supporting material.
```

```sh
"$FB" register entities/apple.md
"$FB" read apple --raw --json
"$FB" resolve AAPL
"$FB" find iphone
"$FB" find "supporting material" --field body
```

`register` leaves the original bytes alone. It accepts a declared `id` or `--id`. Both must match if supplied. The path's existing binding takes precedence over the default file stem. Valid IDs contain letters, digits, underscores, hyphens or colons. Give files with duplicate or unsuitable stems explicit IDs.

- `name` falls back to the ID. A header `title` does not set the display name. Use `description` for a short discovery summary and `keywords` or a list of nonblank `aliases` to help lookup.
- `url` is the registered path. If provided, it must match that path. Declare the type ID with `type`, which defaults to `entity`. A top-level `kind` field prevents registration. Use `--type` to override the declaration for one registration. Omit it on the next call to use the current header.
- `read apple --raw --json` exposes parsed metadata at `provenance.meta`, the original header at `provenance.header` and the body in `entity.content.value`. `read apple --rev 1` selects a fixed node revision.

After an external edit, run `$FB register entities/apple.md` again. Use `--expected 1` to require revision 1, or `--expected 0` for a new binding only. The revision stays the same when both bytes and effective metadata are unchanged. A directory registration such as `$FB register entities --recursive` binds Markdown and declared Python files together. It skips ordinary Python helpers and symlinks.

## Follow body links

In `entities/report.md`, write `[Apple](fb:apple)` or `[Apple](apple.md)`. Register the file after each edit. Use the ID form for a stable target across file moves. Relative links resolve from the source directory against registered paths in the selected revision or snapshot. If a path has no current owner, a single previous owner can still resolve it.

```sh
"$FB" register entities/report.md
"$FB" read report --raw --relation link --direction out --json
"$FB" read apple --raw --relation link --direction in --json
```

Follow `diagnostics.next_offset` with `--offset` while paging. In `relations`, select `category: "reference"` with a nonempty `body_hrefs`. Each source and target pair has one such edge. Its hrefs follow first appearance in the Markdown parser output, with duplicates removed. Both directions retain the original subject and object. Images and header resources can produce links but contribute no text hrefs. Authored triples remain separate. Check `diagnostics.missing` on the source for unresolved references.

## Add records and connect nodes

```sh
"$FB" put "Sales" metric '{"value":{"description":"Reported sales","unit":"USD"}}' --id sales
"$FB" add apple reports sales
"$FB" objects --subject apple --predicate reports
```

Keep amounts exact with decimal strings or `Decimal`. Relations are stored only in SQLite. Place qualifications and evidence on the node that carries the claim. See the [SDK reference](sdk.md) for all six graph operations.

## Write managed Markdown

Use `put` when Factbase should create a file. The Store adds an ID to a new header, checks the expected revision and stages later edits for atomic replacement.

```sh
"$FB" put "Notes" note '{"path":"notes/summary.md","value":"Initial text"}' --id summary
"$FB" update summary 1 '{"body":"Reviewed text"}'
"$FB" edit summary 'Reviewed' 'Final' 2
```

A registered `README.md` directly inside a directory supplies the description used by `ls`. See [directory browsing](directory-browsing.md) and [Python entities](python-entities.md).
