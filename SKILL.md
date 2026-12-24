---
name: factbase
description: "在项目中用 Factbase 管理和检索知识。原位登记 Markdown 和 Python 实体，按字段查找节点，建立有向关系，记录观测，追溯证据，按需计算动态指标，或用 factbase serve 启动多个知识库的页面。"
---

# Factbase 使用流程

按[安装指南](README_CN.md#安装)或[英文安装指南](README.md#install)设置 `FB`、`FB_ROOT` 和 `PYTHON`。在项目根目录执行命令，或在操作名前加 `--project <PROJECT_DIR>`。运行示例前先替换占位符。

用 `init` 初始化项目。`--template <NAME>` 只补齐缺失的模板文件。只有显式传入 `--git` 才会尝试初始化本地 Git。自行用 Git 管理文件历史，备份项目时一并保留 `.factbase/facts.sqlite`。其中的节点修订和当前关系图无法靠重新登记文件恢复。遇到[数据库结构](docs/architecture.md#state-and-identity)不兼容时，保留原库，在其他目录新建项目。

## 管理来源、事实与判断

原始记录和数值由权威来源维护。知识库记录来源、稳定定位、输入字段和统计口径。分开保存观测事实、派生结果和研究判断，判断应能追溯到[支撑证据](references/provenance-and-integrity.md)。缺失值保持未知，不猜测、不复制整表，不把密钥写进文件、命令或返回值。

用 `cite` 登记来源和定位信息。它不会抓取网址。将返回的 `entity.rev` 填入 `<SOURCE_REV>`。

```sh
"$FB" cite '<SOURCE_URL>' --id '<SOURCE_ID>' --locator '{"key_field":"<KEY_FIELD>","fields":["<LEFT_FIELD>","<RIGHT_FIELD>"]}' --metadata '{"basis":"<BASIS>"}' --json
```

将下面的 [Python 实体](references/python-entities.md)保存到项目相对路径 `<ENTITY_PATH>`，文件扩展名为 `.py`。将 `PROJECT_HELPER` 替换为[实例自有的只读取数模块](references/database-examples.md)。由该模块实现 `read_inputs`，按期间或记录键只读取所需字段。此例按期间取出两个同口径的十进制字符串以及记录键、单位和来源版本，缺少输入时由取数模块报错。

```python
from decimal import Decimal
from PROJECT_HELPER import read_inputs

FACTBASE_ENTITY = {"id": "<METRIC_ID>", "description": "<BASIS>", "source_ref": "@<SOURCE_ID>#<SOURCE_REV>"}

def get(context, params):
    period = params["period"]
    fields = ["<LEFT_FIELD>", "<RIGHT_FIELD>"]
    row = read_inputs(context["project"], period, fields)
    value = Decimal(row[fields[0]]) - Decimal(row[fields[1]])
    return {
        "value": str(value), "unit": row["unit"], "period": period,
        "source_ref": FACTBASE_ENTITY["source_ref"], "fields": fields,
        "record_key": row["<KEY_FIELD>"], "source_version": row["source_version"],
    }
```

登记实体并读取指定期间的结果，再按返回的 `data.source_ref` 追溯来源。

```sh
"$FB" register '<ENTITY_PATH>'
"$FB" read '<METRIC_ID>' --params '{"period":"<PERIOD>"}' --json
"$FB" read '@<SOURCE_ID>#<SOURCE_REV>' --trace --json
```

用引文中的定位和口径，结合 `data.source_version`、`data.record_key` 和 `data.fields`，回到来源核对输入。外部数据会变化，实体修订固定登记文件的哈希和声明，不能充当数据快照。需要复算时，保留来源版本或采集时间，另用 `observe` 记录[原始观测](references/research-workflow.md)并固定证据修订。

## 登记项目文件

- 用 `register` 原位登记 Markdown 或顶层声明了 `FACTBASE_ENTITY` 字典字面量的 Python 文件。文件内容、注释和换行保持原样。文件声明的 `id` 必须与 `--id` 一致。已有路径沿用绑定的 ID，新文件默认使用不含扩展名的文件名。
- 两种文件都用 `type` 声明类型 ID，拒绝顶层 `kind`。`--type` 只覆盖本次登记。只有默认类型 `entity` 在 ID 被占用时可自动改用 `type:entity`。文件字节、有效类型和元数据不变时沿用原修订。
- `name` 缺省时显示 ID，`url` 来自文件路径。用 `description`、`keywords` 和 `aliases` 帮助检索。
- 外部编辑后重新登记。`--expected <REV>` 指定预期修订，`--expected 0` 仅允许新建。`--recursive` 跳过普通辅助脚本、符号链接和运行时目录。已登记的 Python 实体声明损坏会导致整批失败。
- 实时读取前检查代码。`--params` 接受 JSON 对象，`--max-rows` 为非负整数。字段摘录、`--raw`、`--rev`、`--as-of` 和类型视图均不执行实体。`--safe` 跳过项目扩展并拒绝实时执行。

## 连接实体

用 `add` 在有效节点之间建立有向三元组。重复添加同一三元组不会产生副本。谓词的主语和宾语约束按两端固定的类型及祖先 ID 校验。

```sh
"$FB" add '<SUBJECT_ID>' '<PREDICATE_ID>' '<OBJECT_ID>'
"$FB" triples --subject '<SUBJECT_ID>' --json
"$FB" objects --subject '<SUBJECT_ID>' --predicate '<PREDICATE_ID>'
```

`triples` 返回匹配的边和端点。`subjects`、`predicates`、`objects` 分别返回去重后的主语、谓词和宾语 ID。省略的条件匹配任意值。重新登记文件保留已有关系。删除节点前用 `remove` 移除其入边和出边。**不带筛选条件的 `remove` 会清空整个关系图。**

## 检索、读取与修订

- 用 `ls` 浏览已登记目录，用 `find` 检索字段和正文。`--field` 限定字段，`--where` 精确匹配属性，`--type` 筛选生效类型，`--source-kind python` 只查 Python 声明。有可用向量时在目标字段的分块内召回，否则检索文本。
- 命中项包含元数据、自定义属性 `properties` 和直接关系 `edges`。带检索词时，按返回的 `ref`、`field`、`line` 和适用的 `page` 用 `read` 核对 `snippet` 上下文。命中项和边[分别翻页](references/retrieval.md)，下一页分别传 `--offset` 和 `--edge-offset`。判断是否完整时检查 `truncated`、`next_offset`、`missing` 和 `unindexed`。
- 用 `resolve` 匹配名称和别名，`path` 找最短路径，`trace` 做有界遍历，`read --trace` 追溯证据。
- 用 `put` 保存类型化内容或创建受管 Markdown。`update` 替换指定字段，`edit` 替换唯一匹配的文本。写入时使用读到的修订号。`delete` 留下删除记录，也可能移除受管文件。用 `log` 查看修订，用 `check` 检查引用、文件变化和约束。
- 用 `put <NAME> type` 定义字段和继承，用 `put <NAME> predicate` 定义两端约束。`find --type type` 和 `find --type predicate` 列出显式定义。`read <ID> --view types` 查看所选修订固定的[类型与继承链](references/knowledge-modeling.md)。`vocabulary` 列出扩展策略和编解码器。
- 用 `schema` 查看操作清单，`"$FB" --safe schema --json` 只列核心操作，用操作的 `--help` 查参数和默认值。项目自行管理研究问题、资料缺口、来源评估和报告。

## 启动页面服务

1. 用 `"$FB" --project "<PROJECT_DIR>" init --template research-project` [初始化知识库和研究页](references/web-server.md#templates)。
2. 在 `$FB_ROOT/repositories.json` [登记各库](references/web-server.md#register)，保留已有条目。每个名称对应同一端口下的独立网址前缀。
3. 检查各库应用代码后，用 `"$FB_ROOT/bin/factbase" serve` [启动服务](references/web-server.md#start)。应用以当前用户权限运行。
4. 在各库的 `.factbase/web/` 中[定制或单独运行页面](references/web-server.md#write-pages)。默认页面保持只读，按变更内容[刷新数据或重载代码](references/web-server.md#refresh)。

## 参考资料

- [Markdown 与记录](references/markdown-entities.md) · [按指标取数](references/database-examples.md#one-entity-per-metric) · [导出模板](references/template-export.md)
- [目录浏览](references/directory-browsing.md) · [检索与投影](references/retrieval-projections.md) · [知识整理方法](references/knowledge-methodology.md)
- [Python SDK](references/sdk.md) · [操作参考](references/api-reference.md) · [扩展与适配器](references/extensions-and-adapters.md) · [页面服务](references/web-server.md)
