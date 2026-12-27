# 知识模型选型

[English](ontology-comparisons.md)

[快速开始](../README_CN.md#快速开始)里，Alder Optics 的公司简介把成立日期从 2019 年 4 月 11 日更正为 4 月 18 日。研究者随后才更新陈述。选型时，先看两次修改后读者要查什么。

| 读者的任务 | 优先考虑 |
| --- | --- |
| 对照页面修改前后的措辞 | [普通 Wiki](comparison-wikibase-wikidata_CN.md) |
| 协作维护多条陈述，按限定条件和来源查询 | [Wikibase 或 Wikidata](comparison-wikibase-wikidata_CN.md) |
| 从本地旧陈述查回当时引用的原句 | [Factbase](#复核本地陈述) |
| 按节点和关系的属性筛选路径 | [Neo4j](comparison-neo4j_CN.md) |
| 用 SPARQL 联查多个数据集，按共享词表和规则推理 | [RDF 系统](comparison-rdf-systems_CN.md) |

## 复核本地陈述

在快速开始的临时项目中更正陈述后，依次执行以下命令。

```sh
"$FB" read alder_founding --field date
"$FB" read '@alder_founding#1' --field date
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

前两条命令分别读出 `2019-04-18` 和 `2019-04-11`。第三条查到旧陈述引用了 `founding#1` 正文第 1 行。最后一条按查询结果打开原文。陈述和来源各自编号，不能用陈述的修订号推算来源的修订号。

Factbase 适合能把 Markdown 文件和 `.factbase/facts.sqlite` 一起保存的本地项目。登记原文时保存正文，写入陈述时固定引用。原句是否足以支持这个日期，仍由复核人判断。

## 约束与检查

用[类型和谓词节点](../references/modeling/knowledge-modeling.md)定义字段和关系。执行 `read alder_founding --view types` 可查看陈述绑定的类型定义。示例中的 `claim` 没有必填字段。要强制填写日期，需在类型中将该字段设为必填。

定义域和值域用于推断类归属，[SHACL](../references/sdk/vocabulary.md) 用于校验显式数据。`check` 检查整个项目。`add` 写入当前关系，不产生节点修订。详见[语义契约](semantic-contract_CN.md)。
