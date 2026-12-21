# Factbase 架构

Factbase 从存储到适配器使用同一语义模型。每个知识实体都是 **Node**（持久化的 `store.Node` 包络，以及领域层的 `Entity`/`KnowledgeObject` 视图）。**Relation** 通过 `ObjectRef` 连接 Node；**Locator**（Python 中为 `ObjectRef`） 是 `factbase://ID#REV` 稳定定位符，在需要身份和可选修订时使用。

## 分层

| 层 | 职责 | 不负责 |
|---|---|---|
| 内容与资源 | Markdown、结构化值、登记文件、表示形式、hash 和定位 | 决定应用工作流 |
| Locator/ObjectRef | 类型化知识对象、有向边、来源/证据关系、稳定身份 | 事务或传输 |
| Store 与 Revision | SQLite 持久化、追加式不可变修订、快照、墓碑、索引、原子替换、读回校验 | 解释领域策略 |
| 应用服务与操作协议 | `Factbase`/`dispatch`、操作校验、中间件、事务、序列化和写后核验 | 为各适配器重做领域模型 |
| 检索与推理索引 | 精确/模糊搜索、可选向量候选召回、图遍历、有界 RDF/RDFS/OWL 推理 | 把候选或蕴含当成未经核验的事实 |
| 适配器 | 当前 CLI 和 SDK；未来 HTTP/MCP host 只能转换 I/O | 重写领域逻辑或事务语义 |

依赖方向向内：适配器 → 应用服务 → 检索/领域/存储。Provider 和 Connector 是基于同一模型的应用级集成。观测、来源、证据是由 Node 和 Relation 组合出的应用扩展，不是独立存储子系统。`cite` 记录来源关系/引用，`observe` 给 Node 增加时间、质量和来源字段。

## 写入与读取

写入从操作进入，经 `Factbase` 校验，由 `Store` 作为新 Revision 提交，并在返回结果前读回。读取先解析 Locator/ObjectRef，选择当前 revision 或显式 snapshot，再按渐进披露规则返回。搜索和向量召回只返回有界投影或候选及诊断，不替代 canonical Node，也不会静默写入事实。

## 有意边界

SQLite 是当前 Store 实现，不是语义模型。RDF/Turtle 和有界推理是索引/导出，不是第二事实库。Embedding provider 是可选外部依赖；没有 provider 时语义搜索不可用。HTTP/MCP 托管服务、完整 OWL-DL/SHACL/SPARQL、联邦、权限、自动单位换算和冲突裁决不在本仓库范围内。

权威操作面始终是 `schema --json` 和各命令的 `--help`。`SKILL.md` 描述 Agent 使用流程；`AGENTS.md` 描述工程约束和验证要求。
