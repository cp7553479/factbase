---
name: factbase
description: "在项目中用 Factbase 管理和检索知识。原位登记 Markdown 和 Python 实体，按字段查找节点，建立有向关系，记录观测，追溯引用，按需计算动态指标，或启动多个知识库的页面服务。"
---

# Factbase 使用流程

Factbase 基于本体（Ontology）和本地文件管理知识，支持定义实体类型、设置属性和建立关系。用 Markdown 记录知识，用 Python 从原始数据源取数并计算。

用 `register` 原位登记文件，用 `write` 新建或改写节点，用 `find` 查找实体，用 `read` 查看详情，用 `cite` 和 `references` 查询引用。

**FactBase CLI** `"<SKILL_DIR>/bin/factbase"`

`<SKILL_DIR>` 代表本文件所在目录的绝对路径。

默认操作当前目录的知识库。跨目录操作时，在命令名前加 `--project` 指定知识库根目录。

使用 Python 3.11 或更高版本。库内命令前可加 `--actor` 指定写入者、`--safe` 跳过项目扩展并禁止实时执行 Python 实体。命令后加 `--json` 取结构化结果。`serve` 是独立的全局入口，不接受这些选项。

`register`（含 `--recursive`）和 `write` 成功新增或修订实体文件后，CLI 会在 stderr 逐行输出 `[FACTBASE REMINDER]`，提示子目录直属 `README.md` 缺失、未登记或没有可用摘要，以及新增或改动的 Markdown 正文中无法解析的 `[[cite:ID]]`。提醒不影响 stdout、`--json` 结果或退出码。

## 初始化知识库

将知识库根目录 `<PROJECT_DIR>` 设在 Skill 目录之外，测试时使用独立的临时目录。

### 普通初始化

新建知识库时，用 `init` 在目标目录创建 `.factbase/`。项目已有 Git 仓库时，直接沿用。

```sh
"<SKILL_DIR>/bin/factbase" --project "<PROJECT_DIR>" init
```

### 选择项目模板

普通 `init` 不复制模板。`init --template NAME` 只补缺失文件，保留已有定制，`added` 列出新增文件。复制不会登记类型、执行模板代码或写入样例。

- 从实体和连线查到来源，选[通用模板 Normal](templates/Normal/README.md) `Normal`。需要财报时按[财务披露库教程](templates/Normal/database/README.md)单独建表、启用词汇和形状、登记五个动态查询。其他项目跳过 `database/`。需要同一浏览器和公司、产品、模型等定义，选[科技公司模板](templates/tech-company/README.md) `tech-company`。需要研究页和数据库取数示例，选[研究项目](templates/research-project/README.md) `research-project`。每个库选一套页面，再[启动页面服务](#启动页面服务)。
- 需要[数值观测](templates/basic-project/types/Observation.md)时，可单独复制文件到项目的 `types/`。需要[金额观测](templates/basic-project/types/MoneyObservation.md)时也要保留父类型。要补齐整套观测文件，在项目根目录执行下列命令。

```sh
"<SKILL_DIR>/bin/factbase" init --template basic-project --json
```

查看[目录说明](templates/basic-project/types/README.md)，按需修改文件，再按[选用指南](references/modeling/observation-types.md)先登记父类型，后登记子类型。

### 用 Git 追踪知识文件的变更（可选，推荐长期维护的知识库使用）

需要单独追踪 Markdown 和 Python 文件时，使用 `init --git`。Factbase 会在知识库根目录尝试初始化本地 Git 仓库，结果见 `git.initialized`。

```sh
"<SKILL_DIR>/bin/factbase" --project "<PROJECT_DIR>" init --git
```

写入后，在知识库根目录核对差异，自行暂存并提交本次改动的文件。用 `git log -- "<FILE_PATH>"` 查看该文件的提交记录。

### 查看实体历史与备份项目

- 用 Factbase 的 `log` 查看实体历史。修订随实体变更写入知识库，独立于 Git 提交。
- 备份知识库时，一起保存项目文件和 `.factbase/facts.sqlite`。数据库保存结构化记录、实体修订和当前关系图，重新登记文件无法恢复这些数据。结构 8 或 9 的旧库先按[迁移说明](references/sdk/references.md#迁移旧版项目)一次性转换。遇到其他[数据库结构](docs/architecture.md#state-and-identity)不兼容时，保留原库，在其他目录新建项目。

## 查看命令与扩展

用 `--help` 查看总览，放在具体命令后查看该命令的参数。`schema` 列出操作、参数和默认值，以及本体目录 `ontology`、编解码器和扩展版本。加 `--safe` 跳过项目扩展，仍可查看本体声明。项目扩展按当前权限运行。

```sh
"<SKILL_DIR>/bin/factbase" --help
"<SKILL_DIR>/bin/factbase" find --help
"<SKILL_DIR>/bin/factbase" --safe schema --json
```

核心有 18 个公开操作，按 `schema` 的主题选用。每个操作是一个 CLI 命令，也是同名的 Python 方法，参数、默认值、结果和错误一致，逐项说明见[操作参考](references/sdk/api-reference.md#public-operations)。另用 `serve` [启动页面服务](#启动页面服务)。

| 要做什么 | 操作 |
| --- | --- |
| [建库与查看能力](#初始化知识库) | `init`、`schema` |
| [登记、写入](#登记文件与写入节点)、[修订](#修订与检查)或[删除](#移除关系与删除节点) | `register`、`write`、`delete` |
| [浏览目录与筛选节点](#检索与读取) | `ls`、`find` |
| [读取](#定位与读取实体)、[查引用](#正文引用)与[核查历史](#修订与检查) | `resolve`、`read`、`cite`、`references`、`log`、`check` |
| [管理关系与路径](#建立关系与追踪路径) | `add`、`remove`、`triples`、`trace`、`path` |

## 登记文件与写入节点

描述对象的简单值放在属性里。对象或陈述需要独立引用、单独举证或与其他对象建立关系时，将其建为节点。

`register` 按项目相对路径原位登记 Markdown 或顶层声明了 `FACTBASE_ENTITY` 字典字面量的 Python 文件。`write` 新建或改写节点，第一个参数是内容 JSON，名称、类型和引用用选项给出。

```sh
"<SKILL_DIR>/bin/factbase" register '<FILE_PATH>' --id '<FILE_ID>' --json
"<SKILL_DIR>/bin/factbase" register '<DIRECTORY>' --recursive --json
"<SKILL_DIR>/bin/factbase" --actor '<ACTOR>' write '{"value":{"rdfs:comment":"<DESCRIPTION>"}}' --rdfs-label '<NAME>' --rdf-type '<TYPE_ID>' --id '<RECORD_ID>' --json
```

- 已绑定的路径沿用原 ID，新文件默认用文件名去掉扩展名。声明的 `id` 必须与 `--id` 一致。
- 两种文件都用 `rdf:type` 声明类型，拒绝顶层 `kind`。`--rdf-type` 只覆盖本次登记。显式指定的类型按 ID 精确匹配。未指定类型时默认用 `entity`，若该 ID 已被普通节点占用，则自动改用 `type:entity`。
- `rdfs:label` 缺省时显示 ID，`url` 来自文件路径。用 `rdfs:comment`、`keywords` 和 `aliases` 帮助检索。外部编辑后重新登记。文件字节、有效类型和元数据不变时沿用原修订。
- 登记单个文件时，可用 `--expected` 指定当前修订号。要避免覆盖已有节点，传 `--expected 0`。递归登记整批提交，不传 `--id`、`--rdf-type` 或 `--expected`。普通辅助脚本、符号链接和运行时目录会跳过，已登记的 Python 声明损坏会导致整批失败。
- `write` 默认只新建节点，省略 `--id` 时生成 ID。改写已有节点时，用 `--id` 指定原 ID，用 `--expected` 指定当前修订号，省略的方面沿用已存值。用 `owl:Class` 节点定义字段和继承，用 `owl:ObjectProperty` 声明关系，用 SHACL 约束两端，详见[知识建模](references/modeling/knowledge-modeling.md)。

### 登记 Markdown 文件

项目内的 `.md` 文件只写正文即可登记。可选的 YAML 文件头以 `---` 开始和结束，`id`、`rdfs:label` 和 `rdf:type` 均可省略。需要按属性筛选时，把属性放在文件头。

在项目根目录按需创建 `notes/`，将下例保存为 `notes/sales.md`。按原文替换占位符，把 `sales_policy` 换成[已登记的来源节点](#管理来源事实与判断)。

```markdown
---
rdfs:label: 销售额
rdf:type: metric
source_table: "<TABLE>"
---
# 销售额
按 <PERIOD_COLUMN> 定位 <VALUE_COLUMN>，采用<统计口径> [[cite:sales_policy]]（<来源版本及章节>）。
```

先查路径绑定。新文件按下例登记，已有文件沿用原 ID 和当前修订号。读回时看 `provenance.meta` 和 `entity.content.value`。

```sh
"<SKILL_DIR>/bin/factbase" find --path notes/sales.md --json
"<SKILL_DIR>/bin/factbase" register notes/sales.md --expected 0
"<SKILL_DIR>/bin/factbase" read sales --raw --json
```

### 从模板创建 Python 实体

在项目根目录复制[研究项目模板](templates/research-project/README.md)中的 SQLite 实体和共用取数模块，保留已有文件。默认只读项目根目录的 `knowledge.sqlite`，其他路径用环境变量或项目 `.env` 中的 [`SQLITE_PATH`](references/entities/database-examples.md#connection-settings) 指定。

```sh
mkdir -p entities helpers
cp -n "<SKILL_DIR>/templates/research-project/entities/sqlite_example.py" entities/sales_by_period.py
cp -n "<SKILL_DIR>/templates/research-project/helpers/db.py" helpers/db.py
```

将新建的 `entities/sales_by_period.py` 改为下例。登记时只静态解析顶层 `FACTBASE_ENTITY` 字典字面量。实时读取才需要 `get(context, params)`，返回值应能用 JSON 表示。

```python
from helpers import db

FACTBASE_ENTITY = {"id": "sales_by_period", "rdfs:label": "按期间查询销售额"}

def get(context, params):
    sql = "SELECT <PERIOD_COLUMN>, <VALUE_COLUMN> FROM <TABLE> WHERE <PERIOD_COLUMN> = ?"
    rows = db.query(context["project"], "sqlite", sql, (params["period"],))
    return {"rows": rows}
```

把表名和列名换成已核对的标识符。查询只读，期间值通过 `?` [绑定](references/entities/python-entities.md#declare-the-entity)，不拼进 SQL。

```sh
"<SKILL_DIR>/bin/factbase" register entities/sales_by_period.py --expected 0
"<SKILL_DIR>/bin/factbase" read sales_by_period --params '{"period":"<PERIOD>"}' --json
```

用实体 ID 实时读取，核对 `data.rows` 里的期间和金额。检索命中的固定 `ref` 只返回登记内容。

### 扩充属性、类型和谓词

给 [Markdown 示例](#登记-markdown-文件)中的 `notes/sales.md` 补单位时，在文件头加入 `unit: "<UNIT>"`，按来源填值。将 `1` 换成当前修订号，重登后查 `properties.unit`。

```sh
"<SKILL_DIR>/bin/factbase" register notes/sales.md --expected 1
"<SKILL_DIR>/bin/factbase" find --rdf-type metric --where '{"unit":"<UNIT>"}' --json
```

下例分别定义要求填写单位的子类型和限制两端类型的谓词。新定义用新 ID。修改已有定义时，先读出完整定义，合并字段、继承和约束后按当前修订号写回。

```sh
"<SKILL_DIR>/bin/factbase" write '{"value":{"rdfs:subClassOf":["metric"],"fields":{"unit":{"type":"text","required":true}}}}' --rdfs-label '金额指标' --rdf-type owl:Class --id amount_metric --expected 0
"<SKILL_DIR>/bin/factbase" write '{"value":{"rdfs:domain":"entity","rdfs:range":"metric"}}' --rdfs-label '查询指标' --rdf-type owl:ObjectProperty --id queries --expected 0
```

已有实体不会自动迁移。让 `sales` 采用新约束时，将文件头中的类型改为 `rdf:type: amount_metric`，重登后[核对类型链](#核对字段和关系)。父类型修订后，先逐级修订子类型，再更新文件并重登。仅重登未变的文件会保留原来的[类型修订](references/modeling/knowledge-modeling.md#define-and-inspect-constraints)。

确认 `sales_by_period` 确实查询该指标后，按 `sales_by_period → queries → sales` 的方向[建立并查看关系](#建立关系与追踪路径)。

## 检索与读取

### 按目录浏览

`ls` 默认从虚拟根目录 `/` 开始。先看入口，再按项目目录浏览已登记的文件。

```sh
"<SKILL_DIR>/bin/factbase" ls --json
"<SKILL_DIR>/bin/factbase" ls /files --depth 2 --limit 10 --json
```

| 入口 | 内容 |
| --- | --- |
| `/files` | 已登记的文件及其所在目录 |
| `/entities` | 按 ID 列出的知识节点，类型和谓词定义另见 `/types` |
| `/types` | 类型和谓词定义，用 `/types/<类型ID>` 查看该类型的节点 |
| `/topics` | 主题层级和成员 |
| `/views` | 各节点的只读视图 |

`ls notes` 等同于 `ls /files/notes`。项目目录与入口同名时写全路径，例如 `ls /files/entities`。没有已登记文件的目录不会列出，访问不存在的路径会报 `unknown virtual path`。

看 `items` 中的 `rdfs:label` 和 `rdfs:comment` 选条目。`directory` 为 `true` 时将虚拟路径 `url` 传给 `ls`，为 `false` 时将 `id` 传给 `read`。文件的 `url` 是项目相对路径，摘要取自实体声明。`ls` 不执行 `source_kind` 为 `python` 的实体。

项目目录的摘要只取自直属且已登记的 [`README.md`](references/entities/directory-readme.md)。优先用文件头的 `rdfs:comment`，缺省时取正文首个可用文本行的前 200 个字符。没有可用摘要时省略 `rdfs:comment`。

默认只列下一层。`--depth` 可选 1 至 32 层，按广度优先展开。`--limit` 默认每页 50 项，`total` 是总数。`truncated` 为 `true` 时将 `next_offset` 传给 `--offset` 续查。要看指定时刻的目录，传 `--as-of '<ISO_TIMESTAMP>'`。

### 定位与读取实体

`resolve` 精确匹配名称或别名。遇到同名实体，先根据来源确认是同一对象，再复用其稳定 ID。`find` 检索字段和正文，省略检索词可只按条件筛选。

```sh
"<SKILL_DIR>/bin/factbase" resolve '<NAME_OR_ALIAS>' --json
"<SKILL_DIR>/bin/factbase" find '<TERM>' --field body --limit 10 --json
"<SKILL_DIR>/bin/factbase" find --rdf-type '<TYPE_ID>' --where '{"rdfs:comment":"<DESCRIPTION>"}' --json
```

`--where` 按 JSON 值精确匹配。`--rdf-type` 筛选生效类型，`--source-kind python` 只查 Python 声明。有可用向量时在目标字段的分块内召回，否则检索文本。命中项含元数据、自定义属性 `properties` 和直接关系 `edges`。[分别翻页](references/retrieval/retrieval.md)时，将各自的 `next_offset` 传给 `--offset` 和 `--edge-offset`，留意 `truncated`、`missing` 和 `unindexed`。

`read` 接受 ID、登记路径或固定引用。用 `@<ID>#<REV>` 或 `--rev` 固定修订，支持 `--as-of` 的读取命令也可按时间查询。按命中的 `ref`、`field`、`line` 读取 `snippet` 上下文，有页码时再加 `--page`。行号和页码均从 1 开始。`--view types` 展示所选修订固定的类型与继承链。历史读取不带入当前关系图。

```sh
"<SKILL_DIR>/bin/factbase" read '@<ID>#<REV>' --field '<FIELD>' --line '<LINE>' --count 5 --json
"<SKILL_DIR>/bin/factbase" read '@<ID>#<REV>' --view types --json
```

实时读取前检查代码。`--params` 接受 JSON 对象，`--max-rows` 为非负整数。字段摘录、`--raw`、`--rev`、`--as-of` 和类型视图均不执行实体。

### 核对字段和关系

用 `schema --json` 的 `ontology` 查看项目根目录 `ontology.ttl` 和登记声明。用 `triples --semantic --subject ID` 对照显式与推断陈述。需要约束时写入 `shapes.ttl`，见[标准词汇与 SHACL](references/sdk/vocabulary.md)。

`find` 只查已登记或写入的节点。前两项分别查类节点和对象属性节点，单独在 Turtle 中声明的词项请查 `schema`。`triples --distinct predicate` 列出当前关系中实际使用的谓词。`ls /types` 也列出自动创建的隐式类型。

```sh
"<SKILL_DIR>/bin/factbase" find --rdf-type owl:Class --json
"<SKILL_DIR>/bin/factbase" find --rdf-type owl:ObjectProperty --json
"<SKILL_DIR>/bin/factbase" triples --distinct predicate --json
"<SKILL_DIR>/bin/factbase" find --rdf-type '<TYPE_ID>' --limit 3 --json
"<SKILL_DIR>/bin/factbase" read '<SAMPLE_ID>' --view types --json
```

`find --rdf-type` 只查指定类型，子类型需分别查。将命中的样本 ID 填入 `<SAMPLE_ID>`。对照样本的 `properties` 和类型链各层的 `fields`、`required`，区分实填属性与声明字段。

## 管理来源、事实与判断

原始记录和数值由权威来源维护。知识库记录来源、稳定定位、输入字段和统计口径。分开保存观测事实、派生结果和研究判断，判断应能追溯到[支撑证据](references/modeling/provenance-and-integrity.md)。缺失值保持未知，不猜测、不复制整表，不把密钥写进文件、命令或返回值。

来源先建为节点：登记来源文件，或用 `write` 写一个记录网址的节点，网址只记录、不抓取。整节点引用用 `--dcterms-references` 写入，每条给出目标 `id`，可附 `note` 和 `locator`。省略 `rev` 时固定到目标的当前修订。将返回的 `entity.rev` 填入 `<SOURCE_REV>`。

```sh
"<SKILL_DIR>/bin/factbase" write '{"value":{"url":"<SOURCE_URL>"}}' --rdfs-label '<SOURCE_NAME>' --id '<SOURCE_ID>' --json
"<SKILL_DIR>/bin/factbase" write '{}' --id '<NOTE_ID>' --rdfs-label '<NOTE_NAME>' --dcterms-references '[{"id":"<SOURCE_ID>","locator":{"key_field":"<KEY_FIELD>","fields":["<LEFT_FIELD>","<RIGHT_FIELD>"]},"note":"<BASIS>"}]' --json
```

将下面的 [Python 实体](references/entities/python-entities.md)保存到项目相对路径 `<ENTITY_PATH>`，文件扩展名为 `.py`。将 `PROJECT_HELPER` 替换为[实例自有的只读取数模块](references/entities/database-examples.md)。由该模块实现 `read_inputs`，按期间或记录键只读取所需字段。此例按期间取出两个同口径的十进制字符串以及记录键、单位和来源版本，缺少输入时由取数模块报错。

```python
from decimal import Decimal
from PROJECT_HELPER import read_inputs

FACTBASE_ENTITY = {"id": "<METRIC_ID>", "rdfs:comment": "<BASIS>", "source_ref": "@<SOURCE_ID>#<SOURCE_REV>"}

def get(context, params):
    period = params["period"]
    fields = ["<LEFT_FIELD>", "<RIGHT_FIELD>"]
    row = read_inputs(context["project"], period, fields)
    value = Decimal(row[fields[0]]) - Decimal(row[fields[1]])
    return {
        "value": str(value), "unit": row["unit"], "period": period,
        "source_ref": FACTBASE_ENTITY["source_ref"], "fields": fields,
        "record_key": row["<KEY_FIELD>"], "source_version": row["source_version"],
    }
```

登记实体并读取指定期间的结果，再按返回的 `data.source_ref` 读取来源的固定修订。

```sh
"<SKILL_DIR>/bin/factbase" register '<ENTITY_PATH>'
"<SKILL_DIR>/bin/factbase" read '<METRIC_ID>' --params '{"period":"<PERIOD>"}' --json
"<SKILL_DIR>/bin/factbase" read '@<SOURCE_ID>#<SOURCE_REV>' --raw --json
"<SKILL_DIR>/bin/factbase" references '<SOURCE_ID>' --direction in --json
```

用引用的 `locator` 和口径，结合 `data.source_version`、`data.record_key` 和 `data.fields`，回到来源核对输入。外部数据会变化，实体修订固定登记文件的哈希和声明，不能充当数据快照。需要复算时，保留来源版本或采集时间，另存[原始观测](#保存原始观测)并在引用中固定来源的修订。

## 保存原始观测

按项目已登记的类型用 `write` 写记录。采用[观测模板](#选择项目模板)时，先在项目根目录登记所需定义。下例首次登记父类型，金额记录再执行第二条。

```sh
"<SKILL_DIR>/bin/factbase" register types/Observation.md --expected 0
"<SKILL_DIR>/bin/factbase" register types/MoneyObservation.md --expected 0
```

普通数值使用 `numeric_observation`。将 `<SOURCE_REV>` 换成上文来源节点的整数修订号，按原文填写其他占位符。写金额时改用 `money_observation`，在记录内补 `"currency":"<CURRENCY>"`，按披露情况填写 `accounting_basis`。保留原单位，参见[币种与计量单位示例](templates/basic-project/types/MoneyObservation.md)。

```sh
"<SKILL_DIR>/bin/factbase" write '{"value":{"subject":"<SUBJECT_ID>","metric":"<INPUT_METRIC>","value":"<DECIMAL>","period":"<PERIOD>","unit":"<UNIT>"}}' --id '<OBS_ID>' --rdfs-label '<OBS_NAME>' --rdf-type numeric_observation --dcterms-references '[{"id":"<SOURCE_ID>","rev":<SOURCE_REV>}]' --json
"<SKILL_DIR>/bin/factbase" read '@<OBS_ID>#<REV>' --field value --json
"<SKILL_DIR>/bin/factbase" references '<OBS_ID>' --json
```

## 正文引用

引用有两种，都可以指向用来支撑说法的材料。原文是否支持该说法，需要结合上下文核对。

在 Markdown 正文的具体说法旁写 `[[cite:节点ID]]`，`cite` 按所选修订列出这些目标，不固定修订。整个节点的引用用 [`write`](#登记文件与写入节点) 的 `--dcterms-references` 写入，固定修订，可带批注和来源定位，用 `references` 查询，见[管理来源、事实与判断](#管理来源事实与判断)。两者各自存取，不能互相推断。普通链接、图片、代码和文件头不计入正文引用。节点可以不附来源直接保存。要建立有向业务关系，使用 `add`。

下面的独立示例会写入并改写 `report.md`，只在空白临时目录中按顺序运行。先创建两个概念，再登记提及营业收入的报告。

```sh
"<SKILL_DIR>/bin/factbase" init
"<SKILL_DIR>/bin/factbase" write '{}' --rdfs-label '营业收入' --rdf-type entity --id revenue
"<SKILL_DIR>/bin/factbase" write '{}' --rdfs-label '营业成本' --rdf-type entity --id cost
printf '%s\n' '这份示例报告介绍 [[cite:revenue]] 的统计口径。' > report.md
"<SKILL_DIR>/bin/factbase" register report.md
"<SKILL_DIR>/bin/factbase" cite report --json
"<SKILL_DIR>/bin/factbase" cite revenue --direction in --json
```

`cite` 默认按正文首次出现顺序列出引用目标，这里是 `revenue`（营业收入）。`--direction in` 按 ID 列出提及该目标的来源，这里是 `report`。修改正文后，重新登记同一文件。

```sh
printf '%s\n' '这份示例报告介绍 [[cite:cost]] 的统计口径。' > report.md
"<SKILL_DIR>/bin/factbase" register report.md
"<SKILL_DIR>/bin/factbase" cite report --json
"<SKILL_DIR>/bin/factbase" cite revenue --direction in --json
"<SKILL_DIR>/bin/factbase" cite cost --direction in --json
"<SKILL_DIR>/bin/factbase" cite report --rev 1 --json
```

此时 `report` 引用 `cost`（营业成本），`revenue` 的入向列表为空，`cost` 的入向列表包含 `report`。最后一条查询固定报告的首个修订，仍返回 `revenue`。

每个 ID 只列一次。用 `--limit` 控制页大小，将非空的 `next_offset` 传给 `--offset` 续取。目标未解析时保留 ID，`rdfs:label` 和 `rev` 为 `null`，页面不提供跳转。参见[正文引用与 SDK 示例](references/entities/markdown-entities.md#body-mentions)。

## 建立关系与追踪路径

`add` 按主语 ID、谓词 ID、宾语 ID 建立有向三元组。两端必须是有效节点，谓词约束按各端固定的类型和祖先 ID 校验。重复添加不会产生副本。重新登记文件保留关系。

```sh
"<SKILL_DIR>/bin/factbase" add '<SUBJECT_ID>' '<PREDICATE_ID>' '<OBJECT_ID>' --json
"<SKILL_DIR>/bin/factbase" triples --subject '<SUBJECT_ID>' --json
"<SKILL_DIR>/bin/factbase" triples --subject '<SUBJECT_ID>' --predicate '<PREDICATE_ID>' --distinct object --json
"<SKILL_DIR>/bin/factbase" triples --predicate '<PREDICATE_ID>' --object '<OBJECT_ID>' --distinct subject --json
"<SKILL_DIR>/bin/factbase" triples --distinct predicate --json
```

`triples` 返回匹配的边和端点，也可传一个位置参数，在三个位置匹配完整 ID、名称或别名。加 `--distinct subject`、`--distinct predicate` 或 `--distinct object` 时，`items` 只列该位置去重后的 ID。列谓词时另给出每个谓词的不同主语数和宾语数。

`trace` 从一个节点有界遍历，`path` 在起点与终点之间找一条最短路径。`--direction` 可选 `out`、`in` 或默认的 `both`。遍历也会经过整节点引用等派生边，按 `category` 区分。

```sh
"<SKILL_DIR>/bin/factbase" trace '<SUBJECT_ID>' --direction out --relation '<PREDICATE_ID>' --depth 2 --json
"<SKILL_DIR>/bin/factbase" path '<SUBJECT_ID>' '<OBJECT_ID>' --direction out --json
```

## 修订与检查

`log` 列出修订历史。改写用 `write`：传原 ID 和当前修订号 `--expected`，用内容 JSON 整体替换正文或记录值。只换一处文字时用 `--old` 和 `--new`，Markdown 默认改正文，记录用 `--field` 指定文本字段。下面以已登记的 Markdown 文件为例，两种改法按需选用。每次写入后取返回的 `entity.rev` 作为下一次的 `<REV>`。发生冲突时重新读取并核对差异。

```sh
"<SKILL_DIR>/bin/factbase" log '<FILE_ID>' --json
"<SKILL_DIR>/bin/factbase" write '{"path":"<FILE_PATH>","value":"<NEW_BODY>"}' --id '<FILE_ID>' --expected '<REV>' --reason '<REASON>' --json
"<SKILL_DIR>/bin/factbase" write --old '<OLD_TEXT>' --new '<NEW_TEXT>' --id '<FILE_ID>' --expected '<REV>' --json
"<SKILL_DIR>/bin/factbase" check --json
```

用 `check` 检查库内一致性，包括引用、约束和文件变化。退出码为 1 时查看 `errors`。核实事实还需查阅原始来源。

## 移除关系与删除节点

`remove` 删除所有符合条件的三元组。省略的位置匹配任意值，**不带筛选条件会清空整个关系图**。只删一条关系时，先用 `triples` 核对三个位置，再用相同条件移除。

```sh
"<SKILL_DIR>/bin/factbase" triples --subject '<SUBJECT_ID>' --predicate '<PREDICATE_ID>' --object '<OBJECT_ID>' --json
"<SKILL_DIR>/bin/factbase" remove --subject '<SUBJECT_ID>' --predicate '<PREDICATE_ID>' --object '<OBJECT_ID>' --json
```

删除节点前，先移除它的入边和出边。`delete` 接收节点 ID，用 `--expected` 指定当前修订号。它会保留历史修订并追加删除记录。**删除受管 Markdown 节点也会删除内容未变的原文件，包括用 `register` 登记的文件。**

```sh
"<SKILL_DIR>/bin/factbase" delete '<FILE_ID>' --expected '<REV>' --json
```

## 启动页面服务

1. [选择项目模板](#选择项目模板)，将模板名填入 `"<SKILL_DIR>/bin/factbase" --project "<PROJECT_DIR>" init --template NAME`。已有自定义页面时，先在[完整副本上切换](references/projects/web-server.md#templates)。
2. 在 `<SKILL_DIR>/fb-cli/repositories.json` [登记各库](references/projects/web-server.md#register)，保留已有条目。每个名称映射到一个知识库根目录。相对路径从注册表所在目录解析。
3. 检查各库应用代码后，用 `serve` [启动服务](references/projects/web-server.md#start)。应用以当前用户权限运行。默认监听本机回环地址的 8000 端口，按需用 `--port` 改端口、`--registry` 指定其他注册表、`--reload` 在开发时重载 Python 代码。

```sh
"<SKILL_DIR>/bin/factbase" serve --help
"<SKILL_DIR>/bin/factbase" serve --port '<PORT>'
```

在各库的 `.factbase/web/` 中[定制或单独运行页面](references/projects/web-server.md#write-pages)。默认页面保持只读，按变更内容[刷新数据或重载代码](references/projects/web-server.md#refresh)。

## WORKFLOW

### 把一份资料整理入库

1. 围绕要回答的问题，标出有依据的陈述及其出处。查找已有对象和来源，涉及同一条知识时[更新原条目](#用新材料更新已有知识)。
2. [浏览目录](#按目录浏览)，按 README 的收录范围和同类条目选位置。没有合适的目录再新建。空库可用 `notes/` 放说明，`entities/` 放动态查询，`helpers/` 放共用取数代码。
3. 定义和适用条件写入 [Markdown](#登记-markdown-文件)，来源披露的数值按期间[记录为观测](#保存原始观测)。登记文件后更新[目录 README](references/entities/directory-readme.md)，标明何时读哪一条。交回条目 ID、文件路径和来源位置。

### 查清一条知识和它的出处

1. 有 ID 或路径就直接读对应条目。只有名称、关键词或字段值时，先[找出候选](#定位与读取实体)，按对象、期间和口径选定条目。
2. 要解释对象之间的联系，查[关系和路径](#建立关系与追踪路径)。要找谁提过它，查[正文引用](#正文引用)。要找哪个节点整体引用它，用 `references`。要核实说法，沿引用回到对应版本的原文，见[固定引用与核对修订](references/modeling/provenance-and-integrity.md)。
3. 给出答案、适用范围和可复核的原文位置。查不到时说明查过的范围和缺少的依据，不据此断言事实不存在。

### 列出一份材料值得提取的维度

1. 先确定要按什么条件筛选或比较。比如跨期比较时，从表头和脚注核对期间边界、单位和统计范围。
2. 对照[已有定义和同类样本](#核对字段和关系)，分清哪些字段由类型要求、哪些只在部分样本中出现，哪些信息已由关系表达。
3. 逐项列出含义、适用对象和原文位置，标明可复用的字段或关系。把来源支持但库里尚未覆盖的维度单列为候选。

### 让知识库支持一个新维度

1. 先看现有字段和关系能否回答问题。含义相同、叫法不同的，沿用原定义并补充说明。
2. 可直接筛选的值用属性，同类对象共用的字段约束放在类型上，两个对象之间的联系用有方向的谓词。[按需扩充定义](#扩充属性类型和谓词)，保留原约束。
3. 选一条有依据的记录补齐信息，按用户的条件查询。交回命中结果，说明适用范围和哪些旧条目仍需补录。

### 把经常变化的值做成可查询的知识

1. 明确查询对象、输入条件、单位和计算口径。要最新值就实时取数，要复算历史值还需保留来源版本和原始观测。
2. [从模板创建 Python 实体](#从模板创建-python-实体)，按记录键只取必要字段。返回结果时保留[输入和来源定位](#管理来源事实与判断)。
3. 用已知样本核对结果。交回实体 ID、查询条件、结果和源记录的位置。

### 用新材料更新已有知识

1. 对照原条目、证据和新材料，判断是更正原说法、新增期间，还是不同口径下的另一种说法。
2. 更正时沿用原 ID，[修订条目](#修订与检查)并说明依据。新期间另记观测，口径不同或互相冲突的陈述分别保留。
3. 沿引用和关系找出受影响的结论，按新证据复核。交回变更前后的修订、结论变化和仍未解决的分歧。

### RULES

- **按问题取舍。** 先说清要回答的具体问题，只保留能改变查询结果、区分对象或帮助核实的信息。
- **按陈述拆分。** 需要独立引用、更新或举证的陈述单独成条。每条都应能脱离原文读懂，数值须带上主体、指标、期间、单位和口径。
- **按知识分类组织和命名。** 先明确对象、所属类别和一条记录代表什么。Schema 标明知识领域，表名说明记录对象，字段名说明属性，节点名标识具体概念。文件路径从大类到小类，目录名表示分类，文件名说明内容，必要时用主体、期间或口径区分。例如，`database/views/cash_flow_statement.py` 表示现金流量表视图，`financial_observation` 标识观测维度，`financial_disclosure` 记录具体修订的数值和来源。优先采用适用标准和领域通用术语，区分标准名称与项目约定。同义复用，异义分名。通用名称由模板统一，专有名称留在实例。改名时保留稳定标识并同步引用。
- **同类实体集中存放。** 将同类知识实体文件放在同一子文件夹，优先复用已有目录。在该目录下建立并维护 [README.md](references/entities/directory-readme.md)，写明收录范围、各实体摘要和写入维度。新建或修改 README 后及时登记，让 `ls` 显示最新目录摘要。
- **凭依据认定对象和关系。** 确认是同一对象才复用 ID，不凭同名合并。只有来源支持关系及其方向时才[连边](#建立关系与追踪路径)，不能从共现推断。
- **逐条标注来源。** Markdown 正文凡有来源，必须先登记或复用可追溯的来源节点，紧贴所支持的陈述写 `[[cite:来源ID]]`，确保 ID 可解析，并注明页、段、表行或记录键。不能只在文末列网址。例如 `销售额按扣除退货款后的净额统计 [[cite:sales_policy]]（第 1 段）。`
- **按需要附上来源。** 用 `write` 的 `--dcterms-references` 让整个节点引用资料及其修订。需要复查具体版本或原句的说法，在引用中保留 `rev` 和 `locator`。纯 Python 动态值可直接返回[来源定位和口径](#管理来源事实与判断)。
- **保留原意和适用范围。** 区分原始陈述、直接观测和派生结果，派生值写明输入和计算方法。区分披露日和数据所属期间，保留原文的不确定性。未披露不填零，冲突说法分别标明来源和范围，同源转载只算一份证据。

## 常见问题与解决办法（FAQ）

**找不到命令，或参数和文档对不上？** 核对当前 Skill 的绝对路径，避免调用全局旧命令或知识库里的同名脚本。用开头的 `schema` 示例核对核心操作。缺少依赖时查[安装指南](README_CN.md#安装)或[英文指南](README.md#install)。

**旧库结构不兼容？** 关闭写入进程，按[迁移说明](references/sdk/references.md#迁移旧版项目)把结构 8 或 9 的项目迁到新目录，在副本执行 `check`。

**已知节点查不到，目录也是空的？** 找到包含原库 `.factbase/facts.sqlite` 的项目根目录。按开头的示例把这个根目录传给 `--project`，别指向 `.factbase/` 本身。

**改了文件，检索仍返回旧内容？** 用原来的项目相对路径重新登记，再用 `log` 核对修订。若报错中有 `"committed":true`，写入已经生效，别重复创建节点。若向量生成失败，恢复提供方后按[索引重建说明](references/retrieval/retrieval-projections.md#vector-recall)处理。

**只想查正文，却匹配到了标题？** 在 `find` 后限定 `--field body`。漏掉预期文件时，检查路径、类型筛选和 `unindexed`。

**同一修订的动态值为什么变了？** 实时读取会重新取数。对比两次结果的期间、记录键、输入字段和来源版本。要复算旧值，回到对应版本的原始记录，单靠实体修订号无法还原外部数据。

**误删了关系，为什么查修订找不回来？** 节点历史不保存关系图。先从备份核对原三元组，再用 `add` 逐条补回。

**服务启动失败、页面返回 404 或仍显示旧版？** 启动失败时检查注册表和报错库的 `.factbase/web/app/main.py`。按登记名访问 `/<REPOSITORY_NAME>/`，宿主根路径 `/` 返回 404。改注册表后重启服务。已有页面需手动合并模板改动，保留本地定制。

## 参考资料

- [安装与入门](README_CN.md#安装)（[英文](README.md#install)）介绍如何安装 PDF 和页面依赖，并用临时库练习登记、连边和查询。
- [存储与备份](docs/architecture.md#state-and-identity)说明哪些数据保存在文件和 SQLite 中、哪些索引可以重建，以及数据库结构不兼容时如何处理。

### 筛选材料、建模与核验证据

- [筛选可入库的事实](references/modeling/knowledge-methodology.md)说明如何评估来源、拆分可独立举证的陈述、辨别同名实体和保留冲突说法。
- [设计节点与关系](references/modeling/knowledge-modeling.md)帮助判断何时把主张单独建成节点，并示范如何定义必填字段、类型继承和关系两端的约束。
- [固定引用与核对修订](references/modeling/provenance-and-integrity.md)示范如何把主张追溯到指定修订的原句，并说明字符偏移、行页编号和 `check` 能发现的问题。
- [从财报提取观测](references/modeling/research-workflow.md)示范如何登记公司、定位原表中的销售额、记录期间与单位，再从观测回查引用。

### 编写目录说明与实体文件

- [编写目录 README](references/entities/directory-readme.md)提供可复制的模板，示范怎样写目录摘要、引导读者选实体，并约定写入时要从来源提取哪些维度。
- [登记 Markdown](references/entities/markdown-entities.md)说明如何填写文件头、绑定 ID、修改后重新登记，以及如何用 `cite` 查找正文提及的目标和来源。
- [编写 Python 实体](references/entities/python-entities.md)说明如何声明元数据、向 `get` 传参，以及如何排查执行超时、返回行数和字节数超限。
- [按指标接入数据库](references/entities/database-examples.md#one-entity-per-metric)示范如何让多个实体共用取数函数、按期间绑定查询参数，并列出 SQLite、PostgreSQL 和 MySQL 的连接设置。可复制 [SQLite 实体模板](templates/research-project/entities/sqlite_example.py)和[取数模块](templates/research-project/helpers/db.py)。

### 定位实体与追踪关系

- [按目录浏览](#按目录浏览)解释 `ls` 的虚拟目录、同名文件夹的访问方式，以及目录摘要取自哪份 README。
- [从线索查到原文](references/retrieval/retrieval.md)按已知名称、字段或关系选择命令，示范如何分开翻阅命中项和直接关系，再按行号或页码回读原文。
- [理解检索排序](references/retrieval/retrieval-projections.md)解释字段分块、向量排序和文本补充匹配。更换模型或排查漏召回时，可核对索引重建步骤和候选预算。

### 调用 SDK 与开发扩展

- [Python SDK 入门](references/sdk/README_CN.md)（[英文](references/sdk/README.md)）说明运行前提、最小读写示例和共享服务的事务边界。
- [项目初始化与能力发现](references/sdk/project.md)示范如何打开已有库、新建项目、查询操作参数和按需加载可信扩展。
- [实体写入与修订](references/sdk/writing.md)示范如何原位登记文件、写入记录、按修订号替换正文或修改一处文字，以及删除指定节点。
- [检索与读取](references/sdk/reading.md)示范如何按目录、别名或字段定位实体，翻页回读原句、查看类型链并按需执行 Python 查询。
- [有向关系与引用](references/sdk/relations.md)区分正文提及、整节点引用和业务关系，示范如何查询两端、统计谓词、追踪路径和移除指定三元组。
- [引用、来源与核查](references/sdk/references.md)示范如何给记录写入引用、沿固定修订回读原文、查询历史、检查项目完整性，以及迁移旧库。
- [逐项核对操作参数](references/sdk/api-reference.md#public-operations)列出库内操作的用途、参数类型、必填项和默认值。
- [选择扩展方式](references/sdk/extensions-and-adapters.md)区分 Python 实体、项目命令、页面应用和远程适配器，说明执行权限与嵌套写入失败的处理方式。

### 复用模板与启动服务

- [选用观测类型](references/modeling/observation-types.md)示范如何单独复制、按依赖登记、写入并更正记录。按[目录](templates/basic-project/types/README.md)选择[数值观测](templates/basic-project/types/Observation.md)或[金额观测](templates/basic-project/types/MoneyObservation.md)。
- [搭建研究项目](templates/research-project/README.md)说明如何配置首页指标、分期查询和可下载原件，以及如何在图谱页查看正文引用与被引用。
- [用本体浏览器追溯来源](templates/Normal/README.md#从图查到来源)说明如何展开邻居、查看实体与连线的依据、沿正文引用跳转、读取固定修订和用节点网址直达。
- [搭建科技公司知识库](templates/tech-company/README.md)示范如何登记类型和谓词、连接公司与产品，并从连线查到原文。
- [从已有项目导出模板](references/projects/template-export.md)列出会清空的字段、原样保留的代码和页面、跳过的本地文件，以及导出前的敏感信息检查。
- [在同一端口托管多个库](references/projects/web-server.md)说明如何登记库路径、挂载 FastAPI 应用、生成带前缀的链接，以及哪些改动需要重启服务。
