---
id: guide_finance
rdfs:label: 财务口径
rdfs:comment: 按报表、附注和分析维度查披露范围、确认条件与可比性。
---
# 财务口径

- 报表列示和重分类按 `facts/finance/statements/` 下的 `income/`、`balance-sheet/`、`cash-flow/` 归档。查期间数值用[动态指标](../../metrics/README.md)。
- 附注按事项命名，如 `facts/finance/notes/revenue/recognition.md`。合并范围用 `consolidation/`，税项用 `taxes/`，并购用 `acquisitions/`。附注编号写在出处里，跨年改号仍可按事项查找。
- 客户集中度和费用归属分别看 `facts/finance/analysis/concentration/` 与 `facts/finance/analysis/expenses/`。注明分母、币种、单位和统计范围。审计意见放在 `facts/finance/audit/`。

下一期只增加观测值时，沿用[财务库](../../database/README.md)的指标定义。政策变更时记录适用日期和新依据，保持旧期间的引用可回读。
