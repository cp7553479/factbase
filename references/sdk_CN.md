# Python SDK、应用服务与适配器边界

[English version](sdk.md) · [语义契约](../docs/semantic-contract_CN.md)

本文说明当前已实现的 Python SDK 和共享应用边界；不把 HTTP 或 MCP 服务写成现有能力。HTTP/MCP 的边界与插件方向见文末。

## 当前 Python SDK

`fb-cli` 提供 `factbase_cli` Python 包。用 `Factbase(project)` 指向本地项目，首次使用先调用 `init()`。需要本地 Git 时可调用 `init(git=True)`，它只尝试 `git init` 并记录结果，不管理 Git 后续操作。SDK 与 CLI 读写同一份本地 SQLite/项目文件状态。核心对象包括 `Entity`、`Relation` 和 `ObjectRef`。

SDK 当前可以创建并版本化实体、关系、观测、Markdown 文档和证据；读取对象；搜索和发现有界投影；检查变更记录、依赖和诊断；计算/渲染 FEL；执行有界图操作；查询只读 Connector 投影。可选语义搜索只返回有预算的候选，不写入事实。Markdown 文件路径由 `write` 绑定并由 Store 校验。

关键语义如下：

- `Factbase.get` 返回存储对象；`Factbase.read` 按快照读取/渲染，并支持显式深读。
- 写入保留对象 `id`，使用 `rev`/expected revision 做乐观并发检查；写入后应读取提交后的修订。
- `ObjectRef(id)` 跟随所选快照；`ObjectRef(id, rev)` 固定修订。`as_of` 选择修订或快照，不等于观测的 `valid_time`。
- 实体 `content_hash` 描述规范化知识内容；文件资源的 `sha256` 描述原始字节。精确值使用 `Decimal`，`float` 会被拒绝。
- `search` 默认精确匹配，`fuzzy=True` 才启用模糊匹配。`discover`、`view_schema`、`view_query` 是有界只读视图。紧凑结果只含已有短字段（`name`、可选 `description`、`summary`、`keywords`、`aliases`、`url`、`id`、`type`、`ref`）；缺失字段保持缺失，正文必须通过 `read` 明确读取。
- `register` 登记声明了字面量 `FACTBASE_ENTITY`（`name`、`description`、`url` 均可省略或留空）的 Python 知识实体。只有实时 `read(id, params=...)` 会在子进程中执行 `get(context, params)`，受 `timeout`、`max_rows`、`max_bytes` 约束；`search`、`list`、`raw=True`、`rev`、`as_of` 与 `--safe` 都不执行。稳定引用为 `factbase://ID#REV`。
- `observe` 保存原始观测，`derive_observation` 单独保存 FEL 派生观测。Connector 结果是有界投影，不会自动持久化。

## 如何查操作契约

`Factbase` 中标记 `@operation` 的方法定义公开操作面。CLI 与 SDK 共用这些操作规格；不要从示例或某个适配器的参数写法推导第二套 API。

精确的操作名、参数、默认值、模式和 JSON 形状，以当前安装/检出的程序为准：

```sh
$FB schema --json
$FB <operation> --help
```

`schema --json` 是机器可读的操作清单，相关 `--help` 是参数级契约。需要解释边界时，以 `fb-cli/src/factbase_cli/factbase.py` 的源码行为为准。调用方应保留 `limit`、`offset`、`next_offset`、`budget`、`truncated`、`missing`、`unindexed` 等有界诊断；检查这些字段前不要声称结果完整。

## 共享应用服务与适配器

`Factbase`/dispatch 是统一应用边界，负责 Store、修订、快照、文件登记、索引以及事务/提交后读回规则。实体和关系仍是领域对象；观测、证据、资源、视图和有界推理都是同一模型上的操作。CLI 命令和 Python 调用是这个服务的两个适配器，不是两套独立领域模型或事务系统。

适配器可以转换输入和序列化输出，但必须保留操作身份、修订/并发检查、显式预算、渐进式披露、缺失字段行为、有界诊断以及写入提交/读回语义。不得发明占位符、静默抓取 URL、把 Connector 行/向量候选/FEL 结果当成原始事实，或增加平行的持久化/真相层。

`.factbase/app.py` 中的扩展以当前进程权限运行，没有沙箱隔离。审阅代码后执行 `fingerprint`，再执行 `trust DIGEST`；源码变化会使信任失效。`--safe` 会跳过扩展。

## HTTP 与 MCP 边界

当前仓库没有托管 HTTP 服务、MCP Server、网络 API、认证层、进程启动器、健康检查、联邦或 Postgres 后端。可信扩展位于 `.factbase/app.py`，使用当前进程权限运行；`--safe` 会跳过扩展。

因此 HTTP/MCP 目前只是未来的宿主适配器或插件方向。若未来宿主增加它们，应暴露现有操作规格并调用同一应用服务，保持上述 SDK/CLI 语义。传输、认证、生命周期、权限、序列化策略和部署由宿主负责。在实现与测试出现前，不要记录 endpoint、MCP tool、schema 或可用性承诺。

语义模型与非目标见[语义契约](../docs/semantic-contract_CN.md)和[架构说明](../docs/architecture_CN.md)。
