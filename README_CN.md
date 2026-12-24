# Factbase 中文指南

Factbase 是用于研究和项目工作的本地知识库。知识放在普通的 Markdown 文件里，文件留在原处。Factbase 给每个文件一个稳定 ID，索引正文，并把条目之间的关系、修订历史和引用保存在旁边的一个 SQLite 文件里。

它建立在一条朴素的判断上。笔记承载判断，判断要经得起回看。从申报文件里摘出的数字，会连同出处一起保存——引用指向原句，并固定在你读到的那一版。几个月后，任何人都能沿引用回到原文，核对来源是否仍是同样的说法。

命令行适合临时查证；需要反复执行的查询可以写进 Python 脚本；想沿关系浏览时，可以在本地图谱里点击展开。没有账号，也不依赖云服务，所有数据都留在你自己的机器上。

[English guide](README.md) · [文档目录](docs/README_CN.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

## 为什么用 Factbase

- **文件归你。** 笔记始终是纯 Markdown，用任何工具编辑、用 Git 管版本。文件改了重新登记即可，ID 和关系都会保留。
- **判断带着证据。** 引用把一条判断绑定到来源文件某个修订里的原句和位置。`read --trace` 能显示原文，并核对是否仍然匹配。
- **图谱能回答问题。** 关系有方向、有名称，谓词还可以约束两端的类型。可以从任意一端查询决策依赖哪些记录，也可以走通两个条目之间的路径。
- **历史按条目保留。** 每次修改产生新修订。`@notes#1` 这样的固定读取返回当时的版本，过期的并发写入会被拒绝，什么都不会被覆盖。
- **数值保持原样。** 记录按十进制字符串保存数值，连同期间、单位和状态。Factbase 不会替你换算单位或币种。
- **一个项目，三个入口。** 命令行、SDK 和浏览器读同一批 ID、同一份数据。给人看的笔记和给脚本取的数值放在同一个库里。

## 可以用来做什么

**需要经得起核对的研究。** 从来源文件摘出一个数字，引用它出自的原句，再把数字连同期间和单位存成记录。来源更正后，你当初的引用仍指向当时读到的那句话，更正本身成为一条新修订。[回查财务数字](docs/financial-research-case-study_CN.md)完整演示了这条路径，[从笔记片段找到专利](docs/patent-lookup_CN.md)则把同样的习惯用在查现有技术上。

**决策与来龙去脉。** 把促成决策的故障、决策本身和判断是否见效的指标连起来。接手的人从记得的一个词出发，沿着线索读完整个故事。[复盘一次发布决策](docs/release-decision_CN.md)演示了这种交接。

**会变的数值。** 只披露一次的数值适合存成记录；每个季度都在变的数值不必抄进来，[写一个小 Python 条目](references/entities/database-examples.md#one-entity-per-metric)，读取的那一刻直接从数据库取最新值。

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

`find` 返回笔记和命中的片段，`read` 显示正文。文件名给这份笔记提供了 ID `notes`。接下来两个小节沿用同一个项目。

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

`cite` 保存引文和位置，固定在 `founding` 的修订 1 上。`put` 把判断记录连同这条引用一起写入，`add` 登记一条有向关系，两端节点必须先存在。`read --trace` 列出引用并显示 `verified: true`，表示在那一版对应位置找到了这句原文。Factbase 核对的是文字，不判断这句话是否为真。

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

## 写之前需要知道的

- 一个项目等于它的文件加上 `.factbase/facts.sqlite`。两者要一起备份；重新登记文件无法重建关系、结构化记录和修订历史。
- 关系没有历史。只保存当前集合，不带筛选的 `remove` 会清空全部关系。
- `delete` 在文件自登记后未被修改时会连文件一起删除，包括你原位登记的文件。
- 数据库 schema 带版本号，没有自动迁移。遇到不支持的 schema，Factbase 会拒绝打开这个库。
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

## 记录、指标与 Python 条目

普通笔记够用时不必加结构。当某个数值需要独立的身份、历史或引用时，把它写成结构化记录。记录类型可以要求主体、指标、期间、单位等字段，`put` 写入时会做修订检查。

类型是可编辑的文件。`"$FB" init --template basic-project` 会把[指标模板（中文指南）](templates/basic-project/types/README.md)复制进项目；普通 `init` 不复制模板。查看定义后，登记需要的类型。建模取舍见[指标指南（中文）](references/modeling/observation-types.md)。

条目也可以是一小段 Python，读取的那一刻才查询你的数据库，经常变化的数值就留在它变化的地方。实时读取会以你的权限执行代码；给 `read` 加 `--raw` 可以查看已登记的声明。

## 页面服务

要在浏览器里打开项目，先安装网页依赖，再把页面模板复制到项目中。

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

[本体浏览器模板（中文指南）](templates/ontology-project/README.md)会把页面文件放入 `.factbase/web/`。按[服务指南](references/projects/web-server.md)把项目加入 `repositories.json` 并启动服务，访问 `http://127.0.0.1:8000/NAME/`，将 `NAME` 换成登记的名称。服务启动时会导入所有已登记的网页应用，请只添加可信项目。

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
