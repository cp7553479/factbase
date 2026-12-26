# 科技公司知识库

用本体浏览器查看公司提供哪些产品、开发哪些模型，并从连线回到原文。模板包含页面、定义和目录索引，不带业务数据。

## 建库与登记

在仓库外的新目录或已有知识库根目录运行命令。将 `<SKILL_DIR>` 换成当前 Factbase Skill 的绝对路径。启动页面需安装 Factbase 的 `web` 依赖。

初始化只补缺失文件，保留已有的根 README、页面和配置，不登记定义、写入业务节点或执行模板代码。**仅在切换自定义页面时**，先完整备份知识库（含 `.factbase/`），在副本上把原 `.factbase/web/` 整体移到库外，再安装并按需合回定制。

```sh
"<SKILL_DIR>/bin/factbase" init --template tech-company
```

核对[类型](types/README.md)和[谓词](predicates/README.md)的 ID 与路径。已有相同定义时复用原定义，移出重复声明。ID 同名异义时为新定义另取 ID，同步修改继承、谓词约束和引用。先登记类型，再登记谓词。

```sh
"<SKILL_DIR>/bin/factbase" register types --recursive
"<SKILL_DIR>/bin/factbase" register predicates --recursive
```

按[实体目录](entities/README.md)选用 `knowledge_item` 下的公司（`company`）、组织（`organization`）、人物（`person`）、产品（`product`）和模型（`model`）等类型。财务数据见[指标目录](metrics/README.md)。

**新库**在录入资料前可一次登记其余目录索引，让 `ls` 显示摘要，让 `check` 能解析索引之间的链接。此时以下目录中只有 README。

```sh
"<SKILL_DIR>/bin/factbase" register sources/README.md
"<SKILL_DIR>/bin/factbase" register metrics/README.md
"<SKILL_DIR>/bin/factbase" register entities --recursive
"<SKILL_DIR>/bin/factbase" ls /files/entities
```

**已有库**按需更新并单独登记目录直属的 README，例如 `"<SKILL_DIR>/bin/factbase" register entities/products/README.md`。若 `check` 提示找不到索引链接，顺着路径补登记目标文件。根 README 仅作指南，不要递归登记整个库。

## 从原文建立一条关系

下例在新库中记录“公司 → [提供](predicates/offers.md) → 产品”。用真实材料替换尖括号占位符。已有对象核实身份后沿用原 ID，跳过新建步骤。

按[来源目录](sources/README.md)将材料保存为 `sources/<SOURCE_ID>.md`，文件头声明 `rdf:type: source`。把支持关系的原句放在正文开头，保留原始出处、日期和版本。用登记返回的 `entity.rev` 替换 `<SOURCE_REV>`，引用时固定这一修订。

```sh
"<SKILL_DIR>/bin/factbase" register 'sources/<SOURCE_ID>.md' --id '<SOURCE_ID>' --expected 0 --json
```

按下列格式分别创建[公司](entities/organizations/README.md)文件 `entities/organizations/<COMPANY_ID>.md` 和[产品](entities/products/README.md)文件 `entities/products/<PRODUCT_ID>.md`。`<ID>` 与文件名一致，`<TYPE_ID>` 分别填 `company` 和 `product`。

```markdown
---
id: "<ID>"
rdfs:label: "<名称>"
rdf:type: <TYPE_ID>
rdfs:comment: "<对象和适用范围>"
---
<原文支持的陈述> [[cite:<SOURCE_ID>]]（<原文章节或段落>）。
```

正文引用可以把具体说法链接到来源。只有原文明示公司提供该产品时才用 `offers` 连边。[开发](predicates/develops.md)关系另用 `develops`。

```sh
"<SKILL_DIR>/bin/factbase" register 'entities/organizations/<COMPANY_ID>.md' --expected 0
"<SKILL_DIR>/bin/factbase" register 'entities/products/<PRODUCT_ID>.md' --expected 0
"<SKILL_DIR>/bin/factbase" add '<COMPANY_ID>' offers '<PRODUCT_ID>'
```

需要给连线附上批注时，可单独写入[关系依据](types/relation_evidence.md)。前三个字段与连边的三个 ID 完全一致。`as_of` 填有依据的日期，`date_role` 说明是披露日、生效日或其他日期，`epistemic_status` 说明陈述依据和确定程度。缺少依据时暂缓写入，不猜日期。`--dcterms-references` 固定来源修订，`locator` 记录原句和位置。

```sh
"<SKILL_DIR>/bin/factbase" write '{"value":{"subject":"<COMPANY_ID>","predicate":"offers","object":"<PRODUCT_ID>",
             "as_of":"<日期>","date_role":"<日期含义>","epistemic_status":"<证据状态>"}}' \
  --rdf-type relation_evidence --id '<PROOF_ID>' \
  --dcterms-references '[{"id":"<SOURCE_ID>","rev":<SOURCE_REV>,"locator":{"quote":"<原句>","position":"<原文章节或段落>"}}]'
```

## 打开图谱查证

确认页面代码可信后，在装有 Factbase 和 `web` 依赖的环境中运行 `(cd .factbase/web && python -m uvicorn app.main:app)`，打开本机 8000 端口的根路径。空库也可启动。多库共用端口时，在 `<SKILL_DIR>/repositories.json` 中保留已有条目，添加 `"<登记名>": "<库根目录绝对路径>"`，改用 `"<SKILL_DIR>/bin/factbase" serve` 并访问 `/<登记名>/`。

首页以公司为中心：`site.json` 未设 `focus` 时，取范围内连线最多的节点，通常是关系登记完整的公司。它的全部直接关系按类型聚成星群。单击产品读详情，点节点旁的“+”或详情中的“展开全部邻居”原地展开它的直接关系，点“−”收起。双击产品以它为中心，点淡化的上层节点上的箭头、上层路径中的名称或“返回上一层”回到公司。点产品正文引用可读来源。点“提供”连线，在详情底部展开“批注”查看连线依据的记录，点“查看引用记录”读它引用的来源修订。写入后刷新页面。

`.factbase/web/site.json` 默认只设 `root_type` 为 `knowledge_item`，类型目录列出全部声明，实例图和搜索聚焦业务对象，仍可沿引用打开来源。可添加 `name` 作为展示名、`focus` 作为首页中心的实体 ID，修改后重启。实时读取默认关闭。仅在确认脚本和依赖可信且只读后，才将允许执行的 Python 实体类型 ID 填入 `live_types` 数组，子类型需单列。直接打开或切换到获准节点的当前详情时，页面自动以服务进程权限执行一次，使用声明的 `parameters`（缺省为 `{}`）。点“刷新数据”可重试。固定修订不执行。脚本异常消息会显示在页面上，请勿包含敏感信息。

页面源码以 Factbase 的 `templates/Normal/.factbase/web/app/` 为准维护。本模板自带完整副本，运行时无需访问原模板。
