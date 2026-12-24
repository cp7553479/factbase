# Locate and read knowledge

Use the [quick start](../README.md#quick-start) project before its final removal. `FB` points to the installed command or checkout launcher. Use `--json` for structured results.

| Starting point | Operation | Result |
| --- | --- | --- |
| A directory | [`ls`](directory-browsing.md) | Registered children in breadth-first order |
| A topic or field value | `find` | Ranked nodes, properties and direct edges |
| Exact name or alias | `resolve` | Every matching ID and revision |
| A passage | `full-text-search` | Document snippets and locators |
| A directed connection | `triples` | Matching edges and their endpoint nodes |
| One end of an edge | `subjects`, `predicates`, `objects` | Distinct IDs in the requested position |
| A chain of relations | `trace`, `path` | A bounded walk or shortest path |
| A node ID or pinned reference | `read` | Content, a selected excerpt or a live Python result |

## Find a node

```sh
"$FB" ls notes --depth 2 --json
"$FB" find Alder --source-kind entity --json
"$FB" find --type company --where '{"region":"West"}' --sort name --json
"$FB" find --path notes/lens.md --json
"$FB" find assembly --field body --pattern 'notes/*.md' --json
"$FB" full-text-search assembly --pattern 'notes/*.md' --json
```

Search all stored fields and bodies, or choose one with `--field`, for example `name`, `aliases`, `description`, `body` or `address.city`. Omit the phrase to browse by filters alone. `--where` compares exact JSON values, including their types. `--type` selects the effective type ID. When a registration overrides the file's type, the hit keeps the declared ID in `properties.type`. `--source-kind entity` selects ordinary nodes and `--source-kind python` selects declared Python files. Omit the flag for both. `full-text-search --fuzzy` enables approximate word matching.

`find` finds nodes by text and returns a field, one-based line and optional page. Only `full-text-search` returns the snippet as a `document_chunk`. Both support registered Markdown, text, code and PDF documents. Install the PDF extra for PDF text. Check `unindexed` for unavailable files or missing text layers.

For automatic vector recall, see [retrieval projections](retrieval-projections.md).

## Inspect the direction

```sh
"$FB" triples --limit 1 --json
"$FB" triples Patents --json
"$FB" triples --subject alder --predicate owns --object patents --json
"$FB" predicates --subject alder --json
"$FB" objects --subject patents --predicate contains --json
"$FB" subjects --predicate contains --object lens --json
"$FB" trace alder --direction out --depth 2 --json
"$FB" path alder lens --direction out --json
```

A triple preserves `subject → predicate → object`. Omitted filters match any value. Named filters accept IDs and combine by intersection. A positional term is an exact ID, display name or alias in any position. It keeps every matching ID, including homonyms. A triple matching several positions appears once. Use `resolve` to choose an ID before modifying a graph.

`triples.items` contains only matching triples. `objects.items` and `subjects.items` contain distinct endpoint IDs. These operations include the matching nodes in `nodes` keyed by ID. `predicates.items` lists distinct predicate IDs and `counts` gives distinct `subjects` and `objects` for each after filtering. A collection named “Patents” is an entity. Here `owns` and `contains` are predicate IDs.

`trace` follows multiple hops. `path` returns only the shortest route and its nodes and edges. Both use `--direction out|in|both` and accept `--relation` to restrict each hop. `--depth` bounds hops, `--limit` bounds discovered nodes and `--budget` bounds edges. Check `truncated` and `errors` before interpreting an empty path. Type references and file links are available to traversal. Only explicitly added triples belong to the current RDFLib graph.

## Page through results

The default result page has 50 items. Set `--limit` between 1 and 1000. Pass `next_offset` as `--offset` with the same filters until `truncated` is false. `find` filters, ranks and deduplicates before paging. The default `--sort relevance` breaks equal scores by registered path and then by reference. See [ordering](retrieval-projections.md#catalog) for `name` and `ref`. `total` counts matches across pages.

Each matching node includes its stored metadata and custom `properties`. Its `edges.items` contains direct background triples. Direction is relative to this node. `out` starts here, `in` ends here and `both` marks a self-loop. Neighbors are IDs only. A background edge need not match the main query.

```sh
"$FB" find --where '{"id":"patents"}' --edge-limit 1 --json
"$FB" find --where '{"id":"patents"}' --edge-limit 1 --edge-offset 1 --json
```

Follow the node's own `edges.next_offset` with `--edge-offset`. The default `--edge-limit` is 20. Each background page has its own `truncated` flag. To continue a single endpoint from a graph query, use `find --where` with that ID. Page a live graph while it is unchanged.

For large graphs, bind the known IDs with `--subject`, `--predicate` or `--object`. A positional name also checks display names and can scan the node table. Graph pages skip earlier matches, so deep offsets take longer even when the page is small. Narrow the filters before paging.

## Read the content

```sh
"$FB" read lens --json
"$FB" read '@lens#1' --field body --line 1 --count 5 --json
"$FB" read patents --limit 1 --offset 1 --json
"$FB" read patents --expand --json
```

`read` accepts an ID, registered path, `@ID#REV` or `factbase://ID#REV`. A normal read returns content and up to 20 direct relations. Use `diagnostics.next_offset` with `--offset` to continue. `--expand` includes stored values of direct neighbors. `--trace` adds citation provenance. A field or line request returns only the requested window. A fixed revision or `--as-of` timestamp omits the current graph. File paths, aliases, type membership and fields resolve at the selected revision. Historical reads cannot follow `/topics/TOPIC/MEMBER` because topic membership comes from the live graph. Use the member’s pinned ID. A reference may omit the revision or end in `#` followed by a positive integer. Empty fragments and URL queries are invalid.

Only a live [Python entity](python-entities.md) read runs its `get` function. Local [extensions](extensions-and-adapters.md) can load during any operation unless you use `--safe`. `--params` accepts a JSON object. `--max-rows` may be zero. `--timeout` and `--max-bytes` must be positive. Raw, fixed, excerpt and safe reads never execute the entity. For live reads and excerpts use `json` or `text`. Request a stored node with `--raw` to use `--view`, `--trace` or `--diagnostics` on a Python registration.
