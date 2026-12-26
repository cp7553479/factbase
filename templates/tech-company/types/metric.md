---
id: metric
rdf:type: owl:Class
rdfs:label: 财务指标
rdfs:comment: 用于核对财务披露口径或定位单项观测的指标。
rdfs:subClassOf: [knowledge_item]
fields:
  subject:
    type: text
    meaning: 披露所指的报告主体 ID
  period:
    type: text
    meaning: 数据所属时点或期间
  value:
    type: decimal
    meaning: 来源披露的原值，用十进制字符串保留精度
  unit:
    type: text
    meaning: 原表单位及数量级
  currency:
    type: text
    meaning: 金额的原始币种
  accounting_basis:
    type: text
    meaning: 会计口径、合并范围或调整项
---
# 财务指标

按报表项目、主体、期间和口径区分观测。只有定义时保留定义，独立举证的数值按[指标目录](../metrics/README.md)另记。
