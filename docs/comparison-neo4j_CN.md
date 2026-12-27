# Neo4j 与 Factbase

[知识模型选型](ontology-comparisons_CN.md) · [English](comparison-neo4j.md)

查询要跨过多条关系，途中还要按关系属性筛选时，适合用 Neo4j。在[属性图](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/)中，成立日期可以放在公司节点上，持股起始日和比例可以放在持股关系上。直接覆盖公司节点的成立日期，日后就无法从这个字段追查旧日期的出处。

## 查出受更正影响的陈述

把陈述和来源的每次修订分别建成节点。下面的模型由应用定义，原文保存在 `SourceRevision` 节点上，行号放在 `CITES` 关系上。Alder 更正成立日期后，保留两条引用路径。

| 陈述修订 | 成立日期 | 引用位置 |
| --- | --- | --- |
| `alder_founding#1` | 2019-04-11 | `founding#1` 第 1 行 |
| `alder_founding#2` | 2019-04-18 | `founding#2` 第 1 行 |

用 [Cypher](https://neo4j.com/docs/cypher-manual/current/clauses/match/) 从被更正的原句反查。其他公司若也有陈述引用同一行，查询会一并返回。

```cypher
MATCH (company:Company)<-[:DESCRIBES]-(c:ClaimRevision)
      -[r:CITES]->(s:SourceRevision {id: 'founding#1'})
WHERE r.line = 1
RETURN company.id, c.id, c.date, s.text
```

Alder 这一行显示 4 月 11 日。要只查仍在使用的陈述，应用可以从每条陈述连一条 `CURRENT` 关系到当前修订，更正时更新指向，查询时再匹配这条关系。

## 在 Factbase 保留原始依据

查当前关系、限定范围遍历、找最短路径，分别用 Factbase 的 `triples`、`trace` 和 `path` 即可。[本地图谱](architecture_CN.md#关系图)中，`add alder_founding describes alder` 写入的关系没有属性和修订历史。CLI 读取指定修订时不会附上今天的关系。

需要用 Cypher 联查时，可自行编写导入程序，按 Factbase 的修订和引用建立上述路径。跨项目导入时，把项目标识纳入修订键。要还原陈述当时关联的公司，需在写入时记录这项归属，不能从今天的 `describes` 关系倒推。
