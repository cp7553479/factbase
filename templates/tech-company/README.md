# 科技公司知识库

用本体浏览器查看公司提供哪些产品、开发哪些模型，并从连线回到原文。模板包含页面、定义和目录索引，不带业务数据。

## 建库

使用装有 Factbase `web` 依赖的 Python 环境。在仓库外的知识库根目录运行以下命令，将 `<SKILL_DIR>` 换成当前 Factbase Skill 的绝对路径。

**已有库先暂停写入，完整复制知识库（含 `.factbase/`），在副本中操作。** 初始化只补缺失文件，保留已有的根 README、页面和配置。若要切换页面，先将副本的 `.factbase/web/` 整体移到库外，安装后按需合回定制。

```sh
FB="<SKILL_DIR>/bin/factbase"
"$FB" init --template tech-company
```

初始化不会登记定义、写入业务节点或执行模板代码。先核对[类型](types/README.md)和[谓词](predicates/README.md)的 ID 与路径。同义时复用原定义，移出重复声明。ID 冲突时为新定义另取 ID，同步修改继承、谓词约束和引用。按以下顺序登记，根 README 仅作指南，不要递归登记整个库。

```sh
"$FB" register types --recursive
"$FB" register predicates --recursive
```

[业务实体](entities/README.md)包括 `knowledge_item` 下的公司（`company`）、组织（`organization`）、人物（`person`）、产品（`product`）和模型（`model`）。[来源](sources/README.md)和关系依据独立保存。记录数值前先看[指标目录](metrics/README.md)。

## 从原文建立一条关系

请按真实材料替换下例中的尖括号占位符。将原句放在 `sources/<SOURCE_ID>.md` 正文开头，保留材料标题、版本和出处。登记来源，将返回的 `entity.rev` 填入 `<SOURCE_REV>`，再固定引文。

```sh
"$FB" register 'sources/<SOURCE_ID>.md' --id '<SOURCE_ID>' --expected 0 --json
"$FB" cite '@<SOURCE_ID>#<SOURCE_REV>' --id '<CITE_ID>' \
  --locator '{"field":"body","offset":0,"quote":"<原句>","position":"<原文章节或段落>"}' --json
```

只有原文明示公司提供该产品时，才按“公司 → 提供（`offers`）→ 产品”连边。开发关系另用 `develops`。正文引用只表示提及来源。

```sh
"$FB" put '<公司名称>' company '{"value":{"description":"<公司说明>"}}' --id '<COMPANY_ID>'
"$FB" put '<产品名称>' product \
  '{"path":"entities/<PRODUCT_ID>.md","value":"<产品说明> [[crite:<SOURCE_ID>]]（<原文章节或段落>）。"}' --id '<PRODUCT_ID>'
"$FB" add '<COMPANY_ID>' offers '<PRODUCT_ID>'
```

单独写入 `relation_evidence`，前三个字段必须与连边的三个 ID 完全一致。`as_of` 填有依据的日期，`date_role` 说明是披露日、生效日或其他日期，`epistemic_status` 说明这条关系的证据状态。缺少依据时暂缓写入，不猜日期。将 `cite` 返回的整数 `entity.rev` 填入 `<CITE_REV>`。

```sh
"$FB" put '<关系依据摘要>' relation_evidence \
  '{"value":{"subject":"<COMPANY_ID>","predicate":"offers","object":"<PRODUCT_ID>",
             "as_of":"<日期>","date_role":"<日期含义>","epistemic_status":"<证据状态>"}}' \
  --id '<PROOF_ID>' --evidence '[{"id":"<CITE_ID>","rev":<CITE_REV>}]'
```

## 打开图谱查证

确认页面代码可信后，在装有 Factbase 和 `web` 依赖的环境中运行 `(cd .factbase/web && python -m uvicorn app.main:app)`，打开本机 8000 端口的根路径。空库也可启动。多库共用端口时，在 `<SKILL_DIR>/repositories.json` 中保留已有条目，添加 `"<登记名>": "<库根目录绝对路径>"`，改用 `"$FB" serve` 并访问 `/<登记名>/`。

在“实例”中打开公司，点“展开邻居”查看产品。点产品正文引用可读来源。点“提供”连线，展开“关系依据”，核对日期、定位和引文，点来源 ID 和修订号回看当时的原文。写入后刷新页面。

`.factbase/web/site.json` 默认只设 `root_type` 为 `knowledge_item`，图谱和搜索聚焦业务对象，仍可沿引用打开来源。可添加 `name` 作为展示名、`focus` 作为起始实体 ID，修改后重启。实时读取默认关闭。仅在确认脚本和依赖可信且只读后，才将允许执行的 Python 实体类型 ID 填入 `live_types` 数组，子类型需单列。点击“读取数据”会以服务进程权限执行。

页面源码以 Factbase 的 `templates/ontology-project/.factbase/web/app/` 为准维护。本模板自带完整副本，运行时无需访问原模板。
