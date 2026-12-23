# Factbase CLI 使用指南

本指南只描述当前公开 CLI 契约。入口和参数以仓库内的 `schema --json` 与每个操作的 `--help` 为准。

```sh
FB=/path/to/factbase/bin/factbase
$FB --project DIR schema --json
$FB --project DIR <operation> --help
```

## 初始化与 Git 边界

```sh
$FB init
$FB init --git
$FB schema --json
$FB check
```

`init` 创建 `.factbase` 存储。`init --git` 只尝试在项目目录执行一次本地 `git init`，无论成功还是失败都会尽量把请求和结果追加到 `.factbase/activity.jsonl`。Git 失败不会阻止 Factbase 存储和索引写入，Factbase 也不会执行 add、commit、push、分支、合并或远端管理。

## 节点、文件与写入

```sh
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
$FB update rain 1 '{"value":"16"}' --reason correction
$FB edit note '15' '16' 1
$FB apply '{"operation":"put","params":{"name":"wind","type":"observation","content":{"value":"3","value_type":"decimal"},"id":"wind","expected":0}}'
$FB delete note --expected 2
$FB register entities/revenue.py
```

`expected` 使用最近读取的 revision。`write` 的 `path` 把 Markdown 绑定到项目文件，Store 负责原子替换和哈希检查。`apply` 只接受一个已完成的 `put` 或 `relate` 参数包，并在同一写事务中执行。`register` 登记声明了 `FACTBASE_ENTITY` 的 Python 知识实体，声明的名称和元数据取自文件，未声明名称时以 ID 为名。

## 关系与证据

```sh
$FB relate edge1 observes rain station --evidence '[{"id":"proof","rev":1}]'
$FB link rain station observes
$FB unlink rain station observes
$FB cite '@rain#1' --id proof --locator '{"offset":0,"quote":"15","line":1}'
$FB path rain station --depth 3 --budget 100
$FB trace rain --direction out --relation observes
```

`relate` 保存独立版本的主语—谓词—宾语关系，可以固定端点 revision。`cite` 保存 URL 或固定对象的证据与定位信息。路径和遍历有预算限制。

## 搜索、读取与变更记录

```sh
$FB search rain --scope entity --limit 20
$FB full-text-search rain --pattern '**/*.md' --limit 20
$FB query --kind observation --where '{"value":"15"}'
$FB discover rain --view summary --limit 20 --budget 500 --json
$FB resolve rain
$FB describe rain
$FB list /files/entities --json
$FB read '@rain#1' --field body --line 1 --count 20
$FB read revenue --params '{"limit": 5}' --json
$FB log rain --json
```

`search` 只检索实体字段、属性和关系候选，不执行 Python。正文检索使用 `full-text-search`。`list` 按目录层级列出已登记知识，每个子项带 `name`、`url` 和已有的 `description`。`read` 可以读取当前或固定 revision；实时读取已登记的 Python 实体会执行 `get(context, params)`，`--params` 传入 JSON 对象，`--raw`、`--rev` 和 `--as-of` 只返回已存记录、不执行。`log` 是简单的对象变更记录。结果中的 `total`、`truncated`、`next_offset`、`missing` 和 `unindexed` 必须保留并检查。

## 公式、本体与 Connector

```sh
$FB observe 'Revenue FY2024' Acme revenue 1250.000000 '{"type":"interval","start":"2024-01-01","end":"2024-12-31"}' USD million
$FB derive-observation 'Revenue estimate' '1 + 2' --unit million
$FB eval '@rain.value * 2'
$FB render note
$FB type-define Company
$FB property-define revenue --domain Company --value-type decimal
$FB relation-define owns --domain Company --range Company
$FB connector-describe --json
$FB connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
```

FEL 只提供受限十进制运算。类型、属性和关系定义仍是轻量约束。Connector 只读访问 SQLite 投影，永远不写入事实。

## Python 模块入口

源码 checkout 支持：

```sh
cd /path/to/factbase
python3.11 -m factbase_cli.cli --project DIR --safe schema --json
cd fb-cli
python3.11 -m factbase_cli.cli --project DIR --safe schema --json
```

两个入口都不要求手动 `PYTHONPATH`。仓库根目录的 `bin/factbase` 会选择可用的 Python 3.11+，也不依赖被忽略的 `.venv`。
