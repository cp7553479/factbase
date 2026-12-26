---
id: money_observation
rdf:type: owl:Class
rdfs:label: 金额观测
rdfs:comment: 记录带币种和计量单位的原始金额，按披露情况补充会计口径。
rdfs:subClassOf: [numeric_observation]
fields:
  currency:
    type: text
    required: true
    meaning: 金额所属币种，按项目约定填写货币代码
  accounting_basis:
    type: text
    meaning: 来源披露的会计准则、合并范围或确认口径
---
# 金额观测

继承[数值观测](Observation.md)的主体、指标、期间、数值和单位。主体填报告主体，单位照录表头，币种单独填写。

| 来源写法 | value | currency | unit |
| --- | --- | --- | --- |
| 人民币 120.00 元 | `"120.00"` | CNY | 元 |
| 人民币 12.50 万元 | `"12.50"` | CNY | 万元 |
| 45.00 百万美元 | `"45.00"` | USD | 百万美元 |

核对原表和附注后再比较金额。币种代码和单位的搭配由项目核对，Factbase 不做换算。
