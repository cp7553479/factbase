# Factbase API reference

This document follows the public `schema --json` contract. The schema and each operation's `--help` remain authoritative.

[Python SDK](README.md) · [中文示例](README_CN.md) · [建库](project.md) · [写入](writing.md) · [检索](reading.md) · [关系与引用](relations.md) · [引用、来源与核查](references.md)

## Public operations

The core exposes 18 operations. `serve` is a separate [CLI entry point](../projects/web-server.md#start). Each one is one CLI command and one Python method with the same parameters, defaults, results and errors.

### `write`

Create or revise the node at id with a record value, Markdown body or file reference. Omitted aspects keep their stored values. Use expected for revisions and old/new for one literal replacement.

Parameters
- `confidence` (str, default `None`)
- `content` (dict, default `None`)
- `dcterms_references` (list, default `None`)
- `expected` (int, default `0`)
- `field` (str, default `None`)
- `id` (str, default `None`)
- `new` (str, default `None`)
- `old` (str, default `None`)
- `rdf_type` (str, default `None`)
- `rdfs_label` (str, default `None`)
- `reason` (str, default `None`)

### `register`

Register Markdown or declared Python files in place, reusing path IDs. Override rdf:type with rdf_type for one call. Register a directory atomically with --recursive and no id, rdf_type or expected.

Parameters
- `expected` (int, default `None`)
- `id` (str, default `None`)
- `path` (str, required)
- `rdf_type` (str, default `None`)
- `recursive` (bool, default `False`)

### `delete`

Remove incident triples first. Then delete the node and its clean managed Markdown file.

Parameters
- `expected` (int, default `0`)
- `id` (str, required)

### `read`

Read by ID, path or @ID#REV. Use line/page for excerpts, raw for stored content, view=types for pinned definitions or view=table for direct neighbors. Live Python reads run get(context, params).

Parameters
- `as_of` (str, default `None`)
- `count` (int, default `None`)
- `field` (str, default `None`)
- `format` (str, default `'json'`)
- `id` (str, required)
- `line` (int, default `None`)
- `max_bytes` (int, default `1000000`)
- `max_rows` (int, default `1000`)
- `page` (int, default `None`)
- `params` (dict, default `{}`)
- `raw` (bool, default `False`)
- `rev` (int, default `None`)
- `timeout` (int, default `10`)
- `view` (str, default `None`)

### `resolve`

List all exact name and alias matches with stable ID and revision.

Parameters
- `as_of` (str, default `None`)
- `name` (str, required)

### `log`

List immutable revisions including tombstones.

Parameters
- `as_of` (str, default `None`)
- `id` (str, required)

### `check`

Audit integrity, relations, references and file drift.

Parameters
- `as_of` (str, default `None`)

### `add`

Add a directed triple between two live entity IDs. Returns added=1 or 0 for a duplicate.

Parameters
- `object` (str, required)
- `predicate` (str, required)
- `subject` (str, required)

### `remove`

Remove matching triples and return the number removed. Omitted positions are wildcards. With no filters this clears the graph.

Parameters
- `object` (str, default `None`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `triples`

List authored edges by ID or phrase. Use distinct for unique IDs or semantic for explicit and inferred RDF statements with exact filters.

Parameters
- `as_of` (str, default `None`)
- `distinct` (str, default `None`)
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `phrase` (str, default `''`)
- `predicate` (str, default `None`)
- `semantic` (bool, default `False`)
- `subject` (str, default `None`)

### `cite`

List [[cite:ID]] targets (out) or sources (in) in Markdown bodies by node ID. Return items and next_offset. Use rev for a fixed revision.

Parameters
- `direction` (str, default `'out'`)
- `id` (str, required)
- `limit` (int, default `20`)
- `offset` (int, default `0`)
- `rev` (int, default `None`)

### `references`

List the whole-node references of a node (out) with their notes and locators, or the nodes referencing it (in). Return items and next_offset. Use rev for a fixed revision.

Parameters
- `direction` (str, default `'out'`)
- `id` (str, required)
- `limit` (int, default `20`)
- `offset` (int, default `0`)
- `rev` (int, default `None`)

### `path`

Return one shortest path, its directed edges and nodes. Set direction to out, in or both. Check truncated before concluding no path exists.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `depth` (int, default `20`)
- `direction` (str, default `'both'`)
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `limit` (int, default `100`)
- `relation` (str, default `None`)
- `source` (str, required)
- `target` (str, required)

### `trace`

Traverse triples and derived references breadth first. Bound the walk by depth, node limit and edge budget.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `depth` (int, default `5`)
- `direction` (str, default `'both'`)
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `id` (str, required)
- `limit` (int, default `100`)
- `rdf_type` (str, default `None`)
- `relation` (str, default `None`)

### `ls`

List direct children and available directory descriptions. Use depth 1–32 for a paged tree, starting at / or a registered directory.

Parameters
- `as_of` (str, default `None`)
- `depth` (int, default `1`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `path` (str, default `'/'`)

### `find`

Find nodes by phrase or exact filters. Restrict field to a name, body or property path. Phrase hits include the best snippet, field, line and optional page. Page direct edges separately.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `field` (str, default `None`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `path` (str, default `None`)
- `pattern` (str, default `'**'`)
- `phrase` (str, default `''`)
- `rdf_type` (str, default `None`)
- `sort` (str, default `'relevance'`)
- `source_kind` (str, default `None`)
- `where` (dict, default `None`)

### `init`

Initialize storage, fill missing files from a named Skill template and optionally initialize local Git.

Parameters
- `git` (bool, default `False`)
- `template` (str, default `None`)

### `schema`

Describe public operations, codecs and the project ontology.

## Boundaries

- `schema` lists project classes and properties under `ontology`. Use [semantic queries](vocabulary.md) to see supported inferences and typed literals.
- `write` is the only node write. `content` holds a record value, a Markdown body with its `path`, or a `path` alone to bind an existing file in place. Omitted aspects keep their stored values. `dcterms_references` replaces the whole reference list and each entry is checked and pinned when it is written. A literal replacement needs `old` to occur once.
- `register` binds project files in place. Node revisions and current triples share `.factbase/facts.sqlite`. Preserve the database with the files.
- `add` accepts three IDs. `triples` filters with `subject`, `predicate` and `object`, lists the unique IDs at one position with `distinct` and counts each listed predicate. Omitted positions of `remove` are wildcards. Follow `next_offset` while a query reports `truncated`.
- `cite` lists `[[cite:ID]]` mentions in Markdown bodies. `references` lists whole-node references with their notes and locators. Both resolve targets in the selected view (`rev`) and never turn one kind into the other. `trace` and `path` are the only multi-hop reads.
- `ls` browses directories. `find` and graph queries expose metadata, properties and separately paged direct edges. Phrase hits include snippets and locators. Use `read --view types` for the type chain bound to a revision. Only a live `read` runs a Python entity.
- `init --git` attempts local Git initialization and records the result in `.factbase/activity.jsonl`. The user or agent manages subsequent Git operations directly.
- `init --template NAME` copies the files the project still lacks from the Skill template `NAME` and lists them as `added`. Existing files, data and customized pages stay. See [web pages](../projects/web-server.md#templates). Copy and register the [standalone type declaration examples](../modeling/observation-types.md) separately.
- Snapshots, diffs, presentation, restore and index rebuilding stay internal to Python. Convert a schema 8 or 9 project into a new directory with [the migration script](references.md#迁移旧版项目).
