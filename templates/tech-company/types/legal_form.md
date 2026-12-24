---
id: legal_form
type: type
name: 法律组织形式
description: 特定司法辖区规定的组织形式。
extends: [concept]
fields:
  jurisdiction:
    type: text
    meaning: 该法律形式适用的司法辖区
---
# 法律组织形式

按法规或登记材料里的正式称谓和适用法域区分。用 `is_organized_as` 从采用该形式的主体指向本概念。
