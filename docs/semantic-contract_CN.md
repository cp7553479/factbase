# 语义契约

[English version](semantic-contract.md)

本契约定义 Factbase 的最小语义，不要求完整本体，也不要求每个对象都具备来源或人工评审。

## 架构与边界

Factbase 是本地优先、无 UI 依赖的知识层。每个知识实体都是 **Node**；**Relation** 用 SQLite 当前图中的三元组连接节点 ID，`Locator`（Python 中为 `ObjectRef`）用 `factbase://ID#REV` 标识 Node。`Factbase`/`dispatch` 是应用服务边界，CLI 与 Python SDK 只是适配器；SQLite 负责 revision、快照、文件登记、索引、原子替换和读回校验。`register` 原位登记 Markdown 和已声明的 Python 文件。节点修订与 RDFLib 三元组共用 `.factbase/facts.sqlite`，应同时备份文件和数据库。观测、来源、证据是基于 Node/Relation 的应用扩展，不是独立子系统。OKF provider 是受信任的适配器；Python 知识实体只在实时 `read` 时执行。可选向量搜索只返回有预算的候选；Connector 只读、有预算、保持外部数据原地存放，不会自动持久化查询结果。

标准边界是有限的：实体和关系可映射 RDF/Turtle，类型和谓词可映射 RDFS/OWL；Factbase 保存并检索这些结构，不要求 OWL 推理引擎。关系查询和有界路径遍历属于核心检索。domain/range 与来源可映射 SHACL/PROV 概念；OWL 推理、完整 SHACL 验证、SPARQL 执行、HTTP/MCP 托管服务和 Postgres 后端属于外部能力或核心范围之外。

### Extensions（扩展）

Factbase 支持通过 `.factbase/app.py` 加载受信任的本地 Python 扩展。扩展使用当前进程权限运行，`--safe` 会跳过扩展。服务托管和插件生命周期声明属于核心之外的职责。

## 核心术语

- **Resource**：可稳定引用的对象，包括实体和已登记的文件。
- **Entity**：有类型、字段或正文以及修订历史的节点。
- **Relation** 由主语、谓词和宾语组成。用 `add`、`remove` 增删关系，用 `triples`、`subjects`、`predicates` 和 `objects` 过滤查询。
- **Assertion/Observation**：人工陈述或带时间/来源的观测；**Derived** 结果保持独立，并可由输入和 FEL 重算。
- **Revision**：追加式不可变修订；`expected` 检测并发冲突，删除写墓碑，恢复产生新修订。
- **Provenance/Audit**：可选来源/定位记录，以及事务、约束、哈希、读回和引用检查；不证明外部世界真实性，也不强制评审。


## 披露与操作规则

`ls` 列出已登记的目录。`find` 和图查询命中的节点包含元数据、自定义属性和一页有向背景边。相邻节点只显示 ID。`discover` 与视图只返回声明的字段，缺失字段保持缺失。`read` 读取正文与直接关系。命中项和背景边分别按各自的 `next_offset` 翻页。判断结果是否完整时，检查 `truncated`、`missing`、`unindexed`、深度和预算。

所有写入走统一事务。节点写入返回已存修订，关系写入返回变更数量。使用 `ObjectRef` 固定节点修订。历史视图不引入当前图。精确值使用 Decimal 或十进制字符串。公式语言封闭且有界。扩展以当前权限运行，不是沙箱；`--safe` 可跳过扩展。

## 验收矩阵

| 契约 | 最小验收 | 当前状态 |
|---|---|---|
| Assertion/observation/derived | 原始与派生值可区分且可追踪 | 当前 observation/FEL 已实现 |
| Provenance/audit | 可选证据、内部 quote/offset 检查、事务读回 | 已实现；URL 内容不抓取 |
| 渐进披露 | 短摘要、显式深读、分页诊断 | 已实现 |
| 标准 | 结构化关系检索和外部互操作边界 | 已实现；完整引擎不在范围 |
| View/Connector | 只读 allowlist 视图、有界外部投影 | 已实现；无联邦或权限系统 |
| 金融 Observation | Decimal、期间、币种、单位和质量/来源字段 | 测试已覆盖；无自动换算或裁决 |
| 多模态资源 | 字节 hash、表示元数据、定位和派生链 | 表示测试已覆盖 |
