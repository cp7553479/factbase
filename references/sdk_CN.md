# Python SDK、应用服务与适配器边界

[English version](sdk.md) · [语义契约](../docs/semantic-contract_CN.md)

本文说明当前已实现的 Python SDK 和共享应用边界；不把 HTTP 或 MCP 服务写成现有能力。HTTP/MCP 的边界与插件方向见文末。

## 当前 Python SDK

安装 `fb-cli` 后，在空项目中运行以下示例。SDK 与 CLI 共用项目文件和 `.factbase/facts.sqlite`。已有 Markdown 或 Python 文件用 `register` 原位登记。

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

- `find` 返回节点元数据和自定义 `properties`。顶层 `type` 是生效类型 ID，文件声明与它不同时，原声明保留在 `properties.type`。`triples`、`subjects`、`objects` 把命中项放在 `items`，节点按 ID 放在 `nodes`。每个节点的 `edges` 独立分页，可用 `edge_offset` 和 `edge_limit` 续取。`read` 返回直接 `relations`，按 `diagnostics.next_offset` 继续读取。多跳用 `trace`，最短路径用 `path`。参见[检索示例](retrieval.md)。
- `add` 返回 `added` 数量，重复三元组为零。查询中未指定的位置可以匹配任意值，后三种投影返回去重 ID。查询默认 `limit=50`，最大 1000。分页和预算参数须用整数。`find` 在筛选候选或调用向量服务前拒绝无效分页。按 `truncated` 和 `next_offset` 翻页。`remove` 返回 `removed` 数量。**无过滤条件会删除全部关系。**
- `kb.register("notes/report.md")` 和 `kb.register("entities/sales.py")` 返回单个 `KnowledgeResult`。显式 `expected=0` 表示仅创建。`type` 参数只覆盖本次登记。参数和文件声明都要求精确匹配类型 ID。两种文件都拒绝顶层的 `kind` 字段。只有缺省的 `entity` 支持[自动消歧](../docs/architecture_CN.md#原位登记)。`kb.register("entities", recursive=True)["nodes"]` 列出同一事务内登记的 ID、修订和路径。
- `ObjectRef(id, rev)` 固定节点修订，外部引用为 `factbase://ID#REV`。历史读取不混入当前关系。证据与置信度附在主张节点。用 `Decimal` 或十进制字符串表示精确值。
- `find`、`ls`、`get` 和历史读取不执行 Python。只有实时 `read(id, params=...)` 在子进程中执行声明的 `get(context, params)`。安全模式拒绝执行。详细约定见 [Python 实体](python-entities.md)。

## 如何查操作契约

`Factbase` 中标记 `@operation` 的方法定义公开操作面。CLI 与 SDK 共用这些操作规格；不要从示例或某个适配器的参数写法推导第二套 API。

精确的操作名、参数、默认值、模式和 JSON 形状，以当前安装/检出的程序为准：

```sh
$FB schema --json
$FB <operation> --help
```

`schema --json` 是机器可读的操作清单，相关 `--help` 是参数级契约。需要解释边界时，以 `fb-cli/src/factbase_cli/factbase.py` 的源码行为为准。调用方应保留 `limit`、`offset`、`next_offset`、`budget`、`truncated`、`missing`、`unindexed` 等有界诊断；检查这些字段前不要声称结果完整。

## 共享应用服务与适配器

`Factbase`/dispatch 是统一应用边界，负责 Store、修订、快照、文件登记、索引以及事务/提交后读回规则。节点修订与 RDFLib 三元组共用会话连接。嵌套操作通过 `tx.call` 在同一事务内读写，嵌套读取沿用当前快照。嵌套写入被拒绝后，即使调用者捕获了异常，事务也会回滚。

适配器可以转换输入和序列化输出，但必须保留操作身份、修订/并发检查、显式预算、渐进式披露、缺失字段行为、有界诊断以及写入提交/读回语义。不得发明占位符、静默抓取 URL、把 Connector 行/向量候选/FEL 结果当成原始事实，或增加平行的持久化/真相层。

扩展写命令若直接返回 `tx.call("register", path="entities", recursive=True)`，分发层会在回调结束后核对整批修订。

`.factbase/app.py` 中的扩展以当前进程权限运行，没有沙箱隔离。审阅代码后执行 `fingerprint`，再执行 `trust DIGEST`；源码变化会使信任失效。`--safe` 会跳过扩展。

## HTTP 与 MCP 边界

当前仓库没有托管 HTTP 服务、MCP Server、网络 API、认证层、进程启动器、健康检查、联邦或 Postgres 后端。可信扩展位于 `.factbase/app.py`，使用当前进程权限运行；`--safe` 会跳过扩展。

因此 HTTP/MCP 目前只是未来的宿主适配器或插件方向。若未来宿主增加它们，应暴露现有操作规格并调用同一应用服务，保持上述 SDK/CLI 语义。传输、认证、生命周期、权限、序列化策略和部署由宿主负责。在实现与测试出现前，不要记录 endpoint、MCP tool、schema 或可用性承诺。

语义模型与非目标见[语义契约](../docs/semantic-contract_CN.md)和[架构说明](../docs/architecture_CN.md)。
