# Factbase 中文指南

Factbase 是面向研究人员和 AI Agent 的本地知识管理系统，支持知识建模、来源追溯、版本管理和关系查询。研究记录可以引用某一版资料中的具体段落。资料更新后，记录中的固定引用仍指向原来的版本。

通过命令行（CLI）或 Python API 登记资料、定义类型和查询关系。选用 [Normal](templates/Normal/README.md) 后，可在浏览器中查看图谱。

[安装](#安装) · [快速开始](#快速开始) · [接入自己的资料](#接入自己的资料) · [文档目录](docs/README_CN.md) · [English](README.md)

![从资料中选取原文，写成记录，再关联到其他条目。](docs/images/factbase/overview.png)

## 核心特性

- **原文检索**　Markdown 文件留在原处。按关键词检索正文时，结果会显示匹配片段和行号，便于回到原文核对上下文。
- **来源追溯**　SQLite 分别保存陈述和来源的修订历史。查阅旧陈述时，可以沿固定引用找到当时的来源版本、标注的位置和引文。
- **知识建模**　用 RDF 和 OWL 词汇声明类和属性。写入时，Factbase 按字段定义和 SHACL 约束检查数据。
- **关系查询**　按方向查询节点间的关系，沿多条关系追踪关联，或查找两个节点之间的最短路径。
- **实时查询**　读取 Python 条目时可以运行项目定义的查询，例如从外部数据库获取最新报表。

## 安装

需要 Git、Bash 或 Zsh、Python 3.11 或更高版本。若 `python3 --version` 显示的版本符合要求，可将 `python3.11` 换成 `python3`。已有源码时，进入仓库根目录，跳过前两行。需要检索 PDF 正文时，将安装目标换成 `'./fb-cli[pdf]'`。

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

后续命令在同一终端运行。`FB_ROOT` 指向含模板的源码目录，`PYTHON` 和 `FB` 分别指向虚拟环境中的解释器和命令行程序。

## 快速开始

按顺序在临时项目 `$PROJECT` 中运行示例，直到[页面服务](#页面服务)结束。示例使用虚构公司 Alder Optics 的资料。**`>` 会覆盖同名文件，系统也可能清理临时目录。** 长期资料请按[接入自己的资料](#接入自己的资料)单独建库。

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
```

### 登记与检索

将公司介绍保存为 Markdown，运行 `register` 登记原文。普通笔记无需预先定义类型。

```sh
printf '%s\n' 'Alder Optics was founded on 11 April 2019.' > founding.md
"$FB" register founding.md
```

输出中的 `[founding#1]` 表示条目 `founding` 的第 1 次修订。按公司名搜索正文，再按 ID 读取笔记。

```sh
"$FB" find 'Alder Optics' --field body
"$FB" read founding
```

搜索结果的 `snippet` 和正文都包含 `11 April 2019`。

### 引用来源

将成立日期写入陈述 `alder_founding` 的 `value`，用 `--dcterms-references` 引用 `founding#1` 正文第 1 行并保存原句。

```sh
"$FB" write '{"value":{"date":"2019-04-11"}}' \
  --id alder_founding --rdfs-label 'Alder Optics founding date' --rdf-type claim \
  --dcterms-references '[{"id":"founding","rev":1,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 11 April 2019."}}]'
```

`claim` 是示例自定义的类型名。首次写入时，Factbase 隐式创建这个类型，不设必填字段。

### 更新原文

将来源中的日期改为 4 月 18 日，再次登记。Factbase 只保存登记时的文件内容，无法恢复两次登记之间被覆盖的文字。

```sh
printf '%s\n' 'Alder Optics was founded on 18 April 2019.' > founding.md
"$FB" register founding.md
```

查陈述的引用和来源的修订历史，再分别读取原文和当前正文。

```sh
"$FB" references alder_founding
"$FB" log founding
"$FB" read '@founding#1'
"$FB" read founding
```

`references` 仍指向 `founding#1`。`log` 列出两次修订，`founding.md` 只保留最新内容。

```text
founding · entity [founding#1]
Alder Optics was founded on 11 April 2019.

founding · entity [founding#2]
Alder Optics was founded on 18 April 2019.
```

### 更正陈述

核对后采纳更正，同时更新日期和引用。`--expected 1` 要求**陈述**的当前修订为 1，若已变更，写入会因冲突失败。

```sh
"$FB" write '{"value":{"date":"2019-04-18"}}' --id alder_founding --expected 1 \
  --dcterms-references '[{"id":"founding","rev":2,"locator":{"field":"body","line":1,"quote":"Alder Optics was founded on 18 April 2019."}}]'
"$FB" read '@alder_founding#1' --field date
"$FB" read alder_founding --field date
```

本次写入保留类型和名称，整体替换 `value` 和引用列表。修订 1 的日期仍为 `2019-04-11`，当前修订的日期为 `2019-04-18`。

```mermaid
flowchart LR
    C1["alder_founding#1<br/>2019-04-11"]:::record --> S1["founding#1"]:::source
    C2["alder_founding#2<br/>2019-04-18"]:::record --> S2["founding#2"]:::source
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
```

### 追查旧陈述的出处

陈述和来源各自编号。`--rev 1` 选中陈述的第 1 次修订，再按返回的来源 ID 和修订号读取原文。

```sh
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

`founding#1` 中的日期仍是 4 月 11 日。事后补录的引用无法证明原作者当时使用了哪份资料。原文是否支持陈述，仍需研究者判断。

## 关联公司

继续使用快速开始的临时项目。若换了终端且 `PROJECT` 未设置，先在源码根目录恢复[安装](#安装)中的环境变量，再重新完成快速开始。

| 记录方式 | 含义 | 查询 |
| --- | --- | --- |
| 正文提及 `[[cite:founding]]` | 在文中指向条目，不固定修订 | `cite` |
| 整条记录的 `dcterms:references` | 固定来源修订，可附位置和引文 | `references` |
| `add` 写入的有向关系 | 连接两个现存节点，只保存当前状态 | `triples` |

正文提及和固定引用都不会自动建立图中的关系。先登记公司，再用 `describes` 将陈述指向公司。本例无需预先声明这个关系名。

```sh
printf '%s\n' '# Alder Optics' > alder.md
"$FB" register alder.md
"$FB" add alder_founding describes alder
"$FB" triples --subject alder_founding
```

结果的 `items` 包含 `alder_founding → describes → alder`。

## 记录一个披露值

将[观测类型示例](references/modeling/observation-types.md)复制到项目，登记数值类型，统一季度收入记录的字段。

```sh
mkdir -p types
cp -n "$FB_ROOT/references/modeling/Observation.md" "$FB_ROOT/references/modeling/MoneyObservation.md" types/
"$FB" register types/Observation.md
```

[Observation.md](references/modeling/Observation.md) 用 `rdf:type: owl:Class` 声明类 `numeric_observation`，要求填写主体、指标、期间、数值和单位。若提示缺少 `types/README.md`，不影响类型登记。

```sh
printf '%s\n' 'Alder Optics reported revenue of 42.0 million USD for Q2 2027.' > revenue.md
"$FB" register revenue.md
"$FB" write '{"value":{"subject":"alder","metric":"revenue","period":"2027Q2","value":"42.0","unit":"million USD"}}' \
  --id alder_q2_revenue --rdf-type numeric_observation \
  --dcterms-references '[{"id":"revenue","rev":1}]'
"$FB" read alder_q2_revenue --field value
```

十进制字符串 `"42.0"` 保留原文的小数位。Factbase 不换算单位或币种。要将币种也设为必填项，接着登记 [MoneyObservation.md](references/modeling/MoneyObservation.md)。`money_observation` 继承上述五个字段，另要求 `currency`。

## 报告值与动态值

[Python 条目](references/entities/python-entities.md)在实时读取时调用 `get(context, params)`，结果取决于所连数据源的更新进度。读取历史修订不会执行查询。用 `"$FB" --safe read ID --raw` 查看登记内容，可跳过项目扩展和实时查询。

<p align="center">
  <a href="docs/images/factbase/evidence.png"><img src="docs/images/factbase/evidence.png" width="47%" alt="成立日期陈述 alder_founding#1 及所引的 founding#1 原句"></a>
  <a href="docs/images/factbase/metric.png"><img src="docs/images/factbase/metric.png" width="47%" alt="Alder Optics 四个季度的模拟收入与利润，单位为百万美元"></a>
</p>

*左图按修订取回成立日期的原文。右图显示一次实时查询返回的模拟财务数据。*

Factbase 不自动保存查询结果。要引用某次结果，先将数据、查询时间、来源和统计口径一并保存，再登记并引用。披露总额与按明细计算的合计应分开记录。

```mermaid
flowchart LR
    A["登记原始资料"]:::source --> B["记录陈述并引用原文版本"]:::record
    B --> C["核对证据，作出判断"]:::judgment
    classDef source fill:#fff9ec,stroke:#a37c44,color:#193631
    classDef record fill:#d6efe6,stroke:#287868,color:#193631
    classDef judgment fill:#ffe2a3,stroke:#b47616,color:#193631
```

## 页面服务

在[快速开始](#快速开始)的临时项目中安装网页依赖并应用 `Normal` 模板。**只启动可信项目。** `serve` 以当前用户的权限导入注册表中的所有网页应用，不接受 `--safe`。

```sh
cd "$PROJECT"
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template Normal
```

用临时注册表只挂载示例项目，保留原有的 `$FB_ROOT/fb-cli/repositories.json`。键名 `library` 对应路径 `/library/`。

```sh
REGISTRY=$(mktemp)
"$PYTHON" -c 'import json, pathlib; print(json.dumps({"library": str(pathlib.Path.cwd())}))' > "$REGISTRY"
"$FB" serve --registry "$REGISTRY"
```

打开[更正前的陈述](http://127.0.0.1:8000/library/@alder_founding?rev=1)，展开批注，点击“查看引用记录”。`founding.md?rev=1` 显示 `11 April 2019`。**历史页面显示指定修订的字段和正文，图谱显示当前关系。**

在[星图](http://127.0.0.1:8000/library/)中单击节点查看详情，双击居中，用 ＋ 和 − 展开或收起邻居。

![星图按类型显示与 Alder Optics 相连的节点。](docs/images/factbase/graph.png)

*图中项目包含更多模拟数据。模板提供网页和可选的[财务披露库文件](templates/Normal/database/README.md)，不会载入图中数据。*

按 Ctrl+C 停止服务。端口占用时，在启动命令后加 `--port 8001`，网址也改用 8001。多项目配置见[服务指南](references/projects/web-server.md)。

## 接入自己的资料

已有项目先[完整备份](#保存项目)，包括隐藏目录 `.factbase/`。新项目请在源码目录外选择长期保留的目录，放入笔记副本。保留原件，`delete` 可能删除登记的 Markdown 文件。

**项目代码以当前用户的权限运行。** 多数命令会加载 `.factbase/app.py`，包括顶层 `--help` 和 `schema`。浏览陌生项目时用 `"$FB" --safe ls`。`--safe` 跳过扩展并禁止实时执行 Python 条目，仍允许写入。

以下命令以项目内的 `notes/` 子目录为例，使用时请替换为实际路径。

1. 进入项目根目录，或在子命令前指定 `--project DIR`。选错目录可能创建空库。新项目先运行 `"$FB" init`。
2. 首次登记时，若同时指定 `--id` 和文件头的 `id`，两者必须一致。均未指定时，默认用去掉扩展名的文件名。先为同名笔记分别指定 ID，例如 `"$FB" register notes/east/visit.md --id east_visit`。
3. 用 `"$FB" register notes --recursive` 登记 `notes/` 下的 Markdown 和带声明的 Python 文件。编辑后用 `check` 查找变动，再次登记。原路径沿用原 ID，文件和有效元数据均未变时沿用原修订。移动并改名后，按[新路径和原 ID 登记](references/entities/markdown-entities.md)。

## 让 AI 助手核对资料

在目标项目根目录打印两条绝对路径，连同下方请求交给能访问本机的助手。新终端需先在源码根目录执行[安装](#安装)中的 `export FB=...`，再回到目标项目。

```sh
printf 'PROJECT=%s\nFB=%s\n' "$PWD" "$FB"
```

以下请求适用于已完成更正的[示例项目](#快速开始)。查实际资料时替换陈述 ID 和修订号。

> 请用 FB 指向的程序只读核对 PROJECT 中的资料。每次都在子命令前加 `--project` 和项目路径，并指定 `--safe`。用 `references` 和 `read` 核对 `alder_founding` 的修订 1 和当前修订。分别列出陈述与来源的 ID、修订号、原文位置及逐字引文。如有引用缺失，请指出缺失项，不要补写。

## 项目维护

<a name="保存项目"></a>

### 备份与迁移

**将项目文件与 `.factbase/facts.sqlite` 一起备份。** 仅靠重新登记文件无法恢复结构化记录、修订历史和关系。Git 由项目维护者管理。只有 `init --git` 会尝试初始化仓库，Factbase 不会自动提交。

Factbase 拒绝打开不支持的数据库结构。结构为 8 或 9 的项目可用[迁移脚本](references/sdk/references.md#迁移旧版项目)迁到新目录。恢复机制见[数据归属与身份](docs/architecture_CN.md#数据归属与身份)。

### 项目文件与本体

在项目根目录的 `ontology.ttl` 中声明属性。RDFS 定义域和值域用于推断关系两端所属的类。要在写入时拒绝违规关系，在同目录的 `shapes.ttl` 中写入 [SHACL 约束](references/sdk/vocabulary.md#validate-a-transaction)。

![项目文件、SQLite 数据库与查询接口的分工。](docs/images/factbase/architecture.zh.svg)

### 移除关系与删除条目

- 用 `remove --subject alder_founding --predicate describes --object alder` 仅移除示例关系。**不带条件的 `remove` 会清空项目的全部显式关系。** 节点、提及和固定引用仍保留。
- 先移除节点的入边和出边，再执行 `delete ID --expected REV`。删除会写入一条修订，并移除登记后未改动的 Markdown 原件。文件已改动时删除失败。

## 常用命令

| 操作 | 命令 |
| --- | --- |
| 浏览文件、检索内容、解析名称或别名 | `ls`、`find`、`resolve` |
| 登记文件、写入记录或正文 | `register`、`write` |
| 读取字段或指定修订 | `read ID --field FIELD`、`read '@ID#REV'` |
| 查询提及、引用和关系 | `cite`、`references`、`triples` |
| 展开多跳关联、查最短路径 | `trace`、`path` |
| 查看修订、检查项目、查看操作声明 | `log`、`check`、`schema` |

`find --rdf-type` 只匹配指定类型，不含子类型。`triples --distinct` 对指定位置的 ID 去重，`triples --semantic` 区分显式关系与推断结果。

## 接下来读什么

- **案例**　[专利检索](docs/patent-lookup_CN.md) · [财务数字更正](docs/financial-research-case-study_CN.md) · [公开申报文件](references/modeling/research-workflow.md) · [发布决策复盘](docs/release-decision_CN.md)
- **操作**　[CLI 指南](docs/cli-guide_CN.md) · [Markdown 文件头](references/entities/markdown-entities.md) · [检索与分页](references/retrieval/retrieval.md) · [来源指南](docs/source-evidence-guide_CN.md) · [引用与完整性](references/modeling/provenance-and-integrity.md) · [指标类型](references/modeling/observation-types.md)
- **模板**　[Normal](templates/Normal/README.md) 用于公司金融研究。`init --template Normal` 只补齐缺失文件，所需声明要单独登记。
- **设计**　[产品概览](docs/product-overview_CN.md) · [与 Wiki、Wikibase、Neo4j 和 RDF 系统的对比](docs/ontology-comparisons_CN.md) · [架构](docs/architecture_CN.md)
- **自动化**　[Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [操作参考](references/sdk/api-reference.md)

## 开发验证

按[贡献指南](CONTRIBUTING_CN.md)提交 [Issue](https://github.com/cp7553479/factbase/issues) 或 [Pull Request](https://github.com/cp7553479/factbase/pulls)。在独立分支上遵循[工程规则](AGENTS.md)，同步更新受影响的文档和示例。公开操作有变化时，按 schema 更新操作参考。

使用[安装](#安装)时创建的环境运行测试和代码风格检查。

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

向 `cp7553479/factbase:main` 提交 PR，说明改动和检查结果。

## 许可证

Factbase 使用 [Apache 2.0 许可证](LICENSE.md)。
