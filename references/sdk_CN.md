# Python SDK、应用服务与适配器边界

[English version](sdk.md) · [语义契约](../docs/semantic-contract_CN.md)

本文说明 Python SDK 和共享应用边界。托管调用 SDK 的项目页面，见 [Web 服务器](web-server.md)。

## 当前 Python SDK

按[安装指南](../README_CN.md#安装)设置环境后，在空目录中用 `"$PYTHON"` 运行示例。SDK 与 CLI 共用项目文件和 `.factbase/facts.sqlite`。已有 Markdown 或 Python 文件用 `register` 原位登记。

```python
from factbase_cli import Entity, Factbase

kb = Factbase(".")
kb.save(Entity("Alice", "person", "Alice", id="a"))
kb.save(Entity("Acme", "company", "Acme", id="b"))
print(kb.ls("/entities")["items"])
print(kb.add("a", "works_at", "b"))
hit = kb.find("Alice", type="person", edge_limit=1)["items"][0]
print(hit["edges"]["items"])
print(kb.read(hit["ref"]).entity.value)
print(kb.triples(subject="a")["items"])
print(kb.subjects(predicate="works_at", object="b")["items"])
print(kb.predicates(subject="a")["counts"])
print(kb.objects(subject="a", predicate="works_at")["items"])
print(kb.remove(subject="a", predicate="works_at", object="b"))
```

- 用 `kb.references("report")` 读取正文中 `[[crite:ID]]` 的目标，用 `direction="in"` 反查来源。传 `rev` 可固定到该节点修订时的视图。见[正文引用](markdown-entities.md#body-references)。
- 用 `kb.find("季度", field="description")` 限定检索字段。命中项包含 `snippet`、`field`、`line` 和适用的 `page`。为实例传入 `embedding_provider` 后，用 `kb.rebuild_index()` 索引存量数据。提交后复用同模型、同版本下未变文本的向量，按新修订更新定位。缺少目标字段向量的节点按文本匹配，混合命中时查看 `warnings`。详见[检索策略](retrieval-projections.md)。
- `find` 返回节点元数据和自定义 `properties`。顶层 `type` 是生效类型 ID，文件声明与它不同时，原声明保留在 `properties.type`。`triples`、`subjects`、`objects` 把命中项放在 `items`，节点按 ID 放在 `nodes`。每个节点的 `edges` 独立分页，可用 `edge_offset` 和 `edge_limit` 续取。`read` 返回直接 `relations`，按 `diagnostics.next_offset` 继续读取。多跳用 `trace`，最短路径用 `path`。参见[检索示例](retrieval.md)。
- `add` 返回 `added` 数量，重复三元组为零。查询中未指定的位置可以匹配任意值，后三种投影返回去重 ID。查询默认 `limit=50`，最大 1000。分页和预算参数须用整数。`find` 在筛选候选或调用向量服务前拒绝无效分页。按 `truncated` 和 `next_offset` 翻页。`remove` 返回 `removed` 数量。**无过滤条件会删除全部关系。**
- `kb.register("notes/report.md")` 和 `kb.register("entities/sales.py")` 返回单个 `KnowledgeResult`。显式 `expected=0` 表示仅创建。`type` 参数只覆盖本次登记。参数和文件声明都要求精确匹配类型 ID。两种文件都拒绝顶层的 `kind` 字段。只有缺省的 `entity` 支持[自动消歧](../docs/architecture_CN.md#原位登记)。`kb.register("entities", recursive=True)["nodes"]` 列出同一事务内登记的 ID、修订和路径。
- `ObjectRef(id, rev)` 固定节点修订，外部引用为 `factbase://ID#REV`。历史读取不混入当前关系。证据与置信度附在主张节点。用 `Decimal` 或十进制字符串表示精确值。
- `kb.read(id, view="types").rows` 给出固定的类型定义和继承链。`find`、`ls`、`read(id, raw=True)` 和历史读取不执行 Python 实体。只有实时 `read(id, params=...)` 在子进程中执行声明的 `get(context, params)`。安全模式拒绝执行。详细约定见 [Python 实体](python-entities.md)。

## 如何查操作契约

`Factbase` 中标记 `@operation` 的方法定义公开操作面。CLI 与 SDK 共用这些操作规格；不要从示例或某个适配器的参数写法推导第二套 API。

精确的操作名、参数、默认值、模式和 JSON 形状，以当前安装/检出的程序为准：

```sh
"$FB" schema --json
"$FB" find --help
```

`schema --json` 是机器可读的操作清单，相关 `--help` 是参数级契约。实现分别见[运行时入口](../fb-cli/src/factbase_cli/factbase.py)、[操作实现](../fb-cli/src/factbase_cli/operations/)和[分发器](../fb-cli/src/factbase_cli/runtime/dispatch.py)。调用方应保留 `limit`、`offset`、`next_offset`、`budget`、`truncated`、`missing`、`unindexed` 等有界诊断；检查这些字段前不要声称结果完整。

## 共享应用服务与适配器

`Factbase`/dispatch 是统一应用边界，负责 Store、修订、快照、文件登记、索引以及事务/提交后读回规则。节点修订与 RDFLib 三元组共用会话连接。嵌套操作通过 `tx.call` 在同一事务内读写，嵌套读取沿用当前快照。嵌套写入被拒绝后，即使调用者捕获了异常，事务也会回滚。

适配器可以转换输入和序列化输出，但必须保留操作身份、修订/并发检查、显式预算、渐进式披露、缺失字段行为、有界诊断以及写入提交/读回语义。不得发明占位符、静默抓取 URL、把向量候选当成原始事实，或增加平行的持久化/真相层。

扩展写命令若直接返回 `tx.call("register", path="entities", recursive=True)`，分发层会在回调结束后核对整批修订。

`.factbase/app.py` 中的扩展以当前进程权限运行，没有沙箱隔离。每个实例首次使用时加载。`--safe` 会跳过扩展。

## HTTP 与 MCP 边界

Factbase 提供本地 CLI 和 SDK。通过 HTTP 或 MCP 提供操作的宿主调用同一应用服务，并负责传输、认证、生命周期、权限和部署。

语义模型与非目标见[语义契约](../docs/semantic-contract_CN.md)和[架构说明](../docs/architecture_CN.md)。
