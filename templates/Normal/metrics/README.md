---
id: guide_metrics
rdfs:label: 动态指标
rdfs:comment: 按报表、附注分项或计算口径选择可按期间读取的指标。
---
# 动态指标

| 查询 | 项目路径示例 |
| --- | --- |
| 利润表收入 | `metrics/statements/income/revenue.py` |
| 期末应收款 | `metrics/statements/balance-sheet/assets/receivables.py` |
| 经营活动现金流 | `metrics/statements/cash-flow/operating/net_cash.py` |
| 收入分项与合同义务 | `metrics/notes/revenue/`、`metrics/notes/commitments/` |
| 非通用会计准则调节、季度变动 | `metrics/analysis/non-gaap/`、`metrics/analysis/quarterly-drivers/` |

先查[财务库已有视图](../database/README.md)。独立指标用带 `FACTBASE_ENTITY` 声明的 Python 文件，名称体现计量对象，期间通过参数选择。新增季度沿用同一文件。读取前用 `read ID --raw` 查看参数和单位，确认代码可信后再传入 `--params`。原表横杠与数值零分开处理。
