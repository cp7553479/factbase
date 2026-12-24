# Factbase 中文指南

用 Factbase，你可以把分散的笔记、报告和数据逐步整理成一个本地知识库。登记过的文件可以一起搜索，相关记录可以连起来。想核对某个数字或说法时，还能沿着引用找到当时读到的原文。

[English guide](README.md) · [文档目录](docs/README_CN.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

- **研究资料**。用 Markdown 写读书笔记，把引文固定到读过的那一版报告。即使报告有更新，仍能核对原句。
- **项目交接**。把设计决策和促成这项决策的故障报告关联起来。同事找到决策记录，就能接着读当时的报告。
- **指标跟踪**。把披露值、期间和单位一起保存。需要最新数据时，也可以[用 Python 查询数据库](references/entities/database-examples.md#one-entity-per-metric)。

平时用 CLI 查资料，需要重复执行的查询可以用 SDK 写进脚本。文件照常用你熟悉的编辑器修改。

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

后续示例都在这个终端运行。`FB` 指向安装好的命令，`FB_ROOT` 用来找模板，`PYTHON` 用来运行脚本。要检索 PDF 文本，安装时把 `'./fb-cli'` 换成 `'./fb-cli[pdf]'`。

## 快速开始

同事只记得有一件关于镜头组件的专利，找不到编号了。怎么查到这件专利，再确认它属于哪个专利组合？

### 登记笔记

在源码目录外新建一个临时项目。下面三份虚构的笔记分别介绍公司、专利组合和一件专利。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'name: Alder Optics' 'type: company' 'region: West' '---' 'Alder Optics owns the portfolio.' > notes/alder.md
printf '%s\n' '---' 'name: Patents' 'type: collection' '---' 'Portfolio includes P001.' > notes/patents.md
printf '%s\n' '---' 'name: Lens' 'type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
```

每份笔记登记后都有一个 ID。这里的 `alder`、`patents` 和 `lens` 来自文件名。命令会提示缺少 `notes/README.md`，建议你补一份目录简介。这个示例可以直接继续。

### 查找编号

```sh
"$FB" find assembly --field body --json
"$FB" read lens --json
```

`find` 找到 `lens`，命中片段是 `Lens assembly.`，编号在 `properties.serial` 里，值为 `P001`。`read` 读出这份笔记的全文。

## 继续读取

按笔记内容记下两条关系，再查公司和这件专利之间的路径。

```sh
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" path alder lens --direction out --json
"$FB" read patents --json
```

路径从 `alder` 经过 `patents` 到达 `lens`。专利组合的笔记里写着 `Portfolio includes P001.`，同事可以据此核对你添加的关系。

修改文件后重新登记，就能更新正文并保留关系。可以用这个项目试试[更多查询](references/retrieval/retrieval.md)。**不带筛选条件执行 `remove` 会删除全部关系。**

## 接下来可以做什么

- [回查财务数字](docs/financial-research-case-study_CN.md)，或[复盘一次发布决策](docs/release-decision_CN.md)。保存笔记时可以不附证据，需要记录出处时再[引用具体段落](docs/source-evidence-guide_CN.md)。
- 需要[定义指标](references/modeling/observation-types.md)时，可以编辑模板中的[类型文件](templates/basic-project/types/README.md)。普通 `init` 不复制模板。`init --template basic-project` 只补齐缺失的文件。查看定义后，再登记需要的类型。
- 用 `"$FB" find --help` 查看筛选条件，用 `"$FB" --safe schema --json` 列出核心操作。CLI 显示帮助和列出操作时都不会建库。默认情况下，顶层帮助、`schema` 和扩展命令的帮助可能以当前用户权限执行 `.factbase/app.py`。在命令前加 `--safe` 可跳过扩展，同时禁用 [Python 实时读取](references/entities/python-entities.md)。要查看已登记的内容，给 `read` 加上 `--raw`。

## 保存项目

**项目文件和 `.factbase/facts.sqlite` 要一起备份。** 只靠文件无法恢复关系、结构化记录和修订历史。[数据归属与恢复说明](docs/architecture_CN.md#数据归属与身份)列出了需要保留的内容。请自行用 Git 管理文件历史。只有 `init --git` 会尝试初始化本地 Git 仓库。

## 页面服务

要在浏览器里查看专利组合，在临时项目中安装网页依赖并复制页面文件。

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
"$FB" init --template ontology-project
```

[本体浏览器模板](templates/ontology-project/README.md)会把页面文件放入 `.factbase/web/`。按[服务指南](references/projects/web-server.md)把项目加入 `repositories.json` 并启动服务，访问 `http://127.0.0.1:8000/NAME/`，将 `NAME` 换成登记的名称。服务启动时会导入所有已登记的网页应用，请只添加可信项目。

## 开发验证

本仓库未启用 GitHub Issues。提交修复或复现示例时，在 [Pull Request](https://github.com/cp7553479/factbase/pulls) 中写明复现步骤、预期结果和实际结果。

在自己的 fork 或本地仓库中创建分支。遵循[工程规则](AGENTS.md)，一次聚焦一项改动，同步更新受影响的示例和文档。调整公开操作时，按 schema 更新 [API 参考](references/sdk/api-reference.md)。

用[安装](#安装)时建好的环境运行测试和代码风格检查。

```sh
cd "$FB_ROOT"
.venv/bin/python -m pip install -e './fb-cli[pdf,web]' pytest ruff
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts templates
git diff --check
```

通过时，pytest 会列出通过的测试数，Ruff 会显示 `All checks passed!`，`git diff --check` 没有输出。

推送分支，向 `cp7553479/factbase:main` 提交 PR，说明改动内容、运行过的检查及结果。
