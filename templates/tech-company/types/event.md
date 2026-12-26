---
id: event
rdf:type: owl:Class
rdfs:label: 事件
rdfs:comment: 可由来源定位的行动、变动或里程碑。
rdfs:subClassOf: [knowledge_item]
fields:
  date_role:
    type: text
    meaning: as_of 对应的动作或阶段
  status:
    type: text
    meaning: 来源确认的进展状态
---
# 事件

分别核对公告、签约、交割和生效时间。可以单独举证的阶段按需拆开，尚待满足的条件写入正文。
