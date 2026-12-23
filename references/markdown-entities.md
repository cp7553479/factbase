# Markdown entities and structured records

An authored entity is a Markdown file or a record without a file. Both are written through Factbase, so the Store owns the bytes, the hash, and the revisions.

## Metadata

| Field | Markdown | Record | Role |
| --- | --- | --- | --- |
| `name` | `name` | `title` | Human-readable name; the ID is used when it is absent. |
| `description` | `description` | `description` | What knowledge the entity provides. `search` and `list` return it when it is present. |
| `url` | derived from the file path | absent | Project-relative path of the file. It is never typed in. |
| `keywords`, `aliases` | `keywords`, `aliases` | `keywords`, `aliases` | Recommended. Keywords are searchable and `resolve` accepts aliases. |
| `type` | `type` | `type` | Optional semantic type; an untyped entity has type `entity`. |
| anything else | any header field | any data field | Entity-specific metadata such as `source` or `author`. |

## Markdown file

The first argument is the entity ID and `--path` is the project file to create. The YAML header holds the metadata and the body holds the knowledge; Factbase adds `id` to the header itself.

```sh
$FB write apple --path entities/apple.md --body '---
name: Apple Inc.
description: Consumer electronics company headquartered in Cupertino
keywords: [Apple, iPhone]
aliases: [AAPL]
type: company
---
# Apple

Fiscal 2024 revenue was 391.028 billion USD.
'
$FB read apple
$FB search iphone
$FB resolve AAPL
```

- `read apple` returns the Markdown. `read apple --raw` also returns the header in `provenance.meta`, and `read apple --rev 1` is pinned to that revision.
- `search` matches `name`, `description`, `keywords`, and the body through `full-text-search`. `list /files/entities` shows the entity with its name, description, and `url`.
- Revise with `write apple --expected 1 --body '...'`, `update apple 1 '{"body": "..."}'`, or `edit`. `write` creates the file, so `--path` must be a file that does not exist yet.

A directory shows a description in `list` when a `README.md` directly inside it is registered the same way: the header `description` is used, else the first text line of the body.

## Structured record

A record keeps its fields in the Store and has no file, so it has no `url`. Address it as `@apple#1` or `factbase://apple#1`.

```sh
$FB write apple --data '{"title":"Apple Inc.","type":"company","description":"Consumer electronics company","keywords":["iPhone"],"aliases":["AAPL"],"ticker":"AAPL"}'
$FB put revenue observation '{"value":"391028000000","value_type":"decimal"}' --id revenue
```

`put` stores one typed value with its unit of observation; `write --data` stores a record with any fields. Use decimal strings for quantities.

## Registration rule

No metadata field is required for any kind of entity. A Markdown file is registered with only `id`, a record with only `title`, and a Python entity with an empty `FACTBASE_ENTITY` (see [python-entities](python-entities.md)). A file entity is then named by its ID and `description` is left out of `search` and `list` results, which does not affect reading, writing, or retrieval.
