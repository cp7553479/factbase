# Factbase 中文指南

Factbase 是面向需要经受审视的研究工作的本地知识库，适用于财务分析、尽职调查、工程复盘等场景。在这类工作中，结论可能在写下很久之后被重新检验，每条判断的依据都应保持可查。

![原始资料中标出的内容被写入一条记录，再与其他条目关联。](docs/images/factbase/overview.png)

工具的设计围绕四个想法。由使用者定义的**本体**使条目、字段和关系拥有共同的含义。**溯源**把每条判断绑定到它出自的段落和版本。两类知识并存：报告值按披露原样记录，动态值在请求时从数据库读取。全部数据保持**本地**，仅由纯 Markdown 文件和旁边的一个 SQLite 文件组成，不依赖账号和云服务。

命令行适合临时查询，Python SDK 适合脚本化检索，本地星图以可视化方式呈现本体，可以从公司走到产品、客户和背后的申报文件。[回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)完整演示了这条工作流。

[English guide](README.md) · [安装](#安装) · [快速开始](#快速开始) · [文档目录](docs/README_CN.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

## 随领域生长的本体

项目声明使用[标准 RDF 词汇](references/sdk/vocabulary.md)。`schema` 汇总已登记和 `ontology.ttl` 中声明的类与属性。`triples --semantic` 标明显式陈述和推断结论。在根目录放入 `shapes.ttl` 后，随 Factbase 安装的 pySHACL 会在提交前校验。

项目可以从纯笔记开始，初期不要求词汇表。当同一区分在多条记录中反复出现时，应将其定义一次，避免在每条笔记中重复表述。

**类型**是一份可编辑的 Markdown 文件，按领域需要声明必填字段，例如主体、期间或单位。对象属性给有向关系命名。定义域和值域用于推断端点所属的类。用 [SHACL 形状](references/sdk/vocabulary.md)拒绝不合规的连线。类型可以继承其他类型，例如 `money_observation` 继承 `numeric_observation` 的全部字段，并增加币种。定义登记之后，按其写入的记录共享同一套字段名和约束。缺少这一共同结构，自由文本会分叉，`revenue`、`Revenue` 和"总营收"作为不同字符串累积，任何筛选都无法将其合并。具备这一结构，筛选、比较或图谱查询在项目存续期间都保持原有含义。

`init --template` 会把起步本体复制进项目。模板只补齐缺失文件，不执行登记；应先阅读定义，调整不合适的部分，再登记需要使用的定义。

| 模板 | 提供什么 |
| --- | --- |
| `basic-project` | 数值与金额观测类型，带期间、单位和币种 |
| `tech-company` | 公司、人物、产品、模型等类型，以及接好星图浏览器的来源与指标目录 |
| `research-project` | 把投资判断和它依据的记录连起来的研究页面 |
| `Normal` | 只读星图浏览器和可选的[财务披露库](templates/Normal/database/README.md) |

## 可以审计的溯源

每条判断都能附带自己的依据。Markdown 陈述在原处用 `[[cite:ID]]` 提及来源，`cite` 列出这些目标。记录则整体引用一个来源节点：`write --dcterms-references` 固定来源修订，并可附上批注和它在来源中的位置。`references` 列出一个节点的引用，以及引用它的节点。来源文件随后被改动时，`check` 会报告漂移，直到文件重新登记。

历史按条目保留，`@alder_founding#1` 这样的固定读取返回的，正是数月前备忘引用的那份内容，包括原句、字段和数值。来源随后被更正时，更正成为其旁边的修订 2。备忘与当前申报均可核对，两者的差异记录在 `log` 中。

有一条边界需要强调。Factbase 保留对当时所读修订的引用，不评判一句话是否为真，也不评判来源是否支持它，该判断仍属于作者。记录带来的变化是，任何读者都能读到同一修订，并查看来源现在是否仍是同样的表述。

记录"谁作出了陈述"是验证真伪之外最可行的替代。发行人的预期、对手方对同一安排的转述、法院文书和媒体的摘要，是四种不同的主张。字段由使用者定义，因此应在记录上标明披露性质。预期与已签合同并置阅读时，能够支撑两者单独都无法支撑的结论。

## 报告值与动态值

研究项目包含两类数值，需要不同的处理方式。

披露过一次的数值，如季度收入、采购承诺或员工人数，适合存成**记录**，即一个带期间、单位和币种的条目，数值按十进制字符串原样保留。单位照录原文，Factbase 不做币种或单位换算。类型可将这些字段设为必填，此时缺少期间的记录无法写入。

合计需要同样的纪律。公司披露的总额与按分项计算的加总，是口径不同的两个事实，申报总额可能包含分项中未列出的项目。每个数字按披露原样记录；需要合计时，将其写成独立的记录，写明口径并附上引用。

持续变化的数值不必抄进记录。一小段 **Python 条目**在请求时从数据库读取，因此任何时候查看都是当前值。条目文件保持不变，返回值随数据变化。

一般原则是披露值照实记录，当前值实时查询。要复现一份旧备忘，读取其引用的记录修订，实时读取只服务于现在。实时读取以使用者权限执行代码，`--raw` 显示已登记的声明，`--safe` 跳过所有扩展。

![Factbase 架构图，展示本地项目如何存储知识并提供查询。](docs/images/factbase/architecture.zh.svg)

*项目文件和 SQLite 数据库共同构成知识库。*

## 面向经受审视的研究工作

```mermaid
flowchart TD
    A["选取证据，登记来源"]:::source --> B["写下陈述，固定来源版本<br/>关联实体，查询并复用记录"]:::record
    B --> C["权衡证据，形成新判断"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

*哪些证据支持陈述、能据此得出什么结论，都由研究者判断。*

保护结论的区分在记录阶段建立。将申报、纪要或规格书登记为来源。把数字连同期间、单位和指向来源修订的引用存成观测记录。来源更正后原有引用保持完整，当时读到的内容与公司当前表述之间的差异在 `log` 中可见。以有向关系连接各方，例如公司到产品、投资方到公司、供应商到产能协议，方向是数据自身的属性，可随时核对。tech-company 模板提供一套约定，将每条关系绑定到支撑它的原文，并随记录保存披露性质，预期数据始终可与已签约义务区分。

当记录中的某个数字受到质疑时，`references` 给出实际读到的来源修订，固定读取把它取回。这一步区分了为结论辩护与从头重做。

同样的实践可以扩展到自动化流水线。捕获 worker 交付原始摘录，统一写入者将记录连同引用写入，`check` 报告所有文件已与登记不符的条目，发布前先做一次固定读取回读。无论写入者是个人还是脚本，门禁都是同一个。

[回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)以毛利问题完整演示这条工作流。[公开申报文件练习](references/modeling/research-workflow.md)只登记申报网址和定位，不抓取内容，全程可离线完成。当问题变为某个决策是否仍然成立时，[复盘一次发布决策](docs/release-decision_CN.md)将记录证据与实时测试结果结合在一起。

## 安装

准备好 Git、兼容 POSIX 的 shell 和 Python 3.11 或更高版本。按需替换下面的 Python 命令名。如果已有源码，进入仓库根目录，跳过前两行。

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

后续示例都在这个终端运行。`FB` 指向安装好的命令，`FB_ROOT` 是示例用于查找模板的仓库目录，`PYTHON` 在同一环境中运行脚本。实际使用的知识库应放在仓库之外的独立目录，下面的示例会在临时目录中创建一个。需要检索 PDF 文本时，安装时将 `'./fb-cli'` 换成 `'./fb-cli[pdf]'`。

## 快速开始

在临时目录中创建项目，登记一份 Markdown 文件，然后搜索并读取。要用自己的文件练习，请在项目目录中运行命令，并替换为实际路径。

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
printf '%s\n' '# Project notes' 'Keep the original records.' > notes.md
"$FB" register notes.md
"$FB" find 'original records' --field body --json
"$FB" read notes --field body --json
```

`find` 返回笔记及命中的片段，`read` 显示正文。文件名即该笔记的 ID `notes`。后续四个小节沿用同一项目。

### 保留当时的原文

历史按条目保留。更正笔记并重新登记后，两个版本均可读取。

```sh
printf '%s\n' '# Project notes' 'Keep the original records; review after the audit.' > notes.md
"$FB" register notes.md
"$FB" log notes --json
"$FB" read '@notes#1' --field body --json
"$FB" read notes --field body --json
```

`log` 列出修订 1 和 2。带 `@notes#1` 的固定读取返回原句，普通读取返回当前内容。没有任何内容被覆盖。

### 让陈述引用来源

一条判断可以引用其依据的原文。先登记来源文件及其描述的主体，再写入判断，并附上指向来源修订和原句的引用。

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
printf '%s\n' '# Alder Optics' 'An optics company kept as the example subject.' > alder.md
"$FB" register alder.md
"$FB" write '{"value":{"date":"2019-04-11"}}' --rdfs-label 'Alder Optics founding date' --rdf-type claim --id alder_founding --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019"}}]'
"$FB" add alder_founding describes alder
"$FB" references alder_founding
```

`write` 将陈述的 `dcterms:references` 固定到 `founding` 的修订 1。`references` 列出该修订及所引原句。`add` 另行写入有向关系 `alder_founding → describes → alder`，两端节点必须已存在。

### 更正一条陈述

登记更正后的来源，再判断是否需要修改陈述。本例中，来源更正了公司的成立日期，因此我们也要更新陈述。

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019"}}]'
"$FB" log alder_founding
"$FB" read '@alder_founding#1' --field date
```

`--expected 1` 向 `write` 声明当前修订版本。若另一终端已先写入修订 2，本次写入将因修订冲突而失败，数据不会改变。`log` 列出两个修订。固定读取仍返回 `2019-04-11`。

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

*左侧是陈述的两次修订，箭头指向右侧各自固定引用的来源修订。作者查阅更正后的来源，将成立日期从 2019-04-11 改为 2019-04-18。*

### 记录一个披露值

为披露数值建立共同结构，筛选和比较才能在之后成立。将观测类型复制进项目，登记其中一个，再连同引用写入一条数值。

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
printf '%s\n' 'Alder Optics reported second-quarter revenue of 42.0 million USD.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' --rdfs-label 'Alder Q2 revenue' --rdf-type numeric_observation --id alder_q2_revenue --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" references alder_q2_revenue
```

该类型要求主体、指标、期间、数值和单位，缺少任何一项都无法写入。金额保持十进制字符串，读回时 `"42.0"` 仍为 `"42.0"`。`money_observation` 类型继承 `numeric_observation`，并额外要求币种。

## 写之前需要知道的

- 一个项目等于它的文件加上 `.factbase/facts.sqlite`。两者要一起备份；重新登记文件无法重建关系、结构化记录和修订历史。
- 关系没有历史。只保存当前集合，不带筛选的 `remove` 会清空全部关系。
- `delete` 在文件自登记后未被修改时会连文件一起删除，包括你原位登记的文件。
- 数据库 schema 带版本号。Factbase 会拒绝由不支持的 schema 写入的数据库。结构 8 或 9 的项目用[迁移脚本](references/sdk/references.md#迁移旧版项目)转换到新目录。
- `find --rdf-type` 只匹配声明的类型本身，不包含子类型。
- 在没有 `.factbase/` 的目录里运行命令，会在那里创建一个空项目。请先进入项目目录，或用 `--project DIR` 指定。
- 项目代码以你的权限运行。大多数操作会先加载 `.factbase/app.py`，包括顶层 `--help` 和 `schema`；实时读取会执行对应的 Python 条目。给命令加 `--safe` 可以两项都跳过。

## 常用命令

| 你想做什么 | 用什么 |
| --- | --- |
| 浏览已登记的文件 | `ls` |
| 按文字、字段或筛选条件找条目 | `find` |
| 把名称或别名解析成 ID | `resolve` |
| 写入记录、Markdown 正文或文件引用 | `write` |
| 匹配一条关系，或列出它的某一端 | `triples`，配合 `distinct` |
| 列出正文提及或整节点引用 | `cite`、`references` |
| 跨多跳查找，或求两点之间的路径 | `trace`、`path` |
| 读某个字段或某个历史版本 | `read`，用 `@ID#REV` 固定修订 |
| 列出改动，检查整个项目 | `log`、`check` |

[检索指南](references/retrieval/retrieval.md)用可运行的示例解释筛选、翻页和片段。

## 页面服务

要在浏览器里打开项目，先安装网页依赖，再把页面模板复制到项目中。

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

[通用模板 Normal（中文指南）](templates/Normal/README.md)把页面装入 `.factbase/web/`，把可选的[财务披露库](templates/Normal/database/README.md)文件放入 `database/`。初始化只复制文件，不会载入示例数据、创建财务表或登记查询。按[服务指南](references/projects/web-server.md)把项目加入 `repositories.json` 并启动服务，访问 `http://127.0.0.1:8000/NAME/`，将 `NAME` 换成登记的名称。服务启动时会导入所有已登记的网页应用，请只添加可信项目。

首页和各节点页面都以星图打开。与中心节点直接相连的节点按类型聚成星群。

![星图全景，中心节点周围的关联节点按类型分组。](docs/images/factbase/graph.png)

*用 Normal 模板搭建的虚构示例，展示 Alder Optics 与产品、设施和资料的关系。*

单击节点查看字段和正文，整节点引用以来源卡片显示在批注区，正文提及与关系一同列出。双击节点将它移到星图中心。点击 ＋ 或 − 可原地展开或收起直接关系。选中连线显示主体、谓词、客体及支持它的关系依据记录及其引用，类型视图显示字段、上位类型和直接实例，并以虚线表示继承。

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="成立日期陈述 alder_founding#1 及其引用的 founding#1 原句"></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Alder Optics 四个季度的合成收入与利润数据，单位为百万美元"></a>
</p>

*左图显示更正前的成立日期 `2019-04-11` 和引用的来源 `founding#1`。右图显示动态节点通过只读查询返回的四个季度的收入和利润，均为合成数据。*

每个节点有自己的网址，即其文件在项目内的相对路径，没有文件的节点用 `@ID`，刷新后回到同一节点，前进和后退恢复之前的视图。搜索、键盘导航和深浅主题均由模板提供。

## 保存项目

**项目文件和 `.factbase/facts.sqlite` 要一起备份。** 只靠文件无法恢复关系、结构化记录和修订历史。[数据归属与恢复说明](docs/architecture_CN.md#数据归属与身份)列出了需要保留的内容。请自行用 Git 管理文件历史。只有 `init --git` 会尝试初始化本地 Git 仓库。

## 接下来读什么

完整案例：

- [查找专利并沿关系探索](docs/patent-lookup_CN.md)
- [回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)，接着读[公开申报文件练习](references/modeling/research-workflow.md)
- [复盘一次发布决策](docs/release-decision_CN.md)，包含实时测试结果

手册：

- [Markdown 条目与 front matter](references/entities/markdown-entities.md)、[搜索、筛选与翻页](references/retrieval/retrieval.md)
- [引用与完整性检查](references/modeling/provenance-and-integrity.md)，以及更短的[来源指南](docs/source-evidence-guide_CN.md)
- [指标类型](references/modeling/observation-types.md)、[CLI 指南](docs/cli-guide_CN.md)

模板：

- [通用模板 Normal（中文指南）](templates/Normal/README.md)、[科技公司本体（中文指南）](templates/tech-company/README.md)，以及它依赖的[观测类型（中文）](templates/basic-project/types/README.md)

对比与设计：

- [Factbase 适合什么](docs/product-overview_CN.md)、[与图数据库和 Wiki 的对比](docs/ontology-comparisons.md)，以及背后的[架构](docs/architecture_CN.md)

面向 Agent 与脚本：

- [Agent 工作流](SKILL.md)、[Python SDK](references/sdk/README_CN.md) 和[操作参考](references/sdk/api-reference.md)

## 开发验证

欢迎通过 [Issue](https://github.com/cp7553479/factbase/issues) 和 [Pull Request](https://github.com/cp7553479/factbase/pulls) 贡献代码和文档。[贡献指南](CONTRIBUTING_CN.md)说明了缺陷报告、文档问题和功能请求各自必须包含的内容。

在自己的 fork 或本地仓库中创建分支。遵循[工程规则](AGENTS.md)，一次聚焦一项改动，同步更新受影响的示例和文档。调整公开操作时，按 schema 更新 [API 参考](references/sdk/api-reference.md)，并确认你改动的页面是否有测试固定了措辞。

测试位于 `fb-cli/tests`。用[安装](#安装)时建好的环境运行测试和代码风格检查。

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

通过时，pytest 会列出通过的测试数，Ruff 会显示 `All checks passed!`，`git diff --check` 没有输出。

推送分支，向 `cp7553479/factbase:main` 提交 PR，说明改动内容、运行过的检查及结果。

## 许可证

Factbase 使用 [Apache 2.0 许可证](LICENSE.md)。
