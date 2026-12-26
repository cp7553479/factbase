---
id: numeric_observation
rdf:type: owl:Class
rdfs:label: 数值观测
rdfs:comment: 记录某个主体在一个时点或期间内的指标值和计量单位。
fields:
  subject:
    type: text
    required: true
    meaning: 观测对象，已有节点时填写其稳定 ID
  metric:
    type: text
    required: true
    meaning: 指标名称或项目约定的指标 ID
  period:
    type: text
    required: true
    meaning: 数据所属时点或期间，按来源标明边界
  value:
    type: decimal
    required: true
    meaning: 来源披露的数值，使用十进制字符串保留小数位
  unit:
    type: text
    required: true
    meaning: 原表或原文使用的计量单位
---
# 数值观测

每条记录只写一个主体、一个指标和一个期间。例如甲站在 2025 年 4 月累计降水 15.20 毫米，填 `subject=甲站`、`metric=累计降水量`、`period=2025-04`、`value="15.20"`、`unit=毫米`。

用 `--dcterms-references` 引用原始记录所在的节点和修订，`locator` 写明原表位置。期间按观测时间填写，采集时间另记。
