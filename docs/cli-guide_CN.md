# Factbase CLI 使用指南

先按[安装指南](../README_CN.md#安装)设置环境变量。下面的命令按顺序在同一个临时项目运行。`--safe schema --json` 列出 18 个公开操作，`serve` 是独立入口，`--help` 说明单个操作的参数。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" --project "$DEMO" --safe schema --json
"$FB" --project "$DEMO" find --help
```

以上命令不会建库。顶层帮助、`schema` 和扩展命令帮助默认可能加载 `.factbase/app.py`。在不熟悉的项目里，用 `--safe` 跳过扩展。

## 初始化与 Git 边界

```sh
"$FB" init
"$FB" schema --json
"$FB" check
```

`init` 创建 `.factbase` 存储。若提示 `unsupported project schema`，请保留原库并在其他目录新建项目，详见[数据库结构说明](architecture_CN.md#数据归属与身份)。需要 Git 时才使用 `"$FB" init --git`。它只尝试在项目目录执行一次本地 `git init`，无论成功还是失败都会尽量把请求和结果追加到 `.factbase/activity.jsonl`。Git 失败不会阻止 Factbase 存储和索引写入，Factbase 也不会执行 add、commit、push、分支、合并或远端管理。

## 节点与文件

下面用虚构的降水记录演示。普通 `init` 不复制模板。单独复制[数值观测声明](../references/modeling/Observation.md)，查看后登记。

```sh
mkdir -p types
cp -n "$FB_ROOT/references/modeling/Observation.md" types/
cat types/Observation.md
"$FB" register types/Observation.md --expected 0
mkdir -p notes
printf '%s\n' 'Rain in April 2025 at station A measured 15 mm' > notes/rain.md
"$FB" register notes/rain.md --id note
"$FB" register notes --recursive
"$FB" write '{"value":{"subject":"A","metric":"rainfall","period":"2025-04","value":"15","unit":"mm"}}' --rdf-type numeric_observation --id rain --dcterms-references '[{"id":"note","rev":1,"locator":{"field":"body","line":1,"offset":0,"quote":"Rain in April 2025 at station A measured 15 mm"}}]'
"$FB" write --old Rain --new Rainfall --id note --expected 1
```

`register` 原位登记 Markdown 或声明了 `FACTBASE_ENTITY` 的 Python 文件。文件声明的 ID 和 `--id` 必须一致，未指定时优先沿用路径绑定，新文件默认采用文件名去掉扩展名后的部分。单文件支持 `--expected REV`，传零表示仅创建。

两种文件都用 `rdf:type` 声明类型 ID。顶层出现 `kind` 时，单文件或整批登记都会失败。`--rdf-type` 只覆盖本次登记。省略时采用文件当前声明的类型。参数或声明指定的类型 ID 若被普通节点占用，登记会失败。只有缺省的 `entity` 可以自动改用 `type:entity`。文件和有效元数据不变时，回填相同类型 ID 会沿用节点修订和固定的类型修订。

目录使用 `--recursive`，跳过普通 Python 辅助脚本和符号链接。已登记的 Python 实体如果缺失有效声明，整批登记都会失败。

`write` 是新建和改写节点的唯一入口。省略 `--id` 时生成 ID，默认 `--expected 0` 表示仅创建。改写时传原 ID 和当前修订号，省略的方面沿用已存值。只改一处文字用 `--old` 和 `--new`。

## 关系与引用

```sh
"$FB" add note describes rain
"$FB" triples --subject note --json
"$FB" triples describes --json
"$FB" triples --predicate describes --object rain --distinct subject
"$FB" triples --subject note --object rain --distinct predicate
"$FB" triples --subject note --predicate describes --distinct object
"$FB" references '@rain#1' --json
"$FB" path note rain --depth 3 --budget 100
"$FB" trace note --direction out --relation describes
"$FB" find --where '{"id":"note"}' --edge-limit 1 --json
"$FB" read note --view table --json
"$FB" remove --subject note --predicate describes --object rain
```

`references '@rain#1'` 里的引用仍指向 `note#1`，此时原文已改到修订 2。关系只存在 SQLite 当前图中。`add` 参数顺序为主语、谓词、宾语，重复添加返回 `added=0`。查询返回 `items`，`--distinct` 返回去重 ID。按 `truncated` 和 `next_offset` 翻页。省略的位置表示任意值，**不带过滤条件的 `remove` 会移除所有三元组**。引用保存在主张节点上。历史读取不返回当前图。

`triples` 可按稳定 ID 组合过滤，或传一个位置参数，在三个位置匹配完整 ID、显示名或别名，保留所有同名命中。按名称查找可能扫描节点表。已知端点 ID 时，直接用 `--subject` 或 `--object` 缩小范围。关系分页会跳过前面已匹配的结果，偏移越深，读取成本越高。`items` 是命中的边，`nodes` 按 ID 显示端点，`--distinct predicate` 的 `counts` 给出每个谓词去重后的主语与宾语数量。

节点顶层的 `rdf:type` 是生效类型 ID。登记时若覆盖文件声明，`properties["rdf:type"]` 保留原类型 ID。

节点的 `edges.items` 只列直接边，顺序为出边、入边。`direction` 以本节点为准，`out` 表示出边，`in` 表示入边，`both` 表示自环。三元组始终保留原始方向。背景边默认每页 20 条，独立于命中项分页。可用 `find --where '{"id":"note"}'` 指定节点，把 `edges.next_offset` 传给 `--edge-offset`，保持 `--edge-limit` 不变。`read --view table` 同样返回前 20 个直接邻居及其已存值。

## 搜索、读取与变更记录

```sh
"$FB" find rain --source-kind entity --limit 20
"$FB" find rain --field body --pattern '**/*.md' --limit 20
"$FB" find --rdf-type numeric_observation --where '{"value":"15"}'
"$FB" resolve rain
"$FB" read rain --view types --json
"$FB" ls /files/notes --json
"$FB" read '@note#1' --field body --line 1 --count 20
"$FB" log rain --json
```

`ls` 默认列一层已登记的目录，`--depth` 可指定 1 到 32 层。`find` 默认检索已存字段与正文。用 `--field` 限定字段，例如 `rdfs:label`、`aliases`、`rdfs:comment`、`body` 或 `address.city`。可用 `--rdf-type`、`--source-kind entity|python`、`--where`、`--path` 和 `--pattern` 过滤。默认的 `--sort relevance` 按得分从高到低排列，同分时先按登记路径（无文件则为空），再按 `resource_ref` 排列。`--sort rdfs:label` 先按忽略大小写的名称，再按引用排列。`--sort ref` 只按引用排列。缺少名称时按 ID 展示。`properties` 保留自定义属性。

带检索词的 `find` 返回每个节点的最佳命中字段、片段、行号和适用的页码。用 `--field body` 只搜正文。配置向量提供方并建立索引后，`find` 自动按目标字段的向量分块召回。每页先看 `total`、`truncated`、`next_offset`，再检查 `missing`、`unindexed` 和 `warnings`。

`read` 接受 ID、文件路径或固定引用。修订号是正整数，引用末尾不能留空的 `#`，也不能用查询参数指定修订。类型和字段按所选修订解析。话题成员依赖当前图，历史读取请直接用成员的固定引用。默认返回内容，`--view table` 返回最多 20 个直接邻居及其已存值，直接边用 `triples` 分页。多跳和最短路径分别用 `trace` 和 `path`。`log` 列出节点修订。

只有实时读取已登记的 Python 实体才会执行 `get(context, params)`。`--params` 必须传 JSON 对象，省略时传空对象，显式 `null` 会失败。`--max-rows` 允许零，`--max-bytes` 和 `--timeout` 必须是正整数。实时读取和摘录只支持 `--format json` 和 `--format text`。要查看登记时的视图，请加 `--raw` 读取完整节点。参数无效时不会启动实体。字段摘录、`--raw`、`--rev` 和 `--as-of` 不执行。`--safe` 拒绝实时执行。

## 金额与类型继承

金额类型继承数值观测的字段，另要求文本币种。以下示例按表头分别保留币种和单位。

```sh
cp -n "$FB_ROOT/references/modeling/MoneyObservation.md" types/
cat types/MoneyObservation.md
"$FB" register types/MoneyObservation.md --expected 0
printf '%s\n' 'Acme FY2024 revenue USD 1250.000000 million' > notes/report.md
"$FB" register notes/report.md
"$FB" write '{"value":{"subject":"Acme","metric":"revenue","value":"1250.000000","period":"FY2024","currency":"USD","unit":"百万美元"}}' --rdf-type money_observation --id revenue --dcterms-references '[{"id":"report","rev":1,"locator":{"field":"body","line":1,"offset":0,"quote":"Acme FY2024 revenue USD 1250.000000 million"}}]'
"$FB" read '@revenue#1' --field value --json
"$FB" read '@revenue#1' --field currency --json
"$FB" read '@revenue#1' --view types --json
"$FB" references '@revenue#1' --json
```

两次字段摘录分别返回 `1250.000000` 和 `USD`。类型链从 `money_observation` 到 `numeric_observation`。项目负责核对币种、期间和单位，不自动换算。

## 谓词约束与继承

```sh
"$FB" write '{"value":{"fields":{"headcount":{"type":"integer","required":true}}}}' --rdf-type owl:Class --id company --rdfs-label Company
"$FB" write '{"value":{"rdfs:subClassOf":["company"]}}' --rdf-type owl:Class --id subsidiary --rdfs-label Subsidiary
"$FB" write '{"value":{"rdfs:domain":"company","rdfs:range":"company"}}' --rdf-type owl:ObjectProperty --id owns --rdfs-label Owns
"$FB" write '{"value":{"headcount":12}}' --rdf-type company --id parent --rdfs-label Parent
"$FB" write '{"value":{"headcount":2}}' --rdf-type subsidiary --id child --rdfs-label Child
"$FB" add parent owns child
"$FB" read '@child#1' --view types --json
"$FB" find --rdf-type owl:Class
"$FB" find --rdf-type owl:ObjectProperty
"$FB" check
```

子公司继承 `company` 的必填整数字段。`owns` 的定义域和值域提供推断依据。用 [SHACL 形状](../references/sdk/vocabulary.md)约束端点。`read --view types` 列出本次修订固定的类型及各级父类型，示例返回 `subsidiary#1` 和 `company#1`。父类型修改后，已有修订继续使用原定义。要采用新的约束，依次用 `write --expected` 修订子类型和实体。`ls /types` 也可查看自动创建的隐式类型。

## 页面服务

用 `init --template Normal` 补齐 [Normal](../templates/Normal/README.md) 的缺失文件，保留已有定制。在 `$FB_ROOT/fb-cli/repositories.json` 中[登记项目](../references/projects/web-server.md#register)后启动服务，即可从实体和连线查看来源。

```sh
"$FB_ROOT/bin/factbase" serve
```

`serve` 按注册表挂载多个项目，不接受 `--project`。用 `--registry FILE` 指定其他注册表时，文件路径相对于启动目录解析。表内的相对路径始终从注册表所在目录解析。每个项目维护自己的 `.factbase/web/`。

## Python 模块入口

用已安装依赖的解释器从两个源码目录查询同一项目。

```sh
cd "$FB_ROOT"
"$PYTHON" -m factbase_cli.cli --project "$DEMO" --safe schema --json
cd fb-cli
"$PYTHON" -m factbase_cli.cli --project "$DEMO" --safe schema --json
```

两个入口都不要求手动设置 `PYTHONPATH`。仓库的 `bin/factbase` 使用同一个包启动器。
