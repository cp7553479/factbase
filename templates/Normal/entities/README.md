---
id: guide_entities
rdfs:label: 实体名录
rdfs:comment: 按组织、人物、产品或渠道查稳定身份和别名。
---
# 实体名录

在 `entities/organizations/` 查合同主体，必要时按 `infrastructure/`、`finance/`、`public-bodies/` 等角色细分。母公司、签约子公司、项目公司分别识别。一个主体兼具多个角色时沿用同一 ID。

人物放在 `entities/people/`，产品、型号、套餐与渠道分别放在 `products/`、`models/`、`plans/` 和 `channels/` 下。用稳定短名命名，别名写入 `aliases`。新增合同前先用 `resolve` 查找已有主体，将条款放入[主题事实](../facts/README.md)。
