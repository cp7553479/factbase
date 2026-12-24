# Factbase API reference

This document is generated from the public `schema --json` contract. The schema and each operation's `--help` remain authoritative.

## Public operations

### `add`

Add a directed triple between two live entity IDs. Returns added=1 or 0 for a duplicate.

Parameters
- `object` (str, required)
- `predicate` (str, required)
- `subject` (str, required)

### `apply`

Create an entity from a completed put payload with expected=0.

Parameters
- `payload` (dict, required)

### `check`

Audit integrity, references, citations, formulas and document drift.

Parameters
- `as_of` (str, default `None`)

### `cite`

Capture an independent URL or pinned object citation with locator and collection metadata.

Parameters
- `id` (str, default `None`)
- `locator` (dict, default `None`)
- `metadata` (dict, default `None`)
- `source` (str, required)

### `connector-describe`

Describe the bounded schema of the built-in SQLite source.

Parameters
- `resource` (str, default `''`)

### `connector-query`

Run a bounded, read-only SELECT against the built-in SQLite source.

Parameters
- `budget` (int, default `20`)
- `statement` (str, required)

### `delete`

Remove incident triples first. Then delete the node and its clean managed Markdown file.

Parameters
- `expected` (int, default `0`)
- `id` (str, required)

### `derive-observation`

Create a traceable derived result using the existing closed FEL engine.

Parameters
- `currency` (str, default `None`)
- `expected` (int, default `0`)
- `expression` (str, required)
- `id` (str, default `None`)
- `name` (str, required)
- `period` (dict, default `None`)
- `unit` (str, default `''`)

### `describe`

Read the exact type and inherited definitions bound to a revision.

Parameters
- `as_of` (str, default `None`)
- `id` (str, required)
- `rev` (int, default `None`)

### `discover`

Discover bounded candidates using a read-only allowlisted view.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `kind` (str, default `None`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `phrase` (str, default `''`)
- `view` (str, default `summary`)

### `edit`

Replace one unique literal in an existing text field or Markdown body.

Parameters
- `expected` (int, required)
- `field` (str, default `None`)
- `id` (str, required)
- `new` (str, required)
- `old` (str, required)
- `reason` (str, default `None`)

### `eval`

Evaluate one FEL expression with provenance.

Parameters
- `as_of` (str, default `None`)
- `expression` (str, required)

### `full-text-search`

Search registered Markdown and PDF representations by full text.

Parameters
- `fuzzy` (bool, default `False`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `path` (str, default `None`)
- `pattern` (str, default `**`)
- `phrase` (str, required)

### `init`

Initialize project storage and optionally attempt local Git setup.

Parameters
- `git` (bool, default `False`)

### `list`

List one directory level of registered knowledge; each child shows its name, url and description when present.

Parameters
- `as_of` (str, default `None`)
- `depth` (int, default `1`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `path` (str, default `/`)

### `log`

List immutable revisions including tombstones.

Parameters
- `as_of` (str, default `None`)
- `id` (str, required)

### `objects`

List distinct object IDs for the given subject and/or predicate.

Parameters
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
- `quality_status` (str, default `unverified`)
- `source_revision` (dict, default `None`)
- `state` (str, default `None`)
- `subject` (str, required)
- `superseded_by` (str, default `None`)
- `unit` (str, required)
- `valid_time` (str, default `None`)
- `value` (str, required)

### `path`

Find a shortest bounded path.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `depth` (int, default `20`)
- `direction` (str, default `both`)
- `limit` (int, default `100`)
- `relation` (str, default `None`)
- `source` (str, required)
- `target` (str, required)

### `predicates`

List distinct predicates connecting the given subject and/or object.

Parameters
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `subject` (str, default `None`)

### `property-define`

No description provided.

Parameters
- `domain` (str, default `None`)
- `id` (str, default `None`)
- `multiple` (bool, default `False`)
- `name` (str, required)
- `required` (bool, default `False`)
- `value_type` (str, default `None`)

### `property-describe`

No description provided.

Parameters
- `id` (str, required)

### `property-list`

No description provided.

### `put`

Save Content as JSON with value or expression; use strings for exact decimals.

Parameters
- `confidence` (str, default `None`)
- `content` (dict, required)
- `evidence` (list, default `None`)
- `expected` (int, default `0`)
- `id` (str, default `None`)
- `name` (str, required)
- `type` (str, required)

### `query`

Filter live nodes by exact data fields.

Parameters
- `as_of` (str, default `None`)
- `kind` (str, default `None`)
- `where` (dict, default `None`)

### `read`

Read ID, path or @ID#REV; line/page are one-based, count controls excerpts. A live read of a Python entity runs `get(context, params)` under `timeout`, `max_rows` and `max_bytes`; `raw`, `rev` or `as_of` never run it.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `100`)
- `count` (int, default `None`)
- `depth` (int, default `1`)
- `diagnostics` (bool, default `False`)
- `direction` (str, default `both`)
- `expand` (bool, default `False`)
- `field` (str, default `None`)
- `format` (str, default `json`)
- `id` (str, required)
- `kind` (str, default `None`)
- `limit` (int, default `20`)
- `line` (int, default `None`)
- `max_bytes` (int, default `1000000`)
- `max_rows` (int, default `1000`)
- `page` (int, default `None`)
- `params` (dict, default `None`)
- `raw` (bool, default `False`)
- `relation` (str, default `None`)
- `rev` (int, default `None`)
- `timeout` (int, default `10`)
- `trace` (bool, default `False`)
- `view` (str, default `None`)

### `register`

Register Markdown or declared Python files in place, reusing path IDs. Files declare type and reject kind. Override type by ID for one call. Register a directory atomically with --recursive and no id, type or expected.

Parameters
- `expected` (int, default `None`)
- `id` (str, default `None`)
- `path` (str, required)
- `recursive` (bool, default `False`)
- `type` (str, default `None`)

### `relation-define`

Define a predicate ID. Optional domain and range constraints match type IDs along each endpoint's pinned inheritance chain.

Parameters
- `domain` (str, default `None`)
- `id` (str, default `None`)
- `name` (str, required)
- `range` (str, default `None`)

### `relation-describe`

Read the predicate definition for an exact ID.

Parameters
- `id` (str, required)

### `relation-list`

List the current predicate definitions and their node revisions.

### `remove`

Remove matching triples and return the number removed. Omitted positions are wildcards. With no filters this clears the graph.

Parameters
- `object` (str, default `None`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `render`

Compute Markdown without modifying source.

Parameters
- `as_of` (str, default `None`)
- `id` (str, required)
- `rev` (int, default `None`)

### `resolve`

List all exact name and alias matches with stable ID and revision.

Parameters
- `as_of` (str, default `None`)
- `name` (str, required)

### `schema`

Describe Python operations and CLI parameters.

### `search`

Search persisted knowledge entities.

Parameters
- `as_of` (str, default `None`)
- `fuzzy` (bool, default `False`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `page_size` (int, default `None`)
- `path` (str, default `None`)
- `pattern` (str, default `**`)
- `phrase` (str, required)
- `scope` (str, default `all`)
- `sort` (str, default `relevance`)
- `source_kind` (str, default `None`)
- `type` (str, default `None`)

### `subjects`

List distinct subject IDs for the given predicate and/or object.

Parameters
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `predicate` (str, default `None`)

### `trace`

Traverse dependencies or consumers.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `depth` (int, default `5`)
- `direction` (str, default `both`)
- `id` (str, required)
- `kind` (str, default `None`)
- `limit` (int, default `100`)
- `relation` (str, default `None`)

### `triples`

List matching subject, predicate and object IDs. Omit any position to match all values there.

Parameters
- `limit` (int, default `50`)
- `object` (str, default `None`)
- `offset` (int, default `0`)
- `predicate` (str, default `None`)
- `subject` (str, default `None`)

### `type-define`

No description provided.

Parameters
- `id` (str, default `None`)
- `name` (str, required)
- `properties` (dict, default `None`)

### `type-describe`

No description provided.

Parameters
- `id` (str, required)

### `type-list`

No description provided.

### `update`

Replace only named data/body/path fields and verify the stored revision.

Parameters
- `changes` (dict, required)
- `expected` (int, required)
- `id` (str, required)
- `reason` (str, default `None`)

### `validate`

No description provided.

Parameters
- `id` (str, required)
- `kind` (str, default `None`)

### `view-query`

Query an allowlisted view without reading bodies or writing revisions.

Parameters
- `as_of` (str, default `None`)
- `budget` (int, default `500`)
- `depth` (int, default `0`)
- `kind` (str, default `None`)
- `limit` (int, default `50`)
- `offset` (int, default `0`)
- `view` (str, default `summary`)
- `where` (dict, default `None`)

### `view-schema`

Show the schema of a read-only view.

Parameters
- `as_of` (str, default `None`)
- `view` (str, default `summary`)

### `vocabulary`

Discover active predicate policies and content codecs.

## Boundaries

- `register` binds project files in place. Node revisions and current triples share `.factbase/facts.sqlite`. Preserve the database with the files.
- `add` accepts three IDs. Graph filters use `--subject`, `--predicate` and `--object` where applicable. Omitted positions are wildcards. An unfiltered `remove` clears the graph. Follow `next_offset` while a query reports `truncated`.
- `search` retrieves structured entity candidates. Only a live `read` runs a Python entity. `full-text-search` independently searches registered document bodies.
- `init --git` attempts local Git initialization and records the result in `.factbase/activity.jsonl`. The user or agent manages subsequent Git operations directly.
- Historical helpers for snapshots, diffs, presentation and restore remain internal to Python and are excluded from the public CLI schema.
