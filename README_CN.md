# Factbase 中文指南

Factbase 是本地优先、文件绑定的知识层。它在项目文件中保存带类型的节点和主语—谓词—宾语关系，在 `.factbase` 下维护可重建的 SQLite 索引，记录证据与文件位置，并提供有界搜索、读取、写入和变更记录。Git 是外部协作工具。

[English guide / 英文指南](README.md) · [SDK 中文参考](references/sdk_CN.md)

## 能力与边界

- 节点、关系、证据和文件位置使用稳定 ID，并保留追加式修订历史。
- 结构化内容和 Markdown 通过同一 Store 边界写入，文件读取会校验哈希。
- Python 知识实体是已登记的项目文件，实时 `read` 时执行 `get(context, params)` 返回动态数据，例如项目数据库的查询结果。
- `search` 只检索结构化实体和可选语义候选，`full-text-search` 独立检索 Markdown 与 PDF 正文。
- `observe` 使用精确十进制，`eval` 与 `render` 使用受限 FEL。
- SQLite 只是可重建索引和只读 Connector 投影，不是第二事实库。

`init --git` 只会在项目中尝试本地 `git init`，把结果记录到 `.factbase/activity.jsonl`，不会执行暂存、提交、推送，也不会管理分支或远端。Factbase 不管理 Git 历史。

## 快速开始

仓库入口会选择可用的 Python 3.11+，不依赖仓库内虚拟环境，也不要求手动设置 `PYTHONPATH`。

```sh
FACTBASE=/path/to/factbase
export FB="$FACTBASE/bin/factbase"
mkdir -p /tmp/factbase-demo && cd /tmp/factbase-demo
$FB init --git
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body '降水量：`= @rain.value`'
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
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body '降水量：`= @rain.value`'
$FB search 降水量 --scope entity --limit 20
$FB full-text-search 降水量 --pattern '**/*.md' --limit 20
$FB list /files --json
$FB relate measurement observes rain station --evidence '[{"id":"proof","rev":1}]'
$FB read rain --json
$FB register entities/sqlite_example.py
$FB read sqlite_example --params '{"limit": 5}' --json
$FB log rain --json
```

`search` 返回结构化实体候选，`list` 按目录层级列出已登记知识。`register` 登记声明了 `FACTBASE_ENTITY` 的 Python 知识实体，实时 `read` 通过 `--params` 执行它；把[参考模板](references/templates/research-project/)复制进项目即可运行 `sqlite_example`。`full-text-search` 负责 Markdown 与 PDF 正文。判断结果是否完整前，先检查 `total`、`truncated`、`next_offset`、`missing` 和 `unindexed`。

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
