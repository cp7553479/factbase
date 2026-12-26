---
id: tech_company_predicates_index
rdfs:label: 科技公司关系目录
rdfs:comment: 按问题选有向关系，核对起点、终点、类型约束和所需依据。
---
# 关系目录

## 选读

- **创立与任职**　[共同创立](co_founded.md)、[担任首席执行官](ceo_of.md)、[担任首席财务官](cfo_of.md)、[担任董事长](chairs_board_of.md)、[担任董事](director_of.md)、[担任总裁](president_of.md)、[负责](leads.md)。
- **组织与治理**　[法律形式为](is_organized_as.md)、[治理机制包括](has_governance.md)、[公益目的为](has_mission.md)、[历史事件包括](has_history.md)。
- **产品与技术**　[提供](offers.md)、[开发](develops.md)、[研究](researches.md)、[可通过其访问](available_through.md)、[包括](includes.md)、[包含模型](includes_model.md)、[支持](supports.md)、[采用](uses.md)、[采用其架构](uses_architecture_of.md)。
- **文献与披露**　[发布公告](announced.md)、[发布](publishes.md)、[介绍](introduced.md)、[定义](defines.md)、[描述](describes.md)、[提交申报](filed.md)、[审计其财报](audited_statements_of.md)、[披露指标](reports_metric.md)。
- **合作与交易**　[战略合作伙伴](strategic_partner.md)、[签订票据协议](signed_note_agreement_with.md)、[参与认购](purchased_in.md)、[完成](completed.md)。

## 写入约定

先登记[类型](../types/README.md)，再用 `register predicates --recursive` 登记谓词。按文件中的方向读作“主体 → 谓词 → 客体”。核实两端身份和支持该方向的原文后，用 `add` 传三个 ID。查起点用 `triples --predicate PREDICATE --object ID --distinct subject`，查终点加 `--subject ID` 并改用 `--distinct object`，无需再写反向边。

- 首席执行官、首席财务官、董事长、董事和总裁的任职关系均为 `person` → `organization`，公司继承组织类型。
- “法律形式为”的客体属于 `legal_form`，“披露指标”的客体属于 `metric`。文件头的 `rdfs:domain` 和 `rdfs:range` 用于推断端点类型。需要阻止写入时，在项目根目录的 `shapes.ttl` 声明 SHACL 约束。
- 给具体连线举证时，按[关系依据](../types/relation_evidence.md)单独记录三项 ID、日期含义及引用的来源修订。端点的介绍、材料中的共现和正文链接都不能代替该关系的依据。
- 增补谓词前先比较现有方向和语义。确需新增时，在此列出名称和文件，在声明中写明两端的含义、相邻用法和证据要求。
