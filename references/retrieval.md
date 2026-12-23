# Retrieval

Discovery returns candidates with their `name`, `url`, `ref`, and `description` when they have one; reading a chosen candidate returns its knowledge. Pick the discovery operation by what is already known.

| Known | Operation | Returns |
| --- | --- | --- |
| A topic, keyword, or alias | `search` | Ranked hits from every entity family. |
| A place in the project | `list` | One directory level; see [directory-browsing](directory-browsing.md). |
| Words inside a document | `full-text-search` | Matches in registered Markdown and PDF text; other files are reported under `unindexed`. |
| An exact data value | `query` | Live nodes whose data fields equal `where`. |
| A name or alias | `resolve` | The ID and revision of every exact match. |
| A fixed projection | `view-query` | Rows of an allowlisted view; `view-schema` lists its fields. |
| A name inside one view | `discover` | Rows of one page of the view that contain the phrase. The page is read before the phrase is applied, so a match beyond `limit` is not returned; use `search` when recall matters. |

## Search

```sh
$FB search "china revenue" --json
$FB search revenue --scope python --json
$FB search iphone --type company --limit 10 --offset 20 --json
$FB resolve AAPL --json
```

`scope` selects a family: `entity` for Markdown and records, `python` for Python entities, `semantic` for vector recall when an embedding provider and an index are available, and `all` for every family. Search matches names, descriptions, `keywords`, `aliases`, and data fields. It reads metadata only: a Python entity is found by what it declares and runs only when `read` is called on it. Narrow with `type`, `path`, or `pattern`, and page with `limit` and `offset` until `truncated` is `false`.

## Read

`read ID` returns the current revision of a node. The same operation covers every kind of entity, and its options select what is returned or computed:

| Goal | Call |
| --- | --- |
| Current entity | `read ID` |
| Live result of a Python entity | `read ID --params '{"year": "FY2024"}' --json` |
| Stored registration without running the code | `read ID --raw`; `--params` is accepted only by a live read |
| Fixed historical revision | `read ID --rev N`, or `read ID --as-of TIME` with an ISO timestamp such as `2026-12-23T12:30:00+00:00` |
| One field or a range of lines | `read ID --field NAME` or `read ID --line N --count M` |
| Related entities | `read ID --expand --depth N --limit M` |

A field or line read pages through `items` with `offset`, `total`, and `next_offset`; an expanded read reports `diagnostics.missing` and `diagnostics.truncated`. Follow them before treating a result as complete, and keep the `rev` when a conclusion must stay pinned to what was read.
