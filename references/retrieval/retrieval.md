# Locate and read knowledge

Use the project from [Find a patent from a fragment of a note](../../docs/patent-lookup.md). `FB` points to the installed command or checkout launcher. Use `--json` for structured results.

| Starting point | Operation | Result |
| --- | --- | --- |
| A directory | [`ls`](../../SKILL.md#按目录浏览) | Registered children in breadth-first order |
| A topic or field value | `find` | Ranked nodes, properties and direct edges |
| Exact name or alias | `resolve` | Every matching ID and revision |
| A passage | `find TERM --field body` | Nodes with snippets and locators |
| A directed connection | `triples` | Matching edges and their endpoint nodes |
| One end of an edge | `triples --distinct` | Distinct IDs in the requested position |
| A chain of relations | `trace`, `path` | A bounded walk or shortest path |
| A node ID or pinned reference | `read` | Content, a selected excerpt or a live Python result |

## Find a node

```sh
"$FB" ls notes --depth 2 --json
"$FB" find Alder --source-kind entity --json
"$FB" find --rdf-type company --where '{"region":"West"}' --sort rdfs:label --json
"$FB" find --path notes/lens.md --json
"$FB" find assembly --field body --pattern 'notes/*.md' --json
```

Search all stored fields and bodies, or choose one with `--field`, for example `rdfs:label`, `aliases`, `rdfs:comment`, `body` or `address.city`. Omit the phrase to browse by filters alone. `--where` compares exact JSON values, including their types. `--rdf-type` selects the effective type ID. When a registration overrides the file's type, the hit keeps the declared ID in `properties["rdf:type"]`. `--source-kind entity` selects ordinary nodes and `--source-kind python` selects declared Python files. Omit the flag for both.

Each phrase hit includes `snippet`, `field`, a one-based `line` and an optional `page`. Pass the hit’s `ref` and coordinates to `read` for the surrounding text. Search covers registered Markdown, text, code and PDF documents. Install the PDF extra for PDF text. Check `unindexed` for unavailable files or missing text layers.

For automatic vector recall, see [retrieval projections](retrieval-projections.md).

## Inspect the direction

```sh
"$FB" triples --limit 1 --json
"$FB" triples Patents --json
"$FB" triples --subject alder --predicate owns --object patents --json
"$FB" triples --subject alder --distinct predicate --json
"$FB" triples --subject patents --predicate contains --distinct object --json
"$FB" triples --predicate contains --object lens --distinct subject --json
"$FB" trace alder --direction out --depth 2 --json
"$FB" path alder lens --direction out --json
```

A triple preserves `subject → predicate → object`. Omitted filters match any value. Named filters accept IDs and combine by intersection. A positional term is an exact ID, display name or alias in any position. It keeps every matching ID, including homonyms. A triple matching several positions appears once. Use `resolve` to choose an ID before modifying a graph.

`triples.items` contains only matching triples. The matching nodes are in `nodes` keyed by ID, each with a first page of direct `edges`. With `--distinct subject`, `--distinct predicate` or `--distinct object`, `items` lists the distinct IDs at that position after filtering, and `--distinct predicate` adds `counts` with the distinct `subjects` and `objects` of each listed predicate. A collection named “Patents” is an entity. Here `owns` and `contains` are predicate IDs.

`trace` follows multiple hops. `path` returns only the shortest route and its nodes and edges. Both use `--direction out|in|both` and accept `--relation` to restrict each hop. `--depth` bounds hops, `--limit` bounds discovered nodes and `--budget` bounds edges. Check `truncated` and `errors` before interpreting an empty path. Type references and file links are available to traversal. Only explicitly added triples belong to the current RDFLib graph.

## Page through results

The default result page has 50 items. Set `--limit` between 1 and 1000. Pass `next_offset` as `--offset` with the same filters until `truncated` is false. `find` filters, ranks and deduplicates before paging. The default `--sort relevance` breaks equal scores by registered path and then by reference. See [ordering](retrieval-projections.md#catalog) for `rdfs:label` and `ref`. `total` counts matches across pages.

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
"$FB" read patents --view table --json
"$FB" cite patents --direction in --json
"$FB" references patents --direction in --json
```

`read` accepts an ID, registered path, `@ID#REV` or `factbase://ID#REV`. A normal read returns the content. `--view table` returns up to 20 direct neighbors with their stored values; page direct edges with `triples`. `cite` lists `[[cite:ID]]` mentions in Markdown bodies and `references` lists whole-node references, each in both directions. A field or line request returns only the requested window. A fixed revision or `--as-of` timestamp omits the current graph. File paths, aliases, type membership and fields resolve at the selected revision. Historical reads cannot follow `/topics/TOPIC/MEMBER` because topic membership comes from the live graph. Use the member’s pinned ID. A reference may omit the revision or end in `#` followed by a positive integer. Empty fragments and URL queries are invalid.

Only a live [Python entity](../entities/python-entities.md) read runs its `get` function. Local [extensions](../sdk/extensions-and-adapters.md) can load during any operation unless you use `--safe`. `--params` accepts a JSON object. `--max-rows` may be zero. `--timeout` and `--max-bytes` must be positive. Raw, fixed, excerpt and safe reads never execute the entity. For live reads and excerpts use `json` or `text`. Request a stored node with `--raw` to use `--view` on a Python registration.
