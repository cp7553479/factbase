---
id: model
type: type
name: 模型
description: 能按名称或版本区分的具体模型。
extends: [product]
fields:
  model_version:
    type: text
    meaning: 发布方使用的模型版本标识
  modalities:
    type: list
    meaning: 来源列出的输入输出模态，注明方向
---
# 模型

区分模型本身和调用它的产品。若版本可独立选用、引用或退役，分别记录其标识和适用条件。
