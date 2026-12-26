---
id: tech_company_metrics_index
rdfs:label: 财务指标目录
rdfs:comment: 核对指标口径、报告主体、期间、单位和披露依据。原表留在来源端。
---
# 财务指标目录

## 选读

先按[财务指标](../types/metric.md)的名称和口径找定义，再按主体、期间及合并范围选观测。要核对报表或审计意见读[文献](../entities/documents/README.md)，要定位表格和脚注查[来源](../sources/README.md)。

## 写入约定

- 清单按相对路径或 ID 写指标含义及与近似项目的差别，正文说明纳入范围、扣除项和例外。定义可单独登记，未披露数值时保持未知。
- 单项观测需要独立引用时，用 `write` 记录 `subject`、`period`、`value` 和 `unit`，按适用情况补 `currency` 与 `accounting_basis`。数值用十进制字符串，保留原有精度、正负号和数量级。数据所属期间与披露日期分别记录。
- 用 `write` 的 `--dcterms-references` 固定报表版本、表行、列和脚注所在的来源修订，`locator` 记录位置。用 `reports_metric` 从披露方或文件指向指标。调整口径、推算方法和原始披露分开记录，清单不复制原表或写入比较结论。
