---
id: observation_types_index
rdfs:label: 观测类型目录
rdfs:comment: 收录数值与金额的类型定义。按测量对象选择字段，写入前核对来源的期间和单位。
---
# 观测类型

## 选读

- [数值观测](Observation.md)（`numeric_observation`）用于降水量、产量、时长等。普通测量只需这一份定义。
- [金额观测](MoneyObservation.md)（`money_observation`）用于收入、成本等。除数值观测的字段外，还要记录币种，可补充会计口径。

## 写入约定

- 在项目中查看并按需编辑文件。先登记 `types/Observation.md`，要记录金额再登记 `types/MoneyObservation.md`。改动父类型 ID 时一并调整子类型的 `rdfs:subClassOf`。
- 每个数值用 `write` 写成一条记录，保留来源的精度和单位。用 `--dcterms-references` 固定原文所在节点及其修订，`locator` 记录原表位置。来源未披露数值时，等取得依据再建记录。
