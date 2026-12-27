# 普通 Wiki、Wikibase、Wikidata 与 Factbase

[知识模型选型](ontology-comparisons_CN.md) · [English](comparison-wikibase-wikidata.md)

## 核对一篇文章

多人合写公司简介，用普通 Wiki 就能追踪措辞变化。把 Alder 的成立日期改为 2019 年 4 月 18 日后，在 [MediaWiki 页面历史](https://www.mediawiki.org/wiki/Help:History)里对比两次修订，就能看到原来写着 4 月 11 日的那句话。旧脚注指向的网页却可能已经改成 4 月 18 日。要保留当时的依据，脚注应指向[来源页的指定修订](https://www.mediawiki.org/wiki/Help:Permanent_link)或存档副本。

## 逐条核对陈述

团队要自定条目和属性、协作编辑每条陈述，适合自建 [Wikibase](https://www.mediawiki.org/wiki/Wikibase/DataModel/Primer)。Wikidata 提供公开条目和共享标识符，收录受[关注度规则](https://www.wikidata.org/wiki/Wikidata:Notability)约束。下面借用它的词表说明，虚构的 Alder 留在本地项目中。

- **值**。Wikidata 的[成立时间属性](https://www.wikidata.org/wiki/Property:P571)记录实体开始存在的时间。两份简介说的是同一次成立事件。
- **限定符**。用[限定符](https://www.wikidata.org/wiki/Help:Statements)说明陈述的适用范围，例如仅涉及某个部门。编辑者何时改正日期，查编辑历史即可。
- **参考资料与等级**。4 月 18 日这条陈述引用更正后的简介。有出处且值得保留的误报可单列为 4 月 11 日，附上原始出处，标为[弃用等级](https://www.wikidata.org/wiki/Help:Ranking)并注明原因。等级无法说明编辑先后。

在 [Wikidata 查询服务](https://www.wikidata.org/wiki/Wikidata:SPARQL_tutorial)中，直接查 `wdt:P571` 会漏掉已弃用的值。要查仍保留的不同说法，沿 `p:P571` 找到各个[陈述节点](https://www.mediawiki.org/wiki/Wikibase/Indexing/RDF_Dump_Format)，再读日期 `ps:P571`、等级 `wikibase:rank` 和已有的参考资料 `prov:wasDerivedFrom`。已被覆盖的旧值要回到条目历史中查。

## 保存本地研究依据

在 Factbase 中，把陈述单独建成节点，用字段记录适用范围，沿[固定引用](ontology-comparisons_CN.md#复核本地陈述)查回 4 月 11 日的原句。需要关联公开条目时，另存 Wikidata ID，再决定哪些有依据的陈述适合发布。[披露文件示例](../references/modeling/research-workflow.md)展示了如何从观测值追到原文。
