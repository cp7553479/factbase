---
id: company
rdf:type: owl:Class
rdfs:label: 公司
rdfs:comment: 以公司身份开展业务、签署协议或披露信息的主体。
rdfs:subClassOf: [organization]
fields:
  legal_name:
    type: text
    meaning: 登记文件载明的公司全称
  jurisdiction:
    type: text
    meaning: 注册地所属司法辖区
---
# 公司

用登记名称、司法辖区与披露文件核对主体。集团口径的财务数据另注明合并范围，品牌名仅在指向同一主体时用作别名。
