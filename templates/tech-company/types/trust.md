---
id: trust
rdf:type: owl:Class
rdfs:label: 信托
rdfs:comment: 有可核实设立依据、目的或授权范围的信托安排。
rdfs:subClassOf: [knowledge_item]
fields:
  purpose:
    type: text
    meaning: 信托文件列明的设立目的
  powers:
    type: text
    meaning: 文件授权事项及限制
---
# 信托

按设立文件提取目的、权限、生效条件和适用范围。受托人与信托分开记录，不能从名称推断其表决权。
