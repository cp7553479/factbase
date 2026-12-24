# Factbase 中文指南

Factbase 是项目本地的知识层。它原位登记 Markdown 和 Python 文件，以稳定 ID 连接实体，并在 `.factbase/facts.sqlite` 中保存节点修订和当前关系图。CLI 和 Python SDK 共用同一组操作。

[English guide / 英文指南](README.md) · [SDK 中文参考](references/sdk_CN.md)

## 能力与边界

- 节点与证据具有稳定 ID 和修订历史。关系由主语、谓词和宾语三个 ID 组成。
- 结构化内容和 Markdown 通过同一 Store 边界写入，文件读取会校验哈希。
- Python 知识实体是已登记的项目文件，实时 `read` 时执行 `get(context, params)` 返回动态数据，例如项目数据库的查询结果。
- `search` 只检索结构化实体和可选语义候选，`full-text-search` 独立检索 Markdown 与 PDF 正文。
- `observe` 使用精确十进制，`eval` 与 `render` 使用受限 FEL。
- 关系只保存在 SQLite 中。请同时备份项目文件和数据库，重新登记文件不会恢复关系。

`init --git` 只会在项目中尝试本地 `git init`，把结果记录到 `.factbase/activity.jsonl`，不会执行暂存、提交、推送，也不会管理分支或远端。Factbase 不管理 Git 历史。

## 快速开始

仓库入口会选择可用的 Python 3.11+，不依赖仓库内虚拟环境，也不要求手动设置 `PYTHONPATH`。

```sh
FACTBASE=/path/to/factbase
export FB="$FACTBASE/bin/factbase"
mkdir -p /tmp/factbase-demo && cd /tmp/factbase-demo
$FB init --git
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
mkdir -p notes
printf '%s\n' 'Rain `= @rain.value`' > notes/rain.md
$FB register notes/rain.md --id note
$FB add note describes rain
$FB triples --subject note --json
$FB read rain
$FB log rain
$FB check
```

源码 checkout 也支持直接模块入口：

```sh
cd /path/to/factbase
python3.11 -m factbase_cli.cli --project /tmp/factbase-demo --safe schema --json
cd fb-cli
python3.11 -m factbase_cli.cli --project /tmp/factbase-demo --safe schema --json
```

需要安装依赖时执行 `python3.11 -m venv .venv && .venv/bin/python -m pip install ./fb-cli`。使用 `--project DIR` 指定项目，具体操作以 `$FB schema --json` 和 `$FB <操作> --help` 为准。

## 常用操作

```sh
$FB register notes --recursive
$FB search rain --scope entity --limit 20
$FB full-text-search Rain --pattern '**/*.md' --limit 20
$FB list /files --json
$FB subjects --predicate describes --object rain
$FB predicates --subject note --object rain
$FB objects --subject note --predicate describes
$FB read note --json
$FB remove --subject note --predicate describes --object rain
```

重新登记会沿用已绑定的 ID，文件字节和生效的元数据均未改变时保留原修订。单文件可用 `--expected REV` 要求修订匹配。关系查询和删除用省略的参数表示任意值，**不带过滤条件的 `remove` 会清空全部关系**。查询结果有 `truncated` 时，按 `next_offset` 继续读取。

`register` 同样支持声明了 `FACTBASE_ENTITY` 的 Python 文件。只有实时 `read` 会执行 Python。参见 [Python 实体](references/python-entities.md)和[数据库示例](references/database-examples.md)。

## CLI 契约

所有命令形式为 `$FB [全局参数] <操作> ...`。`$FB schema --json` 是公开操作清单，每个操作的 `--help` 是参数和错误契约。公共操作覆盖项目初始化、节点和关系写入、证据、搜索、读取、单参数包 `apply` 与简单变更记录，并提供有界的本体、公式、视图和 Connector 支持。

## 开发验证

```sh
cd fb-cli
python3.11 -m pip install -e '.[pdf]' pytest ruff
cd ..
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check fb-cli/src fb-cli/tests scripts references/templates
.venv/bin/python -m ruff format --check fb-cli/src fb-cli/tests
git diff --check
```

- [AGENTS.md](AGENTS.md) · [SKILL.md](SKILL.md)
- [API 参考](references/api-reference.md) · [SDK 中文参考](references/sdk_CN.md)
- [Python 知识实体](references/python-entities.md) · [数据库示例](references/database-examples.md) · [模板导出](references/template-export.md)
- [中文架构](docs/architecture_CN.md) · [语义契约](docs/semantic-contract_CN.md)
