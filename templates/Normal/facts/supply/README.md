---
id: guide_supply
rdfs:label: 供应与合同
rdfs:comment: 查资源规模、验收付款、项目建设、融资和信用支持。
---
# 供应与合同

| 判断 | 项目路径 | 核对要点 |
| --- | --- | --- |
| 能交付多少 | `facts/supply/compute/capacity/` | 设备规格、容量单位、预计与实际交付 |
| 何时付费 | `facts/supply/contracts/<供应商>/acceptance.md` | 验收条件、最低采购额、延迟抵扣与解约权 |
| 何时起租 | `facts/supply/projects/<项目>/lease.md` | 分期交付、起租日和租期 |
| 谁承担融资风险 | `facts/supply/project-finance/debt/`、`credit-support/` | 借款人、抵押物、担保上限和触发条件 |
| 承诺总额含哪些项目 | `facts/supply/commitments/` | 截止日、期后合同、短约及未起租部分 |

跨供应商的同类合同可按 `contracts/cloud/` 或 `contracts/equipment/` 归档，以供应商和条款命名。每条约定只保留一个主位置。补充协议写明修改范围并关联原条款，保留两份[披露原件](../../sources/README.md)。
