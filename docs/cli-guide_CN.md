# Factbase CLI 使用指南

本指南按任务组织 CLI，而不是复制一份容易过时的参数表。命令以仓库内已安装入口为例：

```sh
FB=/path/to/factbase/fb-cli/.venv/bin/factbase
$FB --help
$FB schema --json
$FB <operation> --help
```

`schema --json` 是机器可读的操作契约；每次写脚本前，应同时查看目标命令的 `--help`。全局参数包括 `--project DIR`、`--actor ACTOR` 和 `--safe`。支持 JSON 输出的命令可按各自 help 使用 `--json`。

## 1. 初始化与契约检查

```sh
$FB init
$FB schema --json
$FB check
```

- **用途**：`init` 创建空项目；`schema` 检查当前操作与参数；`check` 审计完整性、引用、引文、公式和文档漂移。
- **输入**：当前目录，或通过 `--project DIR` 指定项目。
- **验证**：`init` 后确认项目可被 `check` 读取；自动化应保存 `schema --json`，而不是假设参数永久不变。

## 2. 写入实体、观察值、文档与资源

```sh
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
$FB update rain 1 '{"value":"16"}' --reason correction
$FB edit note 'Rain' 'Precipitation' 1
$FB observe 'Revenue FY2024' Acme revenue 1250.000000 '{"type":"interval","start":"2024-01-01","end":"2024-12-31"}' USD million
$FB derive-observation 'Revenue estimate' '1 + 2' --unit million
$FB resource sources/report.pdf
$FB import-text sources/notes.txt
$FB sync --directory notes
$FB capture PROVIDER_ENTITY
```

- **用途**：`put` 保存 JSON 内容；`write` 创建或替换实体字段/Markdown；`update` 只替换指定数据、正文或路径字段；`edit` 对文本做一次唯一字面替换；`observe` 创建十进制财务 Observation；`derive-observation` 用 FEL 创建可追溯派生值；`resource` 登记项目文件；`import-text` 导入 UTF-8 文本；`sync` 同步 Markdown、图片、PDF 和已登记文件；`capture` 把一次 provider 结果物化为新 revision。
- **输入**：实体 ID/名称、类型、JSON 内容、路径、文本或 provider 标识；写入时按 help 提供 `expected`/revision，避免覆盖并发更新。十进制值用字符串表达；不会自动做币种或单位换算。
- **验证**：写入后用 `read ID --json` 读回；必要时用 `history ID` 确认新 revision。`sync` 的 missing/unindexed 结果必须处理；`capture` 是显式捕获，不是静默刷新。

## 3. 读取、浏览与发现

```sh
$FB read rain --json
$FB read '@rain#1' --field body --line 1 --count 20
$FB resolve rain
$FB describe rain
$FB vocabulary --json
$FB ls
$FB tree files --depth 2
$FB glob '**/*.md' --limit 20
$FB full-text-search revenue --pattern '**/*.md'
$FB search revenue --limit 20
$FB search revenue --fuzzy --limit 20
$FB search revenue --scope semantic --limit 20 --budget 100 --json
$FB find --kind observation --where '{"value":"15"}'
$FB query --kind observation --where '{"value":"15"}'
$FB discover revenue --view summary --limit 20 --budget 500 --json
```

- **用途**：`read` 深读实体、路径或固定引用；`resolve` 查精确名称/别名；`describe` 查看 revision 绑定的定义；`vocabulary` 查看 predicate/codec 策略；`ls`、`tree`、`glob`、`grep` 浏览虚拟文件；`search` 做实体字段、属性、关系和语义表示检索，不搜索正文；`full-text-search` 检索 Markdown、PDF 和代码正文；search 的 semantic scope 需要 embedding provider；`find` 支持业务类型、字段、路径和出边过滤；`query` 按精确字段过滤存活节点；`discover` 返回有界只读候选。
- **输入**：查询词、实体引用、字段 JSON、路径模式、视图名及预算/限制。
- **验证**：检查结果中的 `total`、`truncated`、`next_offset`、`missing`、`unindexed`；这些字段表明结果是否完整。搜索/视图是候选或摘要，需用 `read` 做深读。

## 4. 关系、证据与图遍历

```sh
$FB relate edge1 observes rain station
$FB link rain station observes
$FB unlink edge1
$FB cite 'https://example.org/source' --id proof
$FB cite '@rain#1' --id proof2 --locator '{"offset":0,"quote":"15","line":1}'
$FB path rain station --depth 3 --budget 100
$FB trace rain --direction out --relation observes
```

- **用途**：`relate`/`link` 写入关系边；`unlink` 为手工边追加 tombstone；`cite` 保存 URL 或固定 ObjectRef 的证据及 locator；`path` 查有界最短路径；`trace` 按依赖/消费者方向遍历。
- **输入**：节点 ID、predicate、证据 URL 或 `factbase://ID#REV`/`@ID#REV` 引用，以及深度、预算和定位信息。
- **验证**：用 `read`/`query` 读回边和引文；固定 revision 的证据不要改写成 live 引用。遍历结果受预算限制，须检查 `truncated`。

## 5. 推理与公式

```sh
$FB infer rain --impact --budget 100
$FB reason --budget 100 --json
$FB eval '@rain.value * 2'
$FB render note
$FB read note --trace
```

- **用途**：`infer` 做有界逆向、对称、传递链接或影响遍历；`reason` 计算有界 RDFS/OWL 风格蕴含；`eval` 计算 FEL 并返回 provenance；`render` 计算 Markdown 但不改源文件；`read --trace` 展开公式依赖。
- **输入**：节点/表达式、推理方向和预算。FEL 只允许受限十进制算术、字段引用和已定义函数，不执行通用代码。
- **验证**：确认推理结果带解释/预算信息；推理和搜索都不会隐式写入 canonical facts。用 `check` 检查公式与引用。

## 6. 历史、快照、删除与恢复

```sh
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline
$FB revert rain 1 --expected 2
$FB delete rain --expected 2
$FB recover rain
$FB reindex
```

- **用途**：`history` 列出不可变 revisions（含 tombstone）；`diff` 比较两个 revision；`snapshot` 命名最近提交序列；`--as-of` 在历史边界读取；`revert` 把选定 live revision 追加为当前版本；`delete` 追加 tombstone 并清理受管文档；`recover` 恢复已删除节点及文档；`reindex` 重建文档路径索引。
- **输入**：实体、revision、快照名及最近读到的 `expected` revision。`valid_time` 是 Observation 时间，不等同于 `--as-of`。
- **验证**：每次写操作后用 `read`/`history` 读回；冲突时重新读取并明确选择，不强行覆盖。`reindex` 不应改变 revision；这些操作不会联网刷新外部数据。

## 7. 只读视图与 Connector 资源

```sh
$FB view-schema relation --json
$FB view-query relation --limit 20 --budget 100 --json
$FB connector-describe --json
$FB connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
$FB fetch resource-id --max-bytes 100000
```

- **用途**：`view-schema`/`view-query` 查询 allowlisted 只读视图；`connector-describe` 描述内置 SQLite 的有界 schema；`connector-query` 执行有预算的只读 `SELECT`；`fetch` 读取经 hash 校验的已登记资源字节（base64）。
- **输入**：视图名、只读 SQL、行/字节预算或资源 ID。
- **验证**：确认输出的预算、截断和 hash 信息；这些结果是投影，不会写成事实。不要把 Connector 当成第二事实存储。

## 8. 导出、OKF、PDF 与呈现

```sh
$FB rdf-export --json --namespace https://example.org/factbase/
$FB rdf-export --json --namespace https://example.org/factbase/ --include-body
$FB okf-catalog bundle/
$FB okf-import bundle/
$FB okf-export bundle/ --help
$FB pdf --help
$FB present --help
$FB render note
```

- **用途**：`rdf-export` 导出当前快照的有界 Turtle；`okf-catalog` 检查 OKF 元数据、链接、信任和新鲜度；`okf-import` 导入版本化源节点；`okf-export` 原样导出已导入 bundle 或发布当前节点；`pdf` 检查 PDF 页面或复核映射 claim；`present` 用 output/context 模板呈现有界快照投影。
- **输入**：输出 namespace、bundle 目录、PDF/模板参数；具体字段以各命令 help 为准。
- **验证**：RDF 输出中的 `losses` 必须审阅；导入/导出不执行 Python 元数据；呈现和渲染不应修改源事实。

## 9. 插件与安全资源

```sh
$FB plugin-list
$FB plugin-register --path plugin.json
$FB plugin-register --manifest '{"id":"local","kind":"reasoner","transport":"stdio"}'
$FB plugin-remove local
$FB --safe check
```

- **用途**：`plugin-list` 查看仓库声明；`plugin-register` 校验并持久化 manifest；`plugin-remove` 删除声明；`--safe` 绕过本地扩展以便安全检查。
- **输入**：manifest 文件或 JSON，至少包含 `id`、`kind`、`transport`；支持 kind `mcp`、`http`、`reasoner`、`visualization`，transport `stdio`、`http`。
- **验证**：重新运行 `plugin-list`，确认声明已写入 `.factbase/plugins.json`。注册不会安装包、启动进程、认证或健康检查服务；扩展仍以当前用户权限运行。

## 10. 原子应用与批量边界

```sh
$FB apply '{"operation":"put","params":{"type":"observation","name":"rain","content":{"value":"15"},"expected":0}}'
$FB apply --help
```

`apply` 以一个完成的 `put` 或 `relate` 参数对象原子执行操作。自动化前必须用 `apply --help` 和 `schema --json` 核对 payload；执行后用 `read`/`history` 读回目标，确认 revision 和内容。

## 参考边界

CLI 是 Factbase 应用语义的适配器。Python SDK/API/MCP 的接口请分别查阅 [SDK 参考](../references/sdk_CN.md) 与仓库对应参考文档；本指南不复制这些 API 的参数清单。Factbase 当前不提供托管 HTTP/MCP 服务、完整 OWL-DL、完整 SHACL、SPARQL 执行、静默外部刷新或自动冲突裁决。
