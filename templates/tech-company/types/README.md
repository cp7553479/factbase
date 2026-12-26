---
id: tech_company_types_index
rdfs:label: 科技公司类型目录
rdfs:comment: 按对象身份选择业务类型，查看继承、字段和独立的关系依据。
---
# 科技公司类型目录

## 业务层级

[知识对象](knowledge_item.md)（`knowledge_item`）是业务根。下表左列为直接子类型，右列为下一层。按对象本身选择最具体的类型，兼任的角色和参与的事项通过[关系](../predicates/README.md)表达。

| 直接子类型 | 细分类型或选用条件 |
| --- | --- |
| [组织](organization.md) | [公司](company.md) |
| [人物](person.md) | 人物身份与任职记录分开 |
| [产品](product.md) | [模型](model.md)、[模型系列](model_family.md)、[产品方案](plan.md) |
| [分发渠道](channel.md) | 获取产品的入口 |
| [概念](concept.md) | [协议标准](protocol.md)、[法律组织形式](legal_form.md) |
| [信托](trust.md) | 具体信托安排 |
| [事件](event.md) | 可独立定位的行动或变动 |
| [文献与制度文件](document.md) | 需要查阅内容或沿用版本的文件 |
| [财务指标](metric.md) | 披露口径或单项观测 |

[关系依据](relation_evidence.md)在业务根之外，按三个精确 ID 查证。每条依据还要填写 `as_of`、`date_role` 和 `epistemic_status`，并引用来源修订。原文定位见[来源目录](../sources/README.md)。

## 写入约定

- 在项目根目录用 `register types --recursive` 一次登记这些声明。只选部分文件时，先登记所需的父类型。业务字段均可选，按来源填写。是否建某类实体取决于研究问题和材料。
- 按类型 ID 查看声明，按实例 ID 用 `read` 加 `--view types` 查实际继承的字段。修改父类型后，按层修订需要采用新定义的子类型和实例。未改动的文件重登会保留原修订。
- 新增类型时，在本表补充上位类型和选用条件。文件头用 `rdfs:subClassOf` 声明父类型，`fields` 只写同类对象共用的字段规则。
