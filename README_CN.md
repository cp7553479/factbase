# Factbase 中文指南

Factbase 是用于研究和项目协作的本地知识库。登记想留存的文件后，就可以搜索文件内容、连接相关记录，并在笔记中引用对应的原文段落。

[English guide](README.md) · [文档目录](docs/README_CN.md) · [Agent 工作流](SKILL.md) · [Python SDK](references/sdk/README_CN.md) · [API 参考](references/sdk/api-reference.md)

## 可以用来做什么

在同一个项目里整理研究笔记、工作决策和指标。用记得的词找回资料，顺着关系读到相关记录，再核对某个说法的出处。Markdown 照常用熟悉的编辑器修改，重新登记文件时会保留已有关系。

记录披露值时，可以同时保存它的期间和单位。要查最新值，可以[用 Python 查询数据库](references/entities/database-examples.md#one-entity-per-metric)。平时用命令行查阅资料，需要重复执行的查询可以通过 Python SDK 写进自己的脚本。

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

先在临时目录创建项目，登记一份 Markdown 文件，再试着搜索和读取。要用自己的文件练习，可以在项目目录中运行，并换成实际文件路径。

```sh
PROJECT=$(mktemp -d)
cd "$PROJECT"
"$FB" init
printf '%s\n' '# Project notes' 'Keep the original records.' > notes.md
"$FB" register notes.md
"$FB" find 'original records' --field body --json
"$FB" read notes --field body --json
```

`find` 返回笔记和命中的片段，`read` 显示正文。文件名给这份笔记提供了 ID `notes`。修改文件后，重新登记即可更新条目。

## 接下来可以做什么

- [查找专利及其关系](docs/patent-lookup_CN.md)、[回查财务数字](docs/financial-research-case-study_CN.md)，或[复盘一次发布决策](docs/release-decision_CN.md)。保存笔记时可以不附证据，需要记录出处时再[引用具体段落](docs/source-evidence-guide_CN.md)。
- 需要[定义指标](references/modeling/observation-types.md)时，可以编辑模板中的[类型文件](templates/basic-project/types/README.md)。普通 `init` 不复制模板。`init --template basic-project` 只补齐缺失的文件。查看定义后，再登记需要的类型。
- 用 `"$FB" find --help` 查看筛选条件，用 `"$FB" --safe schema --json` 列出核心操作。CLI 显示帮助和列出操作时都不会建库。默认情况下，顶层帮助、`schema` 和扩展命令的帮助可能以当前用户权限执行 `.factbase/app.py`。在命令前加 `--safe` 可跳过扩展，同时禁用 [Python 实时读取](references/entities/python-entities.md)。要查看已登记的内容，给 `read` 加上 `--raw`。

## 保存项目

**项目文件和 `.factbase/facts.sqlite` 要一起备份。** 只靠文件无法恢复关系、结构化记录和修订历史。[数据归属与恢复说明](docs/architecture_CN.md#数据归属与身份)列出了需要保留的内容。请自行用 Git 管理文件历史。只有 `init --git` 会尝试初始化本地 Git 仓库。

## 页面服务

要在浏览器里打开项目，先安装网页依赖，再把页面模板复制到项目中。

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
