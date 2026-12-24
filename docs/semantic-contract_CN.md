# 语义契约

[English](semantic-contract.md) · [架构](architecture_CN.md) · [操作参考](../references/api-reference.md)

本契约说明调用方能保存什么、如何理解返回值，以及哪些判断由使用 Factbase 的项目负责。

## 身份与历史

- **实体和关系**。实体是节点的领域值，节点有不可变修订。关系是主语、谓词和宾语 ID 组成的当前有向三元组。用 `add` 和 `remove` 增删关系，用 `triples`、`subjects`、`predicates` 和 `objects` 查询当前图。读取历史节点时不附加当前三元组。
- **资源**。`register` 原位登记 Markdown 和已声明的 Python 文件。路径、别名和名称可解析为 ID。`ObjectRef` 可用 `factbase://ID#REV` 固定节点修订。定位符指向来源内的页码、行号、字符偏移或引文。
- **存储**。一次写入使用一个事务。`expected` 用于检测修订冲突。删除会留下墓碑。项目文件和 `.factbase/facts.sqlite` 应一起备份，数据库保存节点修订和 RDFLib 当前图。

## 证据与计算

断言记录陈述，观测记录测量值。观测应保留主体、期间、单位、适用的币种和证据。精确数值使用十进制字符串或 `Decimal`。派生观测保存 [FEL 表达式](formulas-fel.md)。需要复算时应固定输入修订。

`cite` 登记来源位置，不抓取网址内容。`check` 能发现引用断裂、内部引文不符、文件漂移和约束错误。来源评估、冲突裁决和换算由使用方负责。可参考[从财报观测追溯证据](../references/research-workflow.md)。

## 渐进式披露

`ls` 浏览已登记目录。`find` 和图查询命中的节点返回已存元数据、自定义属性和一页直接相连的边。相邻节点只显示 ID。命中项和边分别按各自的 `next_offset` 翻页。`full-text-search` 返回带定位符的片段。用 `read` 读取内容和直接关系。

`discover` 和 `view-query` 只返回所选视图允许的字段。判断结果是否完整时，留意各操作的深度、行数、字节数和时间预算，检查 `truncated`、`missing` 和 `unindexed`。

## 适配器边界

| 组件 | 职责 |
| --- | --- |
| 应用服务 | CLI 和 SDK 共用操作定义和分发。外部适配器负责 HTTP API 和 MCP 托管。 |
| 本体与 RDF | 本地定义约束节点和谓词。Turtle 仅作为内部投影。OWL 推理、SHACL、SPARQL 和联邦查询交给[外部系统](ontology-comparisons.md)。 |
| 向量候选索引 | 提供可选召回。把候选写成事实前应先复核来源。 |
| 连接器 | 提供有预算的只读投影。结果只有经过显式写入才会持久化。 |
| OKF 提供方与项目扩展 | 受信代码以当前权限运行。`--safe` 跳过项目扩展。只有实时 `read` 才会执行已登记的 Python 实体。 |
