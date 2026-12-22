# Factbase 架构与语义模型

Factbase 是一个本地优先的知识层。它的规范状态是由 Node 和 Relation 构成、由同一个 Store 保存并带有修订历史的图。CLI 和 Python SDK 使用同一组应用操作；它们是适配器，不是两套领域模型。

本文描述当前仓库中的实现。可执行的操作契约以 `schema --json` 和各操作的 `--help` 为准；本文解释概念及边界。

## 1. 模型总览

- **Node** 是持久化的知识单元。它有稳定的 `id`、当前修订号、类型、名称、结构化内容或文本/文件表示、可选元数据、可选 `confidence`，以及直接表达为 `status=deleted` 的删除状态。`store.Node` 是持久化包络；普通节点在 Python 领域层表现为 `Entity`。
- **Relation** 是一个独立存储、独立修订的有向类型边。它具有 source 和 target 两个 `ObjectRef`、关系类型、可选内容、证据、有效期、category 以及可选 `confidence`。虽然 Entity 可以提供便捷的关系数据，Relation 不是 source 节点上的普通字段。
- **ObjectRef** 是端点引用：对象 ID 加可选的固定修订号。规范外部定位符是 `factbase://ID#REV`；省略修订号表示当前对象。路径、别名和元数据 ID 是解析输入，不是另一套身份。
- **Revision** 是某个 Node 或 Relation 的不可变版本。写入追加修订；更新使用乐观锁 `expected`；删除追加墓碑；恢复和回退都追加新修订，不改写历史。

可以这样区分：Node 和 Relation 是语义对象；ObjectRef 标识它们；Revision 使历史可定位；Store 使状态持久化。

## 2. 所有权与依赖方向

实现中的依赖方向向内：

```text
CLI / SDK 适配器
        |
Factbase 应用服务与 dispatch
        |
操作、校验、事务、中间件、写后读回核验
        |
Node / Relation / ObjectRef 领域值
        |
Store、修订、已登记表示、可重建索引
```

源码目录按同一组所有权边界组织：

```text
factbase_cli/
├── runtime/        操作规格、dispatch、事务、信任加载
├── operations/     按职责分组的应用操作和共享写入辅助逻辑
├── persistence/    数据库索引结构
├── projections/    搜索、导航、视图、语义召回、文本窗口
├── reasoning/      FEL、图遍历、ontology、规则、蕴含
├── integrations/   OKF、Provider、Plugin、文档、模板、RDF
├── factbase.py     稳定的 Factbase 门面和 SDK 入口
├── application.py  组件注册和受信任应用加载
├── entity.py       领域值
└── store.py        稳定的 Store 入口
```

顶层门面和核心模块继续作为稳定导入边界。具体能力收纳在分组目录中，
由 `Factbase` 负责组合。

`Factbase` 是运行时门面。`OperationSpec` 是可序列化的应用边界：操作名、描述、模式、参数和处理器元数据只注册一次，然后由 dispatch、schema 和适配器共同消费。`Transaction` 在一个连接和快照上提供公开操作边界。写操作在一个 Store 事务中执行，随后读回已提交修订，再返回实体结果。提交后的回调失败以 `CommittedError` 报告；它不会把已经提交的写入伪装成未提交。

适配器只转换输入和输出。当前适配器是 CLI 和 Python SDK。仓库支持 `http`、`mcp`、`reasoner`、`visualization` 的插件清单声明，但注册只校验并保存 JSON 声明，不安装包、不启动服务、不做认证，也不实现 HTTP/MCP 托管。

## 3. Store 与 Revision

`Store` 负责 SQLite 持久化和文件系统边界，包括：

- 追加式 `revisions` 表和不可变修订行；
- 当前行查找、历史读取、snapshot 与 `as_of` 截止点；
- 墓碑、乐观修订冲突、恢复和回退；
- 已登记的 Markdown 和二进制文件表示；
- SHA-256 校验、暂存、原子替换和中断写入恢复；
- 只读会话以及可重建 SQLite/catalog 索引使用的数据库结构。

应用 dispatch 会在提交前为新追加的修订刷新 catalog 投影。Catalog 仍可重建，
不会成为第二个事实来源。

SQLite 是 Store 的当前实现，不是语义模型。已登记文件是 Node 的表示形式。文件字节 hash 与 Node 内容 hash 相互独立。Store 只有在验证已登记 hash 后才读取文件字节；文件缺失或变化时，不会静默把它当作历史内容。

`as_of` 和显式 revision 都是历史选择器。它们冻结选定边界，不刷新 provider，不重新解释动态元数据，也不生成新修订。只有显式 capture/write 操作才能把 live provider 结果变成持久状态。

## 4. 表示形式、Evidence 与引用

Node 内容由可移植的 `Content` 包络表示，可以承载结构化记录、文本/Markdown、精确 decimal、表达式或已登记文件。资源元数据可以包括媒体类型、表示形式类型、locator 元数据和 `derived_from`。这些字段描述内容如何承载，不会创建另一套实体身份。

**Evidence** 是普通的 evidence-kind Node，通过 ObjectRef 引用，并可固定到某个证据修订。校验会确认引用节点确实是 evidence；如果提供 binding，还会核对它与声明的绑定关系。Evidence 可以保存 source、locator、quote/offset 和采集元数据。`cite` 操作记录独立 URL 或固定对象的引用、定位信息和采集元数据，但不会抓取 URL 内容。

Evidence 是已存声明的来源信息，不等于证明外部来源为真。Evidence 也不是 Relation：Relation 可以携带 evidence 引用，而 evidence Node 保存支持材料或引用本身。

Observation、financial observation、derived observation、provider capture 和 review record 都复用 Node、Relation、ObjectRef 与 Revision。它们是应用层数据形状，不是独立存储系统。Observation 保留精确 decimal 字符串以及时间/来源字段；实现不会自动做币种或单位换算、冲突裁决或重新计算。

## 5. Provider 与 Connector

**Provider** 向应用提供表示形式或 live 结果。当前实现中最具体的 provider 路径是 OKF 声明的 Python source：Factbase 读取其元数据，并在显式的超时、行数和字节数限制下执行受信任的本地 provider。`read` 展示 live 结果但不持久化；`capture` 把一次结果物化为新的 `ProviderCapture` Node，并记录 provider ID 和 provider revision。Provider 在当前权限下运行，不是沙箱；加载 provider 不代表外部内容已经被证明为真。

Embedding provider 是更窄的可选接口（`embed(texts)`），只用于语义候选召回。没有 provider 时，`search` 的 semantic scope 不可用。

**Connector** 是面向外部或辅助数据源的、有边界的只读投影适配器。它暴露 manifest 以及有界的 `read`、`describe` 或 `query` 操作。内置 SQLite connector 只接受只读 `SELECT`，返回预算内的行并带有 `truncated` 标记。Connector 不写 Factbase revision，不静默导入事实，也不提供联邦或权限系统。

因此边界是：

| 组件 | 产生什么 | 持久化权威 | 主要限制 |
|---|---|---|---|
| Provider | live 或已捕获的表示/结果 | 只有显式 capture 时由 Store 保存 | 受信任代码、超时、行数/字节数预算 |
| Connector | 外部只读投影 | 外部数据源，而非 Factbase | allowlist/manifest 与行数预算 |
| Embedding provider | 查询/索引使用的向量 | 不代表语义事实 | 可选依赖 |

## 6. Index 与 Reasoner

**Index** 是可重建的投影或缓存。精确搜索、模糊搜索、路径/catalog 索引、视图以及 SQLite 向量表都只是改善查找，不是第二事实库。向量索引保存 `factbase://` 引用、文本、hash、模型/版本元数据和向量。`search` 的 semantic scope 在 `limit` 与 `budget` 内对候选排序；它不会替代 canonical Node，也不会写入检索到的或推导出的事实。

**Reasoner** 根据 canonical graph 以及已声明的 predicate/type 规则产生有界结果。当前操作包括图推理 `infer` 和有深度/预算限制、可选解释的有界 RDFS/OWL 风格蕴含 `reason`。自动边与显式边可区分，也可以重建。蕴含是可解释的读取结果，不是 authored Node，也不会隐式写入。

Factbase 可以导出带显式 loss report 的有界 Turtle 视图。RDF/Turtle 导出、RDFS/OWL 风格规则以及 domain/range 或 provenance 概念的映射属于互操作功能。仓库没有实现完整 OWL-DL 推理、通用 SPARQL 引擎、完整 SHACL 校验或运行时 PROV 行为。

## 7. Operation 与 Adapter 边界

常规路径是：

1. 适配器从已注册的 `OperationSpec` 选择操作。
2. `dispatch` 校验参数，打开读或写 Store 会话，并运行中间件/策略钩子。
3. 处理器通过现有事务边界读取或改变 Node 和 Relation。
4. 写操作运行图/完整性检查，以追加方式原子提交 revision 和文件变化，并执行写后读回核验。
5. 适配器序列化结果，保留适用的 `limit`、`depth`、`budget`、`offset`、`next_offset`、`truncated`、`missing`、`unindexed` 等有界诊断。

发现和搜索默认返回紧凑投影。深层字段、正文、证据、trace 和资源必须显式 read/fetch/expand。缺失的可选字段保持缺失；适配器不能自行发明占位值或第二份契约。

## 8. 明确不在范围内

本仓库不是托管 HTTP/MCP 服务、联邦数据库、权限系统或完整语义网引擎。HTTP/MCP 插件清单只是声明。完整 OWL-DL、SHACL、SPARQL、PROV 运行时语义、自动单位换算、网络 URL 抓取和自动冲突裁决都不在已实现核心中。

新增能力应继续复用 Node、Relation、ObjectRef、Store/Revision、OperationSpec 和现有适配器边界，而不是引入新的身份、持久化或事实层。
