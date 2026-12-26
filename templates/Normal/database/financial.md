---
id: financial
rdf:type: fin:Database
rdfs:label: 财务披露库
rdfs:comment: 按公司、期间和口径保存财务报表、文字披露及其更正记录。
---
# 财务披露库

项目内的 `database/financial.sqlite` 保存原始披露和独立的计算记录。沿“查询财务库”的入边打开三表、文字披露或净利率。查看具体数字时，按观测 ID 和修订号核对原页、表格和单元格。

本节点的修订只固定这份说明。数据库的历史由披露记录和计算输入版本确定。
