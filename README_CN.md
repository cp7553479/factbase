# Factbase 中文指南

Factbase 是为经得起追问的研究准备的本地知识库。财务分析、尽职调查、工程复盘——任何数字或决策早晚会被质疑的地方，"你是怎么知道的"都需要一个笔记自己能给出的答案。

痛感很少来自找不到信息，它在事后悄悄出现。你从申报里引用的数字后来被更正，备忘引用的却已经不存在了。笔记里供应商关系指向了相反方向，直到模型出问题才有人发现。你把分项加出来的合计，口径其实和公司披露的总额不同。一个你深信的判断再也无法复现，因为笔记留下了结论，丢掉了结论背后的原文。

四个想法塑造了这个工具。你定义的**本体**让条目、字段和关系拥有共同的含义。**溯源**把每条判断绑定到它出自的段落和版本。**两类知识**并存：按披露原样记录的报告值，和在提问那一刻才从数据库读取的动态值。一切都保持**本地**——归你所有的纯 Markdown 文件、旁边的一个 SQLite 文件，没有账号，也不依赖云服务。

命令行适合临时查证；需要反复执行的查询可以写进 Python 脚本；也可以在本地图谱浏览器里，从一家公司走到它的产品、客户和背后的申报文件。如果你读申报、写备忘，可以先读[回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)，一口气看完整条闭环。

[English guide](README.md) · [文档目录](docs/README_CN.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

## 随领域生长的本体

可以从纯笔记开始，第一周通常不需要词汇表。当同一个区分反复出现时，把它定义一次，别在每条笔记里重述。

**类型**是一份可编辑的 Markdown 文件，写明必填字段——主体、期间、单位，按你的领域需要来。**谓词**是有名称、有方向的关系，可以声明两端允许的类型，`add` 会拒绝破坏规则的连线。类型可以继承其他类型，比如 `money_observation` 继承 `numeric_observation` 的全部字段，再加一个币种。定义登记之后，按它写入的记录共享同一套字段名和约束。没有这份共同的形状，自由文本会悄悄分叉：`revenue`、`Revenue` 和"总营收"作为不同的字符串堆在一起，任何筛选都无法再把它们合起来。有了它，半年后写下的筛选、比较或图谱查询，含义和写下那天完全一致。

`init --template` 会把起步本体复制进项目。模板只补缺失文件，不登记任何东西；读一遍定义，改掉不合适的，再登记需要的部分。

| 模板 | 提供什么 |
| --- | --- |
| `basic-project` | 数值与金额观测类型，带期间、单位和币种 |
| `tech-company` | 公司、人物、产品、模型等类型，以及接好图谱浏览器的来源与指标目录 |
| `research-project` | 把投资判断和它依据的记录连起来的研究页面 |
| `ontology-project` | 只读本体浏览器本身 |

## 可以审计的溯源

每条判断都能带上自己的证据。`cite` 把一句原文和它的位置固定在来源文件的某个修订上，`put --evidence` 把这条引用挂到记录，`read --trace` 显示原文和一个 `verified` 标记，告诉你引文是否仍在记录的位置。来源文件后来被改动时，`check` 会报告漂移，直到文件重新登记。

历史按条目保留，`@alder_founding#1` 这样的固定读取返回的，正是几个月前备忘引用的那份内容——原句、字段、数值都在。申报后来被更正时，更正成为它旁边的修订 2。备忘和当前申报都核对得起，两者的差异摆在 `log` 里，而不是存在某个人的记忆里。

有一点要说清楚。Factbase 核对的是文字和位置，从不判断一句话是否为真。判断仍然是你的，变化在于：任何人都能检查你读的是什么、什么时候读的、来源现在是否还是同样的说法。

## 报告值与动态值

研究项目里有两种数字，需要不同的处理方式。

披露过一次的数值——季度收入、采购承诺、员工人数——适合存成**记录**：一个带期间、单位和币种的条目，数值按十进制字符串原样保留。单位照录原文，Factbase 从不替你换算币种或单位。类型可以把这些字段设为必填，缺了期间的记录根本写不进去。

加总是另一个陷阱。公司披露的总额和你把分项加出来的合计，是口径不同的两个事实——申报总额可能包含分项里根本没列的项目。每个数字按披露原样记录；真正需要合计时，把它写成独立的记录，写明口径、附上引用。任何东西都不会被悄悄混在一起。

一直在变化的数值不必抄进记录。复制粘贴必然过期——得有人记得刷新，读的人还得猜它有多旧。一小段 **Python 条目**在你提问的那一刻从数据库读取，没有要刷新的东西，也没有要怀疑的东西。条目文件不变，答案跟着数据走。

经验法则很简单。披露过的记下来，当下真实的去查询。要复现一份旧备忘，读它引用的那条记录修订——实时读取只服务于现在。实时读取以你的权限执行代码，`--raw` 显示已登记的声明，`--safe` 跳过所有扩展。

## 为被追问的研究而生

上面每一种失效，都有一个对应的习惯去接住它。把申报、纪要或规格书登记为来源，引用数字出自的原句，再把数字连同期间和单位存成观测记录——申报更正后你的引用安然无恙，你读到的和公司现在说的差在哪里，`log` 里看得清清楚楚。用有向关系连接各方——公司到产品、投资方到公司、供应商到产能协议——写反的方向是一条看得见、改得掉的数据，而不是散文里一句半记得的话。tech-company 模板还提供一套约定，把每条关系绑到支撑它的原文，并把披露性质随记录保存，发行人的预期永远不会在你笔记里伪装成已签的合同。

有人在备忘里质疑某个数字时，`read --trace` 从数字走到原句，用的是你当时读到的那一版。这一条命令，是"为结论辩护"和"从头重做"之间的差别。

[回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)用毛利问题完整演示这个循环。[公开申报文件练习](references/modeling/research-workflow.md)只登记申报网址和定位，不抓取内容，全程可离线复现。当问题变成"这个决策还成立吗"，[复盘一次发布决策](docs/release-decision_CN.md)把记录证据和实时测试结果放在同一条时间线上。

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

后续示例都在这个终端运行。`FB` 指向安装好的命令，`FB_ROOT` 是示例用来找模板的仓库目录，`PYTHON` 在同一个环境里运行脚本。请把实际使用的知识库放在仓库之外的独立目录，下面的示例会在临时目录里创建一个。要检索 PDF 文本，安装时把 `'./fb-cli'` 换成 `'./fb-cli[pdf]'`。

## 快速开始

先在临时目录创建项目，登记一份 Markdown 文件，然后搜索并读取它。想用自己的文件练习，可以在项目目录里运行，并换成实际路径。

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
printf '%s\n' '# Project notes' 'Keep the original records.' > notes.md
"$FB" register notes.md
"$FB" find 'original records' --field body --json
"$FB" read notes --field body --json
```

`find` 返回笔记和命中的片段，`read` 显示正文。文件名给这份笔记提供了 ID `notes`。接下来四个小节沿用同一个项目。

### 保留当时的原文

历史按条目保留。更正笔记并重新登记后，两个版本都还能读。

```sh
printf '%s\n' '# Project notes' 'Keep the original records; review after the audit.' > notes.md
"$FB" register notes.md
"$FB" log notes --json
"$FB" read '@notes#1' --field body --json
"$FB" read notes --field body --json
```

`log` 列出修订 1 和 2。带 `@notes#1` 的固定读取返回原句，普通读取返回当前内容。没有任何内容被覆盖。

### 给陈述附上证据

一条判断可以指向它依据的原文。先登记来源文件和它描述的主体，固定引文，再把判断连同这条引用一起写入。

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
printf '%s\n' '# Alder Optics' 'An optics company kept as the example subject.' > alder.md
"$FB" register alder.md
"$FB" cite '@founding#1' --id founding_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics was founded on 11 April 2019"}'
"$FB" put 'Alder Optics was founded on 11 April 2019' claim '{"value":{"date":"2019-04-11"}}' --id alder_founding --evidence '[{"id":"founding_line","rev":1}]'
"$FB" add alder_founding describes alder
"$FB" read alder_founding --trace
```

`cite` 保存引文和位置，固定在 `founding` 的修订 1 上。`put` 把判断记录连同这条引用一起写入，`add` 登记一条有向关系，两端节点必须先存在。`read --trace` 列出引用并显示 `verified: true`，表示在那一版对应位置找到了这句原文。

### 更正一条陈述

来源变了，就把更正记录下来，让更早的原文仍然可读。

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
"$FB" cite '@founding#2' --id corrected_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics was founded on 18 April 2019"}'
"$FB" put 'Alder Optics was founded on 18 April 2019' claim '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 --evidence '[{"id":"corrected_line","rev":1}]'
"$FB" log alder_founding
"$FB" read '@alder_founding#1' --field date
```

`--expected 1` 告诉 `put` 你认为当前修订是哪一版。如果另一个终端先写入了修订 2，这次写入会因修订冲突而失败，什么都不会改。`log` 列出两个修订，固定读取仍然返回 `2019-04-11`。

### 记录一个披露值

给披露数值一个共同的形状，筛选和比较才能在之后成立。把观测类型复制进项目，登记类型，然后连同引文写入一条数值。

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
printf '%s\n' 'Alder Optics reported second-quarter revenue of 42.0 million USD.' > revenue.md
"$FB" register revenue.md
"$FB" cite '@revenue#1' --id revenue_line --locator '{"field":"body","line":1,"offset":0,"quote":"Alder Optics reported second-quarter revenue of 42.0 million USD"}'
"$FB" put 'Alder Q2 revenue' numeric_observation '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' --id alder_q2_revenue --evidence '[{"id":"revenue_line","rev":1}]'
"$FB" read alder_q2_revenue --trace
```

这个类型要求主体、指标、期间、数值和单位，缺任何一项都写不进去。金额保持十进制字符串——读回来时 `"42.0"` 还是 `"42.0"`。金额记录用 `money_observation` 类型，它继承 `numeric_observation`，额外要求币种。

## 写之前需要知道的

- 一个项目等于它的文件加上 `.factbase/facts.sqlite`。两者要一起备份；重新登记文件无法重建关系、结构化记录和修订历史。
- 关系没有历史。只保存当前集合，不带筛选的 `remove` 会清空全部关系。
- `delete` 在文件自登记后未被修改时会连文件一起删除，包括你原位登记的文件。
- 数据库 schema 带版本号，没有自动迁移。遇到不支持的 schema，Factbase 会拒绝打开这个库。
- `find --type` 只匹配声明的类型本身，不包含子类型。
- 在没有 `.factbase/` 的目录里运行命令，会在那里创建一个空项目。请先进入项目目录，或用 `--project DIR` 指定。
- 项目代码以你的权限运行。大多数操作会先加载 `.factbase/app.py`，包括顶层 `--help` 和 `schema`；实时读取会执行对应的 Python 条目。给命令加 `--safe` 可以两项都跳过。

## 常用命令

| 你想做什么 | 用什么 |
| --- | --- |
| 浏览已登记的文件 | `ls` |
| 按文字、字段或筛选条件找条目 | `find` |
| 把名称或别名解析成 ID | `resolve` |
| 匹配一条关系，或列出它的某一端 | `triples`、`subjects`、`predicates`、`objects` |
| 跨多跳查找，或求两点之间的路径 | `trace`、`path` |
| 读某个字段或某个历史版本 | `read`，用 `@ID#REV` 固定修订 |
| 列出改动，检查整个项目 | `log`、`check` |

[检索指南](references/retrieval/retrieval.md)用可运行的示例解释筛选、翻页和片段。

## 页面服务

要在浏览器里打开项目，先安装网页依赖，再把页面模板复制到项目中。

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

[本体浏览器模板（中文指南）](templates/ontology-project/README.md)会把页面文件放入 `.factbase/web/`。按[服务指南](references/projects/web-server.md)把项目加入 `repositories.json` 并启动服务，访问 `http://127.0.0.1:8000/NAME/`，将 `NAME` 换成登记的名称。服务启动时会导入所有已登记的网页应用，请只添加可信项目。

图谱视图按你的本体原样渲染。点开节点能看到字段和正文，引用与来源链接集中在批注区；点开连线能看到主体、谓词、客体，以及它背后的依据记录。节点上的加号一次展开全部直接邻居，类型视图显示字段、上位类型和直接实例，继承用虚线画出。搜索、键盘导航和 `?node=ID` 深链接都随模板提供。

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

- [科技公司本体（中文指南）](templates/tech-company/README.md)，以及它依赖的[观测类型（中文）](templates/basic-project/types/README.md)

对比与设计：

- [Factbase 适合什么](docs/product-overview_CN.md)、[与图数据库和 Wiki 的对比](docs/ontology-comparisons.md)，以及背后的[架构](docs/architecture_CN.md)

面向 Agent 与脚本：

- [Agent 工作流](SKILL.md)、[Python SDK](references/sdk/README_CN.md) 和[操作参考](references/sdk/api-reference.md)

## 开发验证

欢迎通过 [Pull Request](https://github.com/cp7553479/factbase/pulls) 贡献代码和文档。仓库目前关闭了 Issues。如果提交的是修复或可复现的问题，请写明步骤、预期结果和实际结果。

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
