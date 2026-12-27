# RDF 系统与 Factbase

[知识模型选型](ontology-comparisons_CN.md) · [English](comparison-rdf-systems.md)

多个应用需要通过 SPARQL 查询同一组标识符和谓词时，适合用 RDF 系统。合并数据前先约定“成立”的含义。推理规则可以推断 Alder 属于公司这一类，两个日期各有什么依据仍需查原文。

## 查询历次发布的数据

在同一张图里直接替换 `ex:alder ex:foundedOn ?date` 的宾语，原来的日期就查不到了。一种做法是每次发布保留一张命名图，在图中用陈述资源把日期、来源修订的 IRI 和行号连在一起。发布程序负责保留可访问的原文，并防止旧图被覆盖。

```sparql
PREFIX ex: <https://example.org/>
SELECT ?release ?date ?source ?line WHERE {
  GRAPH ?release {
    ex:alder ex:foundingClaim ?claim .
    ?claim ex:date ?date ; ex:source ?source ; ex:line ?line .
  }
}
```

载入两张图后，这条 [SPARQL 查询](https://www.w3.org/TR/sparql11-query/#queryDataset)会分别列出 2019 年 4 月 11 日和 18 日及各自的来源。打开前一份简介的第 1 行，就能核对旧陈述。图名本身没有先后顺序，发布方需另行标明当前使用哪张图。

## 选择存储和查询服务

- **[Apache Jena](https://jena.apache.org/documentation/inference/) 与 [Fuseki](https://jena.apache.org/documentation/fuseki2/)** 适合希望自行配置数据集和推理器的 Java 团队。进程内查询可嵌入 Jena，需要通过 HTTP 提供 SPARQL 查询和更新时再部署 Fuseki。
- **[GraphDB](https://graphdb.ontotext.com/documentation/11.1/reasoning.html)** 适合在载入数据时按规则集推导并存储三元组。规划导入时间和存储空间时，要计入推导出的数据。
- **[Stardog](https://docs.stardog.com/virtual-graphs/)** 适合联查需要留在关系数据库中的数据。先为虚拟图配置映射，[推理引擎](https://docs.stardog.com/inference-engine/)可在执行前依据本体改写查询。发布时应为引用的行另存快照，以便外部表更新后复核。

## 从 Factbase 发布

Factbase 将当前关系保存在 `.factbase/facts.sqlite` 的 `triples` 表中。每个会话创建一个 RDFLib `Graph`，通过 Factbase 自己实现的存储适配器复用会话的 SQLite 连接。[Factbase 操作](../references/sdk/api-reference.md)支持[局部推理和 SHACL 校验](../references/sdk/vocabulary.md)。SPARQL 和联邦查询交给外部服务，按项目需要逐条确认引擎支持的推理规则。

在 Alder 示例中，`triples --subject alder_founding --semantic` 返回的 `dcterms:references` 指向 `founding`。这条三元组不含修订号和原文位置。发布程序需按陈述修订读取[固定引用](ontology-comparisons_CN.md#复核本地陈述)，再映射到对应的来源 IRI 和行号。
