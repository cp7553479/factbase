# Register Markdown and write records

## Bind an existing document

In an empty project, create `entities/` and save the following example as `entities/apple.md`. YAML front matter is optional. Use `FB` from the [installation guide](../../README.md#install).

```markdown
---
rdfs:label: Apple Inc.
rdfs:comment: Company profile
keywords: [Apple, iPhone]
aliases: [AAPL]
rdf:type: company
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

- `rdfs:label` falls back to the ID. A header `title` does not set the display name. Use `rdfs:comment` for a short discovery summary and `keywords` or a list of nonblank `aliases` to help lookup.
- `url` is the registered path. If provided, it must match that path. Declare the type ID with `rdf:type`, which defaults to `entity`. A top-level `kind` field prevents registration. Use `--rdf-type` to override the declaration for one registration. Omit it on the next call to use the current header.
- `read apple --raw --json` exposes parsed metadata at `provenance.meta`, the original header at `provenance.header` and the body in `entity.content.value`. `read apple --rev 1` selects a fixed node revision.

After an external edit, run `$FB register entities/apple.md` again. Use `--expected 1` to require revision 1, or `--expected 0` for a new binding only. The revision stays the same when both bytes and effective metadata are unchanged. A directory registration such as `$FB register entities --recursive` binds Markdown and declared Python files together. It skips ordinary Python helpers and symlinks.

## Body mentions

Write `[[cite:revenue]]` in the body of `entities/report.md` to mention the exact node ID `revenue`. Register the file again after edits. A page can display the target's current name without changing the Markdown. Ordinary links, images, escaped markers, code, headers, graph edges and whole-node references do not count as mentions. Mentions create no graph edges and are not promoted to references.

```python
from factbase_cli import Factbase

kb = Factbase(".")
kb.register("entities/report.md")
print(kb.cite("report"))
print(kb.cite("revenue", direction="in"))
```

The same queries are available as `"$FB" cite report --json` and `"$FB" cite revenue --direction in --json` when the target is registered.

The Python SDK method `kb.cite(id, *, direction="out", limit=20, offset=0, rev=None)` returns `items` with `id`, `rdfs:label` and `rev`. Outgoing targets follow first appearance. Incoming sources sort by ID. Each ID appears once. Pass `next_offset` as `offset` until it is `None`. An unresolved target retains its ID with `rdfs:label` and `rev` set to `None`. Display it without a link. Set `rev` to resolve both endpoints as of that node revision.

## Add records and connect nodes

```sh
"$FB" write '{"value":{"rdfs:comment":"Reported sales","currency":"USD","unit":"millions of US dollars"}}' --rdf-type metric --id sales --rdfs-label Sales
"$FB" add apple reports sales
"$FB" triples --subject apple --predicate reports --distinct object
```

For a reported amount, [register the money type and pin the source](../modeling/research-workflow.md). Relations are stored only in SQLite. Place qualifications and references on the node that carries the claim. See the [SDK reference](../sdk/README.md) for `add`, `remove`, `triples`, `path` and `trace`.

## Write managed Markdown

Use `write` when Factbase should create a file. The Store adds an ID to a new header, checks the expected revision and stages later edits for atomic replacement.

```sh
"$FB" write '{"path":"notes/summary.md","value":"Initial text"}' --id summary --rdfs-label Notes
"$FB" write '{"value":"Reviewed text"}' --id summary --expected 1
"$FB" write --old Reviewed --new Final --id summary --expected 2
```

A registered `README.md` directly inside a directory supplies the description used by `ls`. See [directory browsing](../../SKILL.md#按目录浏览) and [Python entities](python-entities.md).
