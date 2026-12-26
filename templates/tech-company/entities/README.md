---
id: tech_company_entities_index
rdfs:label: 科技公司实体目录
rdfs:comment: 从主体、产品、技术、治理、事件和文献选择条目。财务口径和原始材料另存。
---
# 科技公司实体目录

## 选读

- [公司与组织](organizations/README.md)核对主体身份及职责，[人物](people/README.md)核对个人身份和任职线索。
- [产品与渠道](products/README.md)查可用产品、模型、方案与接入方式，[技术概念](concepts/README.md)查实现原理和协议边界。
- [治理](governance/README.md)查法律形式、授权和公益目的，[事件](events/README.md)查何时宣布、实施或完成。
- [文献与制度文件](documents/README.md)查文件规定或描述了什么，[财务指标](../metrics/README.md)查口径和观测，[原始来源](../sources/README.md)核对原文。

## 写入约定

先按名称和别名定位候选，核实身份后复用 ID。新条目在文件头写独立的 `id`、`rdfs:label`、[类型](../types/README.md)和一句说明对象及适用范围的 `rdfs:comment`。按需用 `as_of` 记录资料对应的时间，用 `epistemic_status` 保留陈述的确定程度。正文按陈述标明[出处](../sources/README.md)，独立对象间的联系按[谓词](../predicates/README.md)登记。

新增或移动条目时，在直属目录的选读清单补上相对路径或稳定 ID，写一句能回答的问题和区分同类对象的条件。重登条目和目录 README 后，用 `ls /files/entities` 浏览。清单只引导选读，研究结论和原始数表留在各自的工作材料里。
