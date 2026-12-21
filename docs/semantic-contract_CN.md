# 语义契约

[English version](semantic-contract.md)

本契约定义 Factbase 的最小语义，不要求完整本体，也不要求每个对象都具备来源或人工评审。

## 架构与边界

Factbase 是本地优先、无 UI 依赖的知识层。每个知识实体都是 **Node**；**Relation** 连接 Node，`Locator`（Python 中为 `ObjectRef`）用 `factbase://ID#REV` 标识 Node。`Factbase`/`dispatch` 是应用服务边界，CLI 与 Python SDK 只是适配器；SQLite 负责 revision、快照、文件登记、索引、原子替换和读回校验。Entity/Relation 是领域对象。观测、来源、证据是基于 Node/Relation 的应用扩展，不是独立子系统。OKF provider 扫描 Markdown/Python 元数据但不执行 Python。可选向量搜索只返回有预算的候选；Connector 只读、有预算、保持外部数据原地存放，不会自动持久化查询结果。

标准边界是有限的：实体和关系可映射 RDF/Turtle，类型和谓词可映射 RDFS/OWL；Factbase 提供带可解释蕴含结果的有界 RDFLib/OWL-RL 与 RDFS 推理。domain/range 与来源可映射 SHACL/PROV 概念，但完整 SHACL 验证和 PROV runtime 不在 core 范围内。`search`、`find`、`query` 是受限查找；完整 OWL-DL 推理、SPARQL 执行、HTTP/MCP 托管服务和 Postgres 后端也不在 core 范围内。

### Plugin Manifest / Plugin Registry（插件清单 / 插件注册表）

Factbase 支持声明式、仓库本地的插件声明。注册表位于 `.factbase/plugins.json`，只包含 manifest，不包含知识数据。`plugin-list` 列出声明；`plugin-register --path MANIFEST` 从 JSON 文件注册，`plugin-register --manifest JSON` 注册内联 JSON；`plugin-remove ID` 删除声明。Manifest 必须包含 `id`、`kind` 和 `transport`。支持的 kind 是 `mcp`、`http`、`reasoner`、`visualization`，支持的 transport 是 `stdio`、`http`。这些操作只校验和持久化声明，不安装包、不启动进程、不认证，也不做服务健康检查。Factbase 不实现 HTTP/MCP 托管。

## 核心术语

- **Resource**：可稳定引用的对象，包括实体、关系和文件资源。
- **Entity**：有类型、字段/正文、关系和修订历史的知识资源。
- **Representation**：Markdown、记录、PDF、图片或注册 codec 等载体。实体内容 hash 与文件字节 `sha256` 分开。
- **Assertion/Observation**：人工陈述或带时间/来源的观测；**Derived** 结果保持独立，并可由输入和 FEL 重算。
- **Revision**：追加式不可变修订；`expected` 检测并发冲突，删除写墓碑，恢复产生新修订。
- **Provenance/Audit**：可选来源/定位记录，以及事务、约束、哈希、读回和引用检查；不证明外部世界真实性，也不强制评审。

稳定本地引用为 `factbase://ID#REV`。本地文件 URL 只是实现细节。`valid_time` 表示观测有效时间；`as_of` 选择 revision 或 snapshot，不会刷新或重新解释它。动态元数据只做描述，不触发联网、自动冲突裁决或依赖重算。

## 披露与操作规则

搜索、发现和视图只返回已有的短字段（`name`、可选 `summary`、`id`、`type`、`ref`）及有界诊断；缺失字段保持缺失。`read` 和 `fetch` 才是显式深读。`limit`、`depth`、`budget`、`next_offset`、`truncated`、`missing`、`unindexed` 都是边界的一部分。

所有写入走统一事务并返回读回结果。关系使用 `ObjectRef`；精确值使用 Decimal 或十进制字符串，拒绝 float。公式语言封闭且有界。扩展以当前权限运行，不是沙箱；`--safe` 可跳过扩展。

## 验收矩阵

| 契约 | 最小验收 | 当前状态 |
|---|---|---|
| Resource/entity/representation | 稳定 ID；结构化与文件表示区分；hash 分离 | 已实现 |
| Assertion/observation/derived | 原始与派生值可区分且可追踪 | 当前 observation/FEL 已实现 |
| Revision/dynamic | 追加修订、expected 冲突、固定修订、snapshot/as-of | 已实现 |
| Provenance/audit | 可选证据、内部 quote/offset 检查、事务读回 | 已实现；URL 内容不抓取 |
| 渐进披露 | 短摘要、显式深读、分页诊断 | 已实现 |
| 标准 | 带 namespace/losses 的有限 Turtle 导出 | 已实现；完整引擎不在范围 |
| View/Connector | 只读 allowlist 视图、有界外部投影 | 已实现；无联邦或权限系统 |
| 金融 Observation | Decimal、期间、币种、单位和质量/来源字段 | 测试已覆盖；无自动换算或裁决 |
| 多模态资源 | 字节 hash、表示元数据、定位和派生链 | 表示测试已覆盖 |

当前实现证据位于 `fb-cli/tests/test_architecture_contract.py`、`test_batch_b_observation.py`、`test_batch_c_representation.py`、`test_batch_d_dynamic.py`、`test_batch_e_rdf.py` 和 `test_batch_f_views.py`。精确操作名和参数以 `schema --json` 与各操作 help 为准。