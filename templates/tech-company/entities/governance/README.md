---
id: tech_company_governance_index
rdfs:label: 法律形式与治理
rdfs:comment: 查主体的法律形式、治理安排、信托授权和公益目的。
---
# 法律形式与治理

## 选读

查登记类别读[法律组织形式](../../types/legal_form.md)，查具体信托条款读[信托](../../types/trust.md)。可独立引用的治理机制或公益目的用[概念](../../types/concept.md)，查条款出处读[制度文件](../documents/README.md)。

## 写入约定

- 摘要标明适用主体、法域和权限范围。对照登记文件、章程或信托文本，提取目的、授权事项、触发条件、例外与生效时间。
- 从主体用 `is_organized_as` 指向法律形式，用 `has_governance` 指向具体机制，用 `has_mission` 指向明确的公益目的。任职和控制权分别取证，未披露的权限保持未知。
