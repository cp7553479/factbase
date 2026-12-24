# Factbase CLI 使用指南

先按[安装指南](../README_CN.md#安装)设置环境变量。下面的命令按顺序在同一个临时项目运行。`schema --json` 列出操作，`--help` 说明单个操作的参数。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" --project "$DEMO" schema --json
"$FB" --project "$DEMO" find --help
```

## 初始化与 Git 边界

```sh
"$FB" init
"$FB" schema --json
"$FB" check
```

`init` 创建 `.factbase` 存储。若提示 `unsupported project schema`，请保留原库并在其他目录新建项目，详见[数据库结构说明](architecture_CN.md#数据归属与身份)。需要 Git 时才使用 `"$FB" init --git`。它只尝试在项目目录执行一次本地 `git init`，无论成功还是失败都会尽量把请求和结果追加到 `.factbase/activity.jsonl`。Git 失败不会阻止 Factbase 存储和索引写入，Factbase 也不会执行 add、commit、push、分支、合并或远端管理。

## 节点与文件

在空项目中准备一个 Markdown 文件。已有的文件可以直接登记。

```sh
mkdir -p notes
printf '%s\n' 'Rain `= @rain.value`' > notes/rain.md
"$FB" put rain observation '{"value":"15","value_type":"decimal"}' --id rain
"$FB" register notes/rain.md --id note
"$FB" register notes --recursive
"$FB" edit note Rain Rainfall 1
"$FB" apply '{"operation":"put","params":{"name":"wind","type":"observation","content":{"value":"3","value_type":"decimal"},"id":"wind","expected":0}}'
```

`register` 原位登记 Markdown 或声明了 `FACTBASE_ENTITY` 的 Python 文件。文件声明的 ID 和 `--id` 必须一致，未指定时优先沿用路径绑定，新文件默认采用文件名去掉扩展名后的部分。单文件支持 `--expected REV`，传零表示仅创建。

两种文件都用 `type` 声明类型 ID。顶层出现 `kind` 时，单文件或整批登记都会失败。`--type` 只覆盖本次登记。省略时采用文件当前声明的类型。参数或声明指定的类型 ID 若被普通节点占用，登记会失败。只有缺省的 `entity` 可以自动改用 `type:entity`。文件和有效元数据不变时，回填相同类型 ID 会沿用节点修订和固定的类型修订。

目录使用 `--recursive`，跳过普通 Python 辅助脚本和符号链接。已登记的 Python 实体如果缺失有效声明，整批登记都会失败。

`update` 按读取到的修订号替换指定的 `data`、`body` 或 `path` 字段。`apply` 接受一份 `expected=0` 的 `put` 参数包。

## 关系与证据

```sh
"$FB" add note describes rain
"$FB" triples --subject note --json
"$FB" triples describes --json
"$FB" subjects --predicate describes --object rain
"$FB" predicates --subject note --object rain
"$FB" objects --subject note --predicate describes
"$FB" cite '@rain#1' --id proof --locator '{"field":"value","offset":0,"quote":"15","line":1}'
"$FB" path note rain --depth 3 --budget 100
"$FB" trace note --direction out --relation describes
"$FB" find --where '{"id":"note"}' --edge-limit 1 --json
"$FB" read note --limit 1 --json
"$FB" remove --subject note --predicate describes --object rain
```

关系只存在 SQLite 当前图中。`add` 参数顺序为主语、谓词、宾语，重复添加返回 `added=0`。查询返回 `items`，后三种投影返回去重 ID。按 `truncated` 和 `next_offset` 翻页。省略的位置表示任意值，**不带过滤条件的 `remove` 会移除所有三元组**。证据和适用时间保存在主张节点上。历史读取不返回当前图。

`triples` 可按稳定 ID 组合过滤，或传一个位置参数，在三个位置匹配完整 ID、显示名或别名，保留所有同名命中。按名称查找可能扫描节点表。已知端点 ID 时，直接用 `--subject` 或 `--object` 缩小范围。关系分页会跳过前面已匹配的结果，偏移越深，读取成本越高。`items` 是命中的边，`nodes` 按 ID 显示端点，`predicates` 的 `counts` 给出去重后的主语与宾语数量。

节点顶层的 `type` 是生效类型 ID。登记时若覆盖文件声明，`properties.type` 保留原类型 ID。

节点的 `edges.items` 只列直接边，顺序为出边、入边。`direction` 以本节点为准，`out` 表示出边，`in` 表示入边，`both` 表示自环。三元组始终保留原始方向。背景边默认每页 20 条，独立于命中项分页。可用 `find --where '{"id":"note"}'` 指定节点，把 `edges.next_offset` 传给 `--edge-offset`，保持 `--edge-limit` 不变。

## 搜索、读取与变更记录

```sh
"$FB" find rain --source-kind entity --limit 20
"$FB" full-text-search rain --pattern '**/*.md' --limit 20
"$FB" query --kind observation --where '{"value":"15"}'
"$FB" discover rain --view summary --limit 20 --budget 500 --json
"$FB" resolve rain
"$FB" describe rain
"$FB" ls /files/notes --json
"$FB" read '@note#1' --field body --line 1 --count 20
"$FB" log rain --json
```

`ls` 默认列一层已登记的目录，`--depth` 可指定 1 到 32 层。`find` 默认检索元数据，可用 `--type`、`--source-kind entity|python`、`--where`、`--path` 和 `--pattern` 过滤。默认的 `--sort relevance` 按得分从高到低排列，同分时先按登记路径（无文件则为空），再按 `resource_ref` 排列。`--sort name` 先按忽略大小写的名称，再按引用排列。`--sort ref` 只按引用排列。缺少名称时按 ID 展示。`properties` 保留自定义属性。

`find --mode fulltext` 返回文档定位，`full-text-search` 还返回匹配片段。`--mode semantic` 需要嵌入提供方和向量索引。`--mode hybrid` 保留词法命中，并报告不可用的向量检索。每页先看 `total`、`truncated`、`next_offset`，再检查 `missing`、`unindexed` 和 `warnings`。

`read` 接受 ID、文件路径或固定引用。修订号是正整数，引用末尾不能留空的 `#`，也不能用查询参数指定修订。类型和字段按所选修订解析。话题成员依赖当前图，历史读取请直接用成员的固定引用。默认返回内容和最多 20 条直接关系，按 `diagnostics.next_offset` 用 `--offset` 继续读取。`--expand` 会附带直接邻居的已存值。多跳和最短路径分别用 `trace` 和 `path`。`log` 列出节点修订。

只有实时读取已登记的 Python 实体才会执行 `get(context, params)`。`--params` 必须传 JSON 对象，省略时传空对象，显式 `null` 会失败。`--max-rows` 允许零，`--max-bytes` 和 `--timeout` 必须是正整数。实时读取和摘录只支持 `--format json` 和 `--format text`。要查看登记时的视图、追溯信息或存储诊断，请加 `--raw` 读取完整节点。`--relation` 使用谓词 ID。参数无效时不会启动实体。字段摘录、`--raw`、`--rev` 和 `--as-of` 不执行。`--safe` 拒绝实时执行。

## 公式、本体与 Connector

```sh
"$FB" observe 'Revenue FY2024' Acme revenue 1250.000000 '{"type":"interval","start":"2024-01-01","end":"2024-12-31"}' USD million
"$FB" derive-observation 'Revenue estimate' '1 + 2' --unit million
"$FB" eval '@rain.value * 2'
"$FB" render note
"$FB" type-define Company
"$FB" property-define revenue --domain Company --value-type decimal
"$FB" relation-define owns --domain Company --range Company
"$FB" connector-describe --json
"$FB" connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
```

FEL 只提供受限十进制运算。类型、属性和关系定义仍是轻量约束。Connector 只读访问 SQLite 投影，永远不写入事实。

## Python 模块入口

用已安装依赖的解释器从两个源码目录查询同一项目。

```sh
cd "$FB_ROOT"
"$PYTHON" -m factbase_cli.cli --project "$DEMO" --safe schema --json
cd fb-cli
"$PYTHON" -m factbase_cli.cli --project "$DEMO" --safe schema --json
```

两个入口都不要求手动设置 `PYTHONPATH`。仓库的 `bin/factbase` 使用同一个包启动器。
