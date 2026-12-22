# API reference

This document describes the 65 operations exposed by the current `schema --json`. It is a user-facing guide to choosing an operation; the schema and each command’s `--help` remain authoritative for the complete machine-readable parameter contract. The runtime keeps all operations for compatibility; this thematic index is the curated entry point, not a replacement facade.

## Curated operation map

- **Knowledge writing and revision:** `put`, `write`, `update`, `edit`, `delete`, `recover`, `revert`, `apply`, `observe`, `derive-observation`, `capture`, `import-text`, `sync`
- **Reading and audit:** `read`, `resolve`, `describe`, `history`, `diff`, `snapshot`, `check`, `validate`, `render`, `present`
- **Unified search and structured query:** `search`, `query`, `discover`, `view-schema`, `view-query`
- **Relations and evidence:** `link`, `unlink`, `relate`, `cite`, `path`, `trace`, `infer`
- **Formula and reasoning:** `eval`, `reason`
- **Ontology definitions (schema):** `vocabulary`, `type-*`, `property-*`, `relation-*`
- **Resources and export:** `resource`, `fetch`, `ls`, `tree`, `glob`, `pdf`, `reindex`, `rdf-export`, `okf-*`
- **Plugins and connectors:** `plugin-*`, `connector-describe`, `connector-query`

`search` is candidate discovery across supported sources (including optional semantic recall); `query` is exact field filtering over live nodes. Use `read`/`fetch` for progressive disclosure. `type-*`, `property-*`, and `relation-*` define and inspect the lightweight ontology schema; they do not change the existing ontology/evidence boundary. The machine-readable `mode` field remains in schema for compatibility and is not a user-facing selection axis.

## Before you call an operation

### Shared identity and revision selectors
- `id` identifies a node, relation, resource, type, property, or plugin according to the operation. Agent-facing stable references use `factbase://ID#REV`; a bare ID selects the current object. `rev` pins a historical revision where supported.
- `expected` is the optimistic-concurrency revision for writes; `0` means creation is expected when the operation documents that convention. `as_of` selects a fixed historical snapshot and prevents live refresh.
- `source` and `target` are relation endpoints. `source_rev` and `target_rev` pin endpoint revisions; omitting them keeps a live endpoint reference.

### Bounds and progressive disclosure
- `limit` and `offset` page bounded results; `depth` limits traversal; `budget` limits work; `max_bytes`, `max_rows`, and `timeout` bound resource reads. Responses may expose `truncated`, `next_offset`, `missing`, or `unindexed`; inspect these before claiming completeness.
- Search, discovery, and views return compact existing fields. Use `read`, `fetch`, `render`, or an explicit expansion for deep content. Empty optional fields are omitted.

### Content, evidence, and time
- `content`/`data` carry structured values; `body` carries text; `path` identifies a registered document or virtual path. `evidence` records supporting references and is distinct from a relation.
- Decimal financial values are strings. `valid_at`, `valid_from`, `valid_to`, `period`, `observed`, `collected`, and `fetched` preserve temporal meaning; Factbase does not silently convert units or currencies.
- Read operations have no revision side effect. Write operations append revisions or tombstones through the transaction boundary and verify the stored result. Local operations manage declarations or project state.

## 核心知识写入与读取

### `put`
**职责。** Save Content as JSON with value or expression; use strings for exact decimals.
**何时使用。** 使用 `put` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `content, name, type`。其他常用参数：`confidence`, `evidence`, `expected`, `id`, `relations`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `write`
**职责。** Replace supplied fields; expected=0 requires creation.
**何时使用。** 使用 `write` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `id`。其他常用参数：`body`, `data`, `expected`, `path`, `reason`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `update`
**职责。** Replace only named data/body/path fields and verify the stored revision.
**何时使用。** 使用 `update` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `changes, expected, id`。其他常用参数：`reason`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `delete`
**职责。** Append a tombstone and remove a clean managed document.
**何时使用。** 使用 `delete` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`expected`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `read`
**职责。** Read ID, path or @ID#REV; line/page are one-based, count controls excerpts.
**何时使用。** 使用 `read` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `budget`, `count`, `depth`, `diagnostics`, `direction`, `expand`, `field`, `format`, `kind`, `limit`, `line`, `max_bytes`, `max_rows`, `page`, `params`, `raw`, `relation`, `rev`, `timeout`, `trace`, `view`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `describe`
**职责。** Read the exact type and inherited definitions bound to a revision.
**何时使用。** 使用 `describe` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `rev`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `resolve`
**职责。** List all exact name and alias matches with stable ID and revision.
**何时使用。** 使用 `resolve` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `name`。其他常用参数：`as_of`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `history`
**职责。** List immutable revisions including tombstones.
**何时使用。** 使用 `history` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `diff`
**职责。** Compare content and metadata of two revisions.
**何时使用。** 使用 `diff` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `revert`
**职责。** Append a selected live revision as current.
**何时使用。** 使用 `revert` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id, rev`。其他常用参数：`expected`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `recover`
**职责。** Revive a deleted node with its document.
**何时使用。** 使用 `recover` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`expected`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `snapshot`
**职责。** Name the last committed sequence.
**何时使用。** 使用 `snapshot` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `check`
**职责。** Audit integrity, references, citations, formulas and document drift.
**何时使用。** 使用 `check` 处理该 operation 所描述的单一任务。
**关键参数。** `as_of`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `validate`
**职责。** （无描述）
**何时使用。** 使用 `validate` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`kind`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `resource`
**职责。** Register an existing project file or identify a moved resource.
**何时使用。** 使用 `resource` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `path`。其他常用参数：`derived_from`, `expected`, `id`, `locator`, `media_type`, `representation_kind`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `render`
**职责。** Compute Markdown without modifying source.
**何时使用。** 使用 `render` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `rev`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `present`
**职责。** Render a snapshot projection using output or context data templates.
**何时使用。** 使用 `present` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `channel`, `template`, `view`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `edit`
**职责。** Replace one unique literal in an existing text field or Markdown body.
**何时使用。** 使用 `edit` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `expected, id, new, old`。其他常用参数：`field`, `reason`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 搜索查询与图谱

### `search`
**职责。** Search database/documents, then confirm Python candidates live.
**何时使用。** 使用 `search` 处理该 operation 所描述的单一任务；需要完整正文时转到 `read`/`fetch`。
**关键参数。** 必填入口为 `phrase`。其他常用参数：`as_of`, `fuzzy`, `limit`, `offset`, `page_size`, `path`, `pattern`, `scope`, `sort`, `source_kind`, `type`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `query`
**职责。** Filter live nodes by exact data fields.
**何时使用。** 使用 `query` 处理该 operation 所描述的单一任务；需要完整正文时转到 `read`/`fetch`。
**关键参数。** `as_of`, `kind`, `where`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `discover`
**职责。** Discover bounded candidates using a read-only allowlisted view.
**何时使用。** 使用 `discover` 处理该 operation 所描述的单一任务；需要完整正文时转到 `read`/`fetch`。
**关键参数。** `as_of`, `budget`, `kind`, `limit`, `offset`, `phrase`, `view`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `fetch`
**职责。** Read hash-verified resource bytes as base64.
**何时使用。** 使用 `fetch` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `max_bytes`, `rev`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `tree`
**职责。** Browse virtual levels independently of graph traversal budgets.
**何时使用。** 使用 `tree` 处理该 operation 所描述的单一任务。
**关键参数。** `as_of`, `depth`, `limit`, `offset`, `path`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `path`
**职责。** Find a shortest bounded path.
**何时使用。** 使用 `path` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `source, target`。其他常用参数：`as_of`, `budget`, `depth`, `direction`, `limit`, `relation`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `infer`
**职责。** Derive inverse, symmetric or transitive links, or follow reverse impact.
**何时使用。** 使用 `infer` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `budget`, `impact`, `relation`, `valid_at`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `reason`
**职责。** Compute bounded RDFS/OWL-style logical entailment over the graph.
**何时使用。** 使用 `reason` 处理该 operation 所描述的单一任务。
**关键参数。** `budget`, `depth`, `explain`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `trace`
**职责。** Traverse dependencies or consumers.
**何时使用。** 使用 `trace` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`as_of`, `budget`, `depth`, `direction`, `kind`, `limit`, `relation`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `eval`
**职责。** Evaluate one FEL expression with provenance.
**何时使用。** 使用 `eval` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `expression`。其他常用参数：`as_of`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `apply`
**职责。** Apply completed put or relate parameters atomically.
**何时使用。** 使用 `apply` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `observe`
**职责。** Create a Decimal financial Observation; no currency or unit conversion is performed.
**何时使用。** 使用 `observe` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `currency, metric, name, period, subject, unit, value`。其他常用参数：`accounting_basis`, `as_of`, `collected`, `dependencies`, `evidence`, `expected`, `fetched`, `id`, `observed`, `precision_policy`, `quality_status`, `source_revision`, `state`, `superseded_by`, `valid_time`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `derive-observation`
**职责。** Create a traceable derived result using the existing closed FEL engine.
**何时使用。** 使用 `derive-observation` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `expression, name`。其他常用参数：`currency`, `expected`, `id`, `period`, `unit`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `capture`
**职责。** Materialize one live Python provider result as a revisioned entity.
**何时使用。** 使用 `capture` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `id`。其他常用参数：`expected`, `max_bytes`, `max_rows`, `name`, `params`, `rev`, `timeout`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `import-text`
**职责。** Ingest UTF-8; capture or metadata creates a separate collection event.
**何时使用。** 使用 `import-text` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `file`。其他常用参数：`capture`, `metadata`, `source`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `link`
**职责。** Add a typed directed edge.
**何时使用。** 使用 `link` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `relation, source, target`。其他常用参数：`expected`, `pin`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `unlink`
**职责。** Tombstone a manual edge.
**何时使用。** 使用 `unlink` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `relation, source, target`。其他常用参数：`expected`, `pin`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `relate`
**职责。** Save a relation by ID. Omit endpoint revisions for live references.
**何时使用。** 使用 `relate` 处理该 operation 所描述的单一任务；完成后再用 `read` 或 `history` 验证结果。
**关键参数。** 必填入口为 `id, source, target, type`。其他常用参数：`category`, `confidence`, `content`, `evidence`, `expected`, `name`, `reason`, `source_rev`, `target_rev`, `valid_from`, `valid_to`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `cite`
**职责。** Capture an independent URL or pinned object citation with locator and collection metadata.
**何时使用。** 使用 `cite` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `source`。其他常用参数：`id`, `locator`, `metadata`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 类型/关系/属性词汇

### `type-define`
**职责。** （无描述）
**何时使用。** 使用 `type-define` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `name`。其他常用参数：`id`, `properties`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `type-describe`
**职责。** （无描述）
**何时使用。** 使用 `type-describe` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `type-list`
**职责。** （无描述）
**何时使用。** 使用 `type-list` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `relation-define`
**职责。** （无描述）
**何时使用。** 使用 `relation-define` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `name`。其他常用参数：`domain`, `id`, `range`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `relation-describe`
**职责。** （无描述）
**何时使用。** 使用 `relation-describe` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `relation-list`
**职责。** （无描述）
**何时使用。** 使用 `relation-list` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `property-define`
**职责。** （无描述）
**何时使用。** 使用 `property-define` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `name`。其他常用参数：`domain`, `id`, `multiple`, `required`, `value_type`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `property-describe`
**职责。** （无描述）
**何时使用。** 使用 `property-describe` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `property-list`
**职责。** （无描述）
**何时使用。** 使用 `property-list` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `vocabulary`
**职责。** Discover active predicate policies and content codecs.
**何时使用。** 使用 `vocabulary` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 文件与连接器

### `sync`
**职责。** Sync Markdown, images, PDF and registered files; report missing paths.
**何时使用。** 使用 `sync` 处理该 operation 所描述的单一任务。
**关键参数。** `directory`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `ls`
**职责。** List a virtual directory, default one level.
**何时使用。** 使用 `ls` 处理该 operation 所描述的单一任务。
**关键参数。** `as_of`, `depth`, `limit`, `offset`, `path`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `glob`
**职责。** Match registered paths; ** spans zero or more directories.
**何时使用。** 使用 `glob` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `pattern`。其他常用参数：`as_of`, `limit`, `offset`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `pdf`
**职责。** Inspect PDF pages or review mapped claims before digest approval.
**何时使用。** 使用 `pdf` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `file`。其他常用参数：`apply`, `mapping`, `pages`, `source`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `connector-describe`
**职责。** Describe the bounded schema of the built-in SQLite source.
**何时使用。** 使用 `connector-describe` 处理该 operation 所描述的单一任务。
**关键参数。** `resource`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `connector-query`
**职责。** Run a bounded, read-only SELECT against the built-in SQLite source.
**何时使用。** 使用 `connector-query` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `statement`。其他常用参数：`budget`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `reindex`
**职责。** Rebuild the SQLite document path index without changing any revision.
**何时使用。** 使用 `reindex` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 插件

### `plugin-list`
**职责。** List declarative plugins installed in this repository.
**何时使用。** 使用 `plugin-list` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `plugin-register`
**职责。** Register a local plugin manifest; registration never launches services.
**何时使用。** 使用 `plugin-register` 处理该 operation 所描述的单一任务。
**关键参数。** `manifest`, `path`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `plugin-remove`
**职责。** Remove a plugin declaration; no service process is stopped.
**何时使用。** 使用 `plugin-remove` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 导出与视图

### `rdf-export`
**职责。** Export the current snapshot as Turtle with an explicit loss report.
**何时使用。** 使用 `rdf-export` 处理该 operation 所描述的单一任务。
**关键参数。** `include_body`, `namespace`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `okf-catalog`
**职责。** Inspect OKF metadata, links, trust and freshness.
**何时使用。** 使用 `okf-catalog` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `bundle`。其他常用参数：`as_of`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `okf-export`
**职责。** Export an imported bundle byte-for-byte or publish current nodes.
**何时使用。** 使用 `okf-export` 处理该 operation 所描述的单一任务。
**关键参数。** 必填入口为 `directory`。其他常用参数：`as_of`, `bundle`。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `okf-import`
**职责。** Import an OKF bundle as versioned source nodes.
**何时使用。** 使用 `okf-import` 处理该 operation 所描述的单一任务。
**关键参数。** 参见上面的通用语义；此 operation 无额外可选参数。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `view-query`
**职责。** Query an allowlisted view without reading bodies or writing revisions.
**何时使用。** 使用 `view-query` 处理该 operation 所描述的单一任务；需要完整正文时转到 `read`/`fetch`。
**关键参数。** `as_of`, `budget`, `depth`, `kind`, `limit`, `offset`, `view`, `where`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `view-schema`
**职责。** Show the schema of a read-only view.
**何时使用。** 使用 `view-schema` 处理该 operation 所描述的单一任务；需要完整正文时转到 `read`/`fetch`。
**关键参数。** `as_of`, `view`；结合通用边界和快照语义使用。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## 项目与元数据

### `init`
**职责。** Initialize an empty project.
**何时使用。** 使用 `init` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

### `schema`
**职责。** Describe Python operations and CLI parameters.
**何时使用。** 使用 `schema` 处理该 operation 所描述的单一任务。
**关键参数。** 无。
**返回与关系。** 返回该 operation 的摘要、列表、诊断或写入结果；读操作不改变事实层，写操作按上文规则产生副作用。与相邻操作的选择：先用本 operation 完成当前职责，再用 `read`、`describe`、`history`、`check` 或对应的列表/导出 operation 做验证或后续投影。

## Related documentation

- [Architecture](../docs/architecture.md) — storage, revisions, providers, connectors, indexes, and reasoners.
- [Semantic contract](../docs/semantic-contract.md) — identity, progressive disclosure, and adapter boundaries.
- [SDK reference](sdk.md) — Python application and domain contracts.
- [README](../README.md) — installation and CLI quick start.
