---
id: document
rdf:type: owl:Class
rdfs:label: 文献与制度文件
rdfs:comment: 需要单独引用其内容或追踪版本的研究、披露或制度文件。
rdfs:subClassOf: [knowledge_item]
fields:
  edition:
    type: text
    meaning: 文件版本或修订标识
  published_at:
    type: text
    meaning: 对外公布时间
  effective_from:
    type: text
    meaning: 文件开始适用的时间
---
# 文献与制度文件

按发布方、正式标题和版本识别文件。正文概述适用范围与所述对象，原件定位和来源引用放在[来源](../sources/README.md)。
