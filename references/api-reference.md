# Factbase API reference

This document is generated from the public `schema --json` contract. The schema and each operation's `--help` remain authoritative.

[Python SDK](sdk.md) · [中文示例](sdk_CN.md) · [建库](sdk/project.md) · [写入](sdk/writing.md) · [检索](sdk/reading.md) · [关系与引用](sdk/relations.md) · [观测与核查](sdk/evidence.md)

## Public operations

### `add`

Add a directed triple between two live entity IDs. Returns added=1 or 0 for a duplicate.

Parameters
- `object` (str, required)
- `predicate` (str, required)
- `subject` (str, required)

### `check`

Audit integrity, references, citations and document drift.

Parameters
- `as_of` (str, default `None`)

### `cite`

Capture an independent URL or pinned object citation with locator and collection metadata.

Parameters
- `id` (str, default `None`)
- `locator` (dict, default `None`)
- `metadata` (dict, default `None`)
- `source` (str, required)

### `delete`

Remove incident triples first. Then delete the node and its clean managed Markdown file.

Parameters
- `expected` (int, default `0`)
- `id` (str, required)

### `edit`

Replace one unique literal in an existing text field or Markdown body.

Parameters
- `expected` (int, required)
- `field` (str, default `None`)
- `id` (str, required)
- `new` (str, required)
- `old` (str, required)
- `reason` (str, default `None`)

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
- `sort` (str, default `'relevance'`)
- `source_kind` (str, default `None`)
- `type` (str, default `None`)
- `where` (dict, default `None`)

### `init`

Initialize storage, fill missing files from a named Skill template and optionally initialize local Git.

Parameters
- `git` (bool, default `False`)
- `template` (str, default `None`)

### `log`

List immutable revisions including tombstones.

Parameters
- `as_of` (str, default `None`)
- `id` (str, required)

### `ls`

List direct children and available directory descriptions. Use depth 1–32 for a paged tree, starting at / or a registered directory.

Parameters
- `as_of` (str, default `None`)
- `depth` (int, default `1`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `path` (str, default `'/'`)

### `objects`

List distinct target IDs and their nodes for a subject and/or predicate. Page node edges separately.

Parameters
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `observe`

Create a Decimal financial Observation; no currency or unit conversion is performed.

Parameters
- `accounting_basis` (str, default `None`)
- `as_of` (str, default `None`)
- `collected` (str, default `None`)
- `currency` (str, required)
- `dependencies` (list, default `None`)
- `evidence` (list, default `None`)
- `expected` (int, default `0`)
- `fetched` (str, default `None`)
- `id` (str, default `None`)
- `metric` (str, required)
- `name` (str, required)
- `observed` (str, default `None`)
- `period` (dict, required)
- `precision_policy` (dict, default `None`)
- `quality_status` (str, default `'unverified'`)
- `source_revision` (dict, default `None`)
- `state` (str, default `None`)
- `subject` (str, required)
- `superseded_by` (str, default `None`)
- `unit` (str, required)
- `valid_time` (str, default `None`)
- `value` (str, required)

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

### `predicates`

Group directed matches by predicate ID. Each count covers distinct subjects and objects matching the supplied filters.

Parameters
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `subject` (str, default `None`)

### `put`

Save a typed value or file reference. Use type for field definitions, predicate for endpoint constraints, and expected for revisions.

Parameters
- `confidence` (str, default `None`)
- `content` (dict, required)
- `evidence` (list, default `None`)
- `expected` (int, default `0`)
- `id` (str, default `None`)
- `name` (str, required)
- `type` (str, required)

### `read`

Read by ID, path or @ID#REV. Use line/page for excerpts, expand for neighbors, raw for stored content, view=types for pinned definitions or trace for evidence. Live Python reads run get(context, params).

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `100`)
- `count` (int, default `None`)
- `diagnostics` (bool, default `False`)
- `direction` (str, default `'both'`)
- `expand` (bool, default `False`)
- `field` (str, default `None`)
- `format` (str, default `'json'`)
- `id` (str, required)
- `kind` (str, default `None`)
- `limit` (int, default `20`)
- `line` (int, default `None`)
- `max_bytes` (int, default `1000000`)
- `max_rows` (int, default `1000`)
- `offset` (int, default `0`)
- `page` (int, default `None`)
- `params` (dict, default `{}`)
- `raw` (bool, default `False`)
- `relation` (str, default `None`)
- `rev` (int, default `None`)
- `timeout` (int, default `10`)
- `trace` (bool, default `False`)
- `view` (str, default `None`)

### `references`

List [[crite:ID]] targets (out) or sources (in) by node ID. Return items and next_offset. Use rev for a fixed revision.

Parameters
- `direction` (str, default `'out'`)
- `id` (str, required)
- `limit` (int, default `20`)
- `offset` (int, default `0`)
- `rev` (int, default `None`)

### `register`

Register Markdown or declared Python files in place, reusing path IDs. Files declare type and reject kind. Override type by ID for one call. Register a directory atomically with --recursive and no id, type or expected.

Parameters
- `expected` (int, default `None`)
- `id` (str, default `None`)
- `path` (str, required)
- `recursive` (bool, default `False`)
- `type` (str, default `None`)

### `remove`

Remove matching triples and return the number removed. Omitted positions are wildcards. With no filters this clears the graph.

Parameters
- `object` (str, default `None`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `resolve`

List all exact name and alias matches with stable ID and revision.

Parameters
- `as_of` (str, default `None`)
- `name` (str, required)

### `schema`

Describe Python operations and CLI parameters.

### `subjects`

List distinct source IDs and their nodes for a predicate and/or object. Page node edges separately.

Parameters
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `predicate` (str, default `None`)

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
- `kind` (str, default `None`)
- `limit` (int, default `100`)
- `relation` (str, default `None`)

### `triples`

List directed triples and their endpoint nodes. Combine exact ID filters or omit all for the graph. A positional term matches an ID, name or alias in any position. Page node edges separately.

Parameters
- `edge_limit` (int, default `20`)
- `edge_offset` (int, default `0`)
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `phrase` (str, default `''`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `update`

Replace only named data/body/path fields and verify the stored revision.

Parameters
- `changes` (dict, required)
- `expected` (int, required)
- `id` (str, required)
- `reason` (str, default `None`)

### `vocabulary`

Discover active predicate policies and content codecs.

## Boundaries

- `register` binds project files in place. Node revisions and current triples share `.factbase/facts.sqlite`. Preserve the database with the files.
- `add` accepts three IDs. Graph filters use `--subject`, `--predicate` and `--object` where applicable. Omitted positions are wildcards. An unfiltered `remove` clears the graph. Follow `next_offset` while a query reports `truncated`.
- `ls` browses directories. `find` and graph queries expose metadata, properties and separately paged direct edges. Phrase hits include snippets and locators. Use `read --view types` for the type chain bound to a revision. Only a live `read` runs a Python entity.
- `init --git` attempts local Git initialization and records the result in `.factbase/activity.jsonl`. The user or agent manages subsequent Git operations directly.
- `init --template NAME` copies the files the project still lacks from the Skill template `NAME` and lists them as `added`. Existing files, data and customized pages stay. See [Web server](web-server.md#templates).
- Historical helpers for snapshots, diffs, presentation and restore remain internal to Python and are excluded from the public CLI schema.
