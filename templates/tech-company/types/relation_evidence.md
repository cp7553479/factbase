---
id: relation_evidence
rdf:type: owl:Class
rdfs:label: 关系依据
rdfs:comment: 按主体、谓词、客体的精确 ID 定位一条关系的证据。
fields:
  subject:
    type: text
  predicate:
    type: text
  object:
    type: text
  as_of:
    type: text
  date_role:
    type: text
    meaning: as_of 所指的时间语义
  epistemic_status:
    type: text
  disclosed_on:
    type: text
  filed_on:
    type: text
  agreement_dates:
    type: list
  agreement_date_role:
    type: text
required: [subject, predicate, object, as_of, epistemic_status, date_role]
---
# 关系依据

先登记支持关系及其方向的原文，再用 `write` 写本类型的记录，`--dcterms-references` 固定来源修订，`locator` 记录原句与位置。用 `add` 建立有向关系。将以下六项放入 `value`：

- `subject`、`predicate`、`object` 按原方向填写主体、谓词、客体的精确 ID，保留大小写。
- `as_of` 按原文精度填写时间，`date_role` 说明它指公告、签署、生效还是其他阶段。只有披露日期时，不能据此断定关系开始的日期。
- `epistemic_status` 记录陈述依据和确定程度，保留原文对意向、条件或已确认事实的区分。

按需用 `disclosed_on` 和 `filed_on` 分记披露和申报时间。协议涉及多个日期时，用 `agreement_dates` 列出同一含义的日期，用 `agreement_date_role` 说明含义。缺少必填依据时先回查来源，勿用采集日或占位值补齐。

不同阶段需要分别追溯时，给同一组三元组写多条依据。用 `find --rdf-type relation_evidence` 加 `--where` 按三个 ID 联合筛选，再用 `references <记录ID>` 读它引用的来源修订。
