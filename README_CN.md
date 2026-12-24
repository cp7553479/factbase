# Factbase 中文指南

Factbase 用稳定 ID 标识 Markdown 文件、Python 查询和结构化记录。用 `ls` 浏览已登记的目录，`find` 定位实体，`read` 读取选定内容。CLI 和 Python SDK 共用一个 SQLite 数据库，保存节点修订和当前有向关系图。

[English guide](README.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

## 安装

从仓库根目录开始，使用 Python 3.11 或更高版本。附加组件 `pdf` 用于检索 PDF 文本，`web` 用于启动页面服务，例如 `'./fb-cli[web]'`。后续示例在同一个终端环境里运行。

```sh
python3.11 -m venv .venv
.venv/bin/python -m pip install './fb-cli'
export FB_ROOT="$PWD"
export PYTHON="$PWD/.venv/bin/python"
export FB="$PWD/.venv/bin/factbase"
```

包括 `schema` 在内的首次操作可能按当前进程权限加载 `.factbase/app.py`。用 `"$FB" --safe schema --json` 跳过本地扩展。安全模式也会阻止 Python 实时读取，可用 `read ID --raw` 查看已存内容。

`FB` 指向已安装的命令。`"$FB_ROOT/bin/factbase"` 使用 `PYTHON` 指定的解释器运行仓库源码。在项目目录执行命令，或在操作名前传入 `--project DIR` 指定项目。进入项目后，用 `"$FB" schema --json` 查看操作清单，用 `"$FB" find --help` 查看筛选参数。

## 快速开始

下面在临时目录创建一家公司、它的专利集合和一件专利。每个文件对应一个节点。未声明 ID 时，新文件使用去掉扩展名的文件名作为 ID。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'name: Alder Optics' 'type: company' 'region: West' '---' 'Company profile.' > notes/alder.md
printf '%s\n' '---' 'name: Patents' 'type: collection' '---' 'Patent portfolio.' > notes/patents.md
printf '%s\n' '---' 'name: Lens' 'type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" ls /files/notes --json
"$FB" find --type company --where '{"region":"West"}' --json
"$FB" triples --subject alder --json
"$FB" predicates --subject patents --json
"$FB" objects --subject patents --predicate contains --json
"$FB" subjects --predicate owns --object patents --json
"$FB" read lens --json
"$FB" check
```

`find` 命中 `alder`，其 `properties.region` 为 `West`。图中有 `alder → owns → patents` 和 `patents → contains → lens` 两条边。`objects` 返回 `lens`，`subjects` 返回 `alder`。`triples` 的 `items` 列出命中的边，`nodes` 按 ID 提供端点信息。每个节点的 `edges` 单独列出直接入边和出边，不展开邻居。

## 继续读取

在同一项目运行以下命令。前两次调用分别读取集合的两条背景边，实体结果独立分页。最后一条命令只删除集合与这件专利之间的指定关系。

```sh
"$FB" find Patents --edge-limit 1 --json
"$FB" find --where '{"id":"patents"}' --edge-offset 1 --edge-limit 1 --json
"$FB" find assembly --field body --pattern 'notes/*.md' --json
"$FB" trace alder --direction out --depth 2 --json
"$FB" path alder lens --direction out --json
"$FB" read '@lens#1' --field body --line 1 --count 1 --json
"$FB" remove --subject patents --predicate contains --object lens
```

第一页给出 `edges.next_offset=1`，第二页读完。全文检索找到 `Lens assembly.`，最短路径经过 `patents`。删除返回 `removed=1`，保留 `alder → owns → patents`。

- `find` 检索已存字段和正文，用 `--field` 限定 `name`、`aliases`、`description`、`body` 或属性路径。带检索词的命中项包含片段、字段、行号和适用的页码。筛选与翻页示例见 [CLI 指南](docs/cli-guide_CN.md)。
- `add` 对同一三元组去重。省略的过滤项可匹配任意值。**不带过滤条件的 `remove` 会清空全部关系。** 用 `trace` 做多跳遍历，用 `path` 查找最短路径。
- 文件改动后重新登记，已有关系保留。单文件可用 `--expected REV` 指定预期修订。文件字节和有效元数据不变时沿用原修订。`log` 查看节点历史。固定修订和历史快照不返回当前图。
- [Python 实体](references/entities/python-entities.md)用 `FACTBASE_ENTITY` 声明元数据。只有实时 `read` 才执行 `get(context, params)`。参见 [SQLite 等数据库示例](references/entities/database-examples.md)。
- 记录数值时，按需复制[类型文件](templates/basic-project/types/README.md)，或用 `"$FB" init --template basic-project` 补齐缺失文件。普通 `init` 不复制模板。查看并编辑后，先 `register` 数值类型，需要金额时再登记子类型，然后用 `put` 写记录。参见[观测类型选用指南](references/modeling/observation-types.md)。

## 保存项目

项目文件与 `.factbase/facts.sqlite` 需要一起备份。只重新登记文件无法恢复关系图、结构化记录和修订历史。如果提示[数据库结构不受支持](docs/architecture_CN.md#数据归属与身份)，保留原库，在其他目录新建项目。文件历史由用户或 Agent 直接使用 Git 管理。`init --git` 可尝试本地初始化并将结果写入 `.factbase/activity.jsonl`。Factbase 不暂存、提交、推送或管理分支和远端。

[Markdown 与记录](references/entities/markdown-entities.md) · [按指标拆分实体](references/entities/database-examples.md#one-entity-per-metric) · [财报操作示例](references/modeling/research-workflow.md) · [来源与证据](docs/source-evidence-guide_CN.md) · [财务研究案例](docs/financial-research-case-study_CN.md)

## 页面服务

用 `"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"` 安装页面依赖。执行 `"$FB" --project DIR init --template ontology-project` 安装[本体浏览器](templates/ontology-project/README.md)，从实体和有向关系追溯来源。需要同一浏览器和公司、产品等定义时选[科技公司模板](templates/tech-company/README.md) `tech-company`，需要研究页时选 `research-project`。模板只补缺失文件，定义需另行登记。

在 `$FB_ROOT/repositories.json` 中登记可信的知识库，从任意目录运行 `"$FB_ROOT/bin/factbase" serve`，即可分别访问 `http://127.0.0.1:8000/仓库名/`。登记格式、页面定制和刷新方式见 [Web 服务器](references/projects/web-server.md)。

## 开发验证

在仓库根目录执行以下命令。

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

[工程规则](AGENTS.md) · [中文架构](docs/architecture_CN.md) · [语义契约](docs/semantic-contract_CN.md) · [本体浏览器](templates/ontology-project/README.md) · [科技公司模板](templates/tech-company/README.md) · [研究项目模板](templates/research-project/README.md) · [模板导出](references/projects/template-export.md) · [Web 服务器](references/projects/web-server.md)
