# Factbase 中文指南

Factbase 是供研究者和 AI 助手使用的本地知识库。写下判断时，把引用的原文和版本一起保存。即使资料后来改了，你仍能查到当时的那句话。

假设你根据公司介绍在报告里写下“Alder Optics 成立于 2019 年 4 月 11 日”，并附上出处。公司后来把日期更正为 4 月 18 日。**当时的原文怎么写？报告该不该改？**

- **初次使用**，先[安装](#安装)，再跟着[快速开始](#快速开始)在命令行试一遍。用一份普通 Markdown 笔记就能搜索原文、回看更正前的内容，无需先定义类型。
- **已有项目或一批笔记**，先看[怎样接入自己的资料](#接入自己的资料)，也可以[在浏览器里看关系](#页面服务)。
- **用 AI 助手**，可以直接给它[一条查证任务](#让-ai-助手核对资料)。

[English guide](README.md) · [文档目录](docs/README_CN.md) · [Python SDK](references/sdk/README_CN.md) · [操作参考](references/sdk/api-reference.md)

![从资料中选取原文，写成记录，再关联到其他条目。](docs/images/factbase/overview.png)

## 安装

需要 Git、Bash 或 Zsh，以及 Python 3.11 或更高版本。运行 `python3 --version` 查看版本。若为 3.11 或更高，可用 `python3` 替换下方的 `python3.11`。已有源码时，进入仓库根目录，跳过前两行。

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

保持这个终端打开。`FB` 指向安装好的命令，`FB_ROOT` 指向提供模板的源码目录，`PYTHON` 用于运行同一环境里的脚本。需要检索 PDF 正文时，安装包选 `'./fb-cli[pdf]'`。

## 快速开始

在同一终端按顺序运行。临时目录 `$PROJECT` 可能被系统清理，只用来练习。下面的 `>` 会覆盖同名文件。要长期保存笔记，请看[接入自己的资料](#接入自己的资料)。

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
```

### 找回一份笔记

把虚构公司 Alder Optics 的介绍存成 Markdown 文件，原位登记。文件留在原处，Factbase 保存这次登记的正文。

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
```

输出中的 `[founding#1]` 表示条目 `founding` 的第 1 次修订。用公司名检索正文，再按 ID 读回整篇笔记。

```sh
"$FB" find 'Alder Optics' --field body
"$FB" read founding
```

搜索结果的 `snippet` 和读回的正文里都有这句话。

> Alder Optics was founded on 11 April 2019.

### 写报告时记下依据

假设你正撰写报告。这里只保存其中一条陈述，整份报告仍由你保管。在 Markdown 里写 `[[cite:founding]]` 可以提及资料，`cite` 能列出这些提及，但不会固定版本。要留下这条陈述的依据，用 `--dcterms-references` 指明来源修订、行号和原句。

```sh
"$FB" write '{"value":{"date":"2019-04-11"}}' \
  --id alder_founding --rdfs-label 'Alder Optics founding date' --rdf-type claim \
  --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019."}}]'
```

这条陈述的 ID 是 `alder_founding`，日期存放在 `value` 里。`claim` 是本例自取的类型名，首次使用时隐式创建，没有必填字段。

### 保留当时的原文

公司把成立日期更正为 4 月 18 日。Factbase 不监听编辑过程，改完文件要重新登记。

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
```

来源已更新，先查陈述引用的是哪一版，再对照两版原文。

```sh
"$FB" references alder_founding
"$FB" log founding
"$FB" read '@founding#1'
"$FB" read founding
```

`references` 仍返回 `id: founding`、`rev: 1` 和第 1 行的引文。`log` 列出两次来源修订。最后两次读取显示以下内容。

```text
founding · entity [founding#1]
Alder Optics was founded on 11 April 2019.

founding · entity [founding#2]
Alder Optics was founded on 18 April 2019.
```

`founding.md` 里只留下 4 月 18 日的说法。SQLite 保留了两次登记的正文。未登记就被覆盖的内容无法回查。

### 更正一条陈述

核对原文后，如果决定采纳更正，就同时更新日期和引用。

```sh
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 \
  --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019."}}]'
"$FB" read '@alder_founding#1' --field date
"$FB" read alder_founding --field date
```

`--expected 1` 指陈述当前应为修订 1。有人先改过它，写入就会因冲突失败。本次写入保留类型和名称，整体替换 `value` 和引用列表。两次读取分别得到 `2019-04-11` 和 `2019-04-18`。

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

### 追查旧陈述的出处

陈述和来源各自编号，修订号恰好相同。查旧陈述时，先用 `--rev 1` 指定**陈述**的修订，再按返回的来源 ID 和修订号读原文。

```sh
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

旧引用仍指向 `founding#1`，读到的是 4 月 11 日。若当时没有保存引用，事后补录只能说明今天选择了哪份依据。

接下来的公司、收入和网页示例都在快速开始的同一临时目录中运行。请勿在真实笔记目录执行。若换了终端且未设置 `PROJECT`，请先从安装步骤恢复环境变量，再重新完成快速开始。

## 关联公司

先登记公司，再从成立日期记录指向公司。两端节点都要存在，关系名 `describes` 可以自选，无需预先登记。固定引用不会自动建立这条关系。

```sh
printf '%s\n' '# Alder Optics' > alder.md
"$FB" register alder.md
"$FB" add alder_founding describes alder
"$FB" triples --subject alder_founding
```

查询结果的 `items` 中有一条有向关系 `alder_founding → describes → alder`。

## 记录一个披露值

要比较多季收入，可以把主体、指标、期间、数值和单位设为必填字段。模板只补齐缺失文件，不自动登记。先复制，再登记需要的类型。

```sh
"$FB" init --template basic-project
"$FB" register types/Observation.md
```

[类型文件](templates/basic-project/types/Observation.md)头部的 `rdf:type: owl:Class` 声明这是一个类，`id: numeric_observation` 给出了写入时使用的类型名。即使提示目录说明 `types/README.md` 尚未登记，类型也已可用。以下数字为虚构示例。

```sh
printf '%s\n' 'Alder Optics reported revenue of 42.0 million USD for Q2 2027.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' \
  --id alder_q2_revenue --rdf-type numeric_observation \
  --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" read alder_q2_revenue --field value
```

用十进制字符串保留原文的 `"42.0"`。Factbase 不换算单位或币种。若要单独要求币种，接着登记 `types/MoneyObservation.md`。`money_observation` 继承上面的五个字段，另要求 `currency`。

## 报告值与动态值

报告中的收入可以按修订回查。要看数据库此刻能查到的收入，可在项目里登记 [Python 条目](references/entities/python-entities.md)。实时读取时，项目代码连接自己指定的数据源，例如另一套财务数据库。结果取决于数据源的更新进度。用 `"$FB" --safe read ID --raw` 可查看登记内容，跳过项目扩展和实时查询。

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="成立日期陈述 alder_founding#1 及所引的 founding#1 原句"></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Alder Optics 四个季度的模拟收入与利润，单位为百万美元"></a>
</p>

*左图的原句可以按修订取回。右图是一次查询得到的模拟数据，Factbase 不会自动存档查询结果。*

如果要把查询结果作为判断依据，请另存当时的结果，写明时间、来源和口径，再登记并引用。公司披露的总额和自己按明细算出的合计也应分开记录。证据能否支持结论，由你判断。

```mermaid
flowchart LR
    A["登记原始资料"]:::source --> B["记录陈述并引用原文版本"]:::record
    B --> C["核对证据，作出判断"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

## 页面服务

先完成[快速开始](#快速开始)，在同一终端用 `Normal` 模板打开示例项目。只启动可信项目，`serve` 会以你的权限导入注册表中的所有网页应用，不接受 `--safe`。

```sh
cd "$PROJECT"
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

重复执行 `init` 只补齐缺失文件。下面用临时注册表启动服务，保留已有的 `repositories.json`。键名 `library` 决定访问路径 `/library/`。

```sh
REGISTRY=$(mktemp)
"$PYTHON" -c 'import json, pathlib; print(json.dumps({"library": str(pathlib.Path.cwd())}))' > "$REGISTRY"
"$FB" serve --registry "$REGISTRY"
```

打开[星图首页](http://127.0.0.1:8000/library/)，或直接查看[更正前的陈述](http://127.0.0.1:8000/library/@alder_founding?rev=1)。展开批注，点击“查看引用记录”，即可在 `founding.md?rev=1` 读到 `11 April 2019`。历史页面显示旧版字段和正文，关系图仍是当前状态。

单击节点查看详情，双击居中，用 ＋ 和 − 展开或收起相邻节点。按 Ctrl+C 停止服务。端口被占用时，在启动命令后加 `--port 8001`，网址也改用 8001。

![星图按类型分组显示与 Alder Optics 直接相连的节点。](docs/images/factbase/graph.png)

*图中是更完整的虚构项目。模板只复制网页和可选的[财务披露库](templates/Normal/database/README.md)相关文件，不会载入图中的数据。多项目配置见[服务指南](references/projects/web-server.md)。*

## 接入自己的资料

已有知识库时，先[备份整个项目](#保存项目)，包括隐藏目录 `.factbase/`。从一批笔记起步时，在源码目录外选一个长期保留的独立目录，把笔记副本放进去。下文用 `notes/` 举例，目录名和布局可自选。请保留原件，`delete` 可能删除原位登记的 Markdown 文件。

**项目代码以你的权限运行。** 大多数命令会加载 `.factbase/app.py`，包括顶层 `--help` 和 `schema`。查看不熟悉的项目时，用 `"$FB" --safe ls` 跳过扩展。`--safe` 也禁止实时执行 Python 条目，但仍允许写入。

进入项目根目录，或在子命令前加 `--project DIR`。选错目录可能创建空库。在新目录运行 `"$FB" init`。

首次登记时，`--id` 和文件头的 `id` 都优先于文件名，同时指定时必须一致。两者都省略才取去掉扩展名的文件名。同名笔记先分别指定不同 ID，例如 `"$FB" register notes/east/visit.md --id east_visit`。

用 `"$FB" register notes --recursive` 登记笔记和带声明的 Python 条目。编辑后用 `check` 找出变动，再递归登记。同一路径沿用已绑定的 ID，文件和有效元数据都没变时沿用原修订。移动并改名后，按新路径登记并指定原 ID，详见 [Markdown 登记规则](references/entities/markdown-entities.md)。

## 让 AI 助手核对资料

示例请先完成[快速开始](#快速开始)，写入并更正 `alder_founding`。查自己的资料时，进入目标项目根目录，把下方请求里的陈述 ID 和修订号换成自己的。

在项目根目录打印两条绝对路径，连同请求发给能访问本机的助手。若换了终端，先在源码根目录重新执行[安装](#安装)中的 `export FB=...`，再回到项目根目录。

```sh
printf 'PROJECT=%s\nFB=%s\n' "$PWD" "$FB"
```

> 请用上面 FB 指向的程序，只读查询 PROJECT 指向的项目。用 `--project` 指定目录，在子命令前加 `--safe`。用 `references` 和 `read` 核对 `alder_founding` 的修订 1 和当前修订。分别列出陈述和来源的 ID、修订号、原文位置及引文。缺少依据时请明确说明，不要补写。

另见 [Agent 工作流](SKILL.md) 和 [Python SDK](references/sdk/README_CN.md)。

## 保存项目

**一起备份项目文件和内部数据库 `.factbase/facts.sqlite`。** 重新登记文件无法重建结构化记录、修订历史和关系。Git 由你自行管理。只有显式运行 `init --git` 才会尝试初始化仓库，Factbase 不会自动提交。

不支持的数据库结构会被拒绝。结构 8 或 9 的项目可用[迁移脚本](references/sdk/references.md#迁移旧版项目)转换到新目录。另见[数据归属与恢复](docs/architecture_CN.md#数据归属与身份)。

### 项目文件与本体

要统一关系的含义，可在项目根目录的 `ontology.ttl` 中声明属性。定义域和值域用于推断两端所属的类。要在写入时拒绝不合规的连接，在同一目录的 `shapes.ttl` 里写 [SHACL 约束](references/sdk/vocabulary.md)。

![项目文件、内部 SQLite 数据库和查询接口的分工。](docs/images/factbase/architecture.zh.svg)

### 移除关系与删除条目

- 关系只保存当前状态。若只移除示例中的一条关系，用 `remove --subject alder_founding --predicate describes --object alder`。**不带条件的 `remove` 会清空整个项目的显式关系**，保留节点、正文提及和固定引用。
- `delete ID --expected REV` 要求先移除以该节点为起点或终点的关系。它会写入删除修订，并删除登记后未改动的 Markdown 原件。文件已改动时删除会失败。

## 常用命令

| 你想做什么 | 用什么 |
| --- | --- |
| 浏览已登记的文件 | `ls` |
| 按文字、字段或筛选条件找条目 | `find` |
| 把名称或别名解析成 ID | `resolve` |
| 写入记录、Markdown 正文或文件引用 | `write` |
| 匹配一条关系，或列出它的某一端 | `triples`，配合 `--distinct` |
| 列出正文提及或整节点引用 | `cite`、`references` |
| 跨多跳查找，或求两点之间的路径 | `trace`、`path` |
| 读某个字段或某个历史版本 | `read`，用 `@ID#REV` 固定修订 |
| 列出改动，检查整个项目 | `log`、`check` |

`find --rdf-type` 只匹配指定类型，不含子类型。`schema` 列出声明，`triples --semantic` 区分显式关系和推断结果。

## 接下来读什么

**完整案例**

- [查找专利并沿关系探索](docs/patent-lookup_CN.md)
- [回查一次被更正的财务数字](docs/financial-research-case-study_CN.md)，接着读[公开申报文件练习](references/modeling/research-workflow.md)
- [复盘一次发布决策](docs/release-decision_CN.md)，包含实时测试结果

**手册**

- [Markdown 条目与 front matter](references/entities/markdown-entities.md)、[搜索、筛选与翻页](references/retrieval/retrieval.md)
- [引用与完整性检查](references/modeling/provenance-and-integrity.md)，以及更短的[来源指南](docs/source-evidence-guide_CN.md)
- [指标类型](references/modeling/observation-types.md)、[CLI 指南](docs/cli-guide_CN.md)

**模板**

- [数值和金额类型](templates/basic-project/types/README.md)、[科技公司本体](templates/tech-company/README.md)
- [投资研究页面](templates/research-project/)、[通用星图浏览器](templates/Normal/README.md)

**对比与设计**

- [Factbase 适合什么](docs/product-overview_CN.md)、[与图数据库和 Wiki 的对比](docs/ontology-comparisons.md)，以及背后的[架构](docs/architecture_CN.md)

**面向 Agent 与脚本**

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
