# 有向关系与引用

[SDK 运行前提与任务导航](README_CN.md) · [正文标记规则](../entities/markdown-entities.md#body-mentions) · [引用、来源与核查](references.md)

查“说明里提到了谁”用 [`cite`](api-reference.md#cite)，查“哪个节点整体引用了它”用 [`references`](api-reference.md#references)，查“柜里装了什么”用显式写入的有向三元组。三者分别记录，不能互相推断。

下面自建一个柜子，柜中有盒，盒中有色卡。柜子的说明直接提到色卡，一个标签节点整体引用色卡，从柜子沿 `contains` 找到色卡需要两跳。

```python
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase graph ") as root:
    kb = Factbase(root)
    kb.write({"value": {}}, id="card", rdfs_label="色卡", rdf_type="sample")
    kb.write({"value": {}}, id="box", rdfs_label="盒", rdf_type="container")
    kb.write({"path": "case.md", "value": "柜内样品见 [[cite:card]]。\n"}, id="case", rdfs_label="柜", rdf_type="container")
    print(kb.cite("case")["items"])
    print(kb.cite("card", direction="in")["items"])

    print(kb.add("case", "contains", "box"))
    print(kb.add("box", "contains", "card"))
    matches = kb.triples(subject="case", edge_limit=1)
    print(matches["items"], matches["nodes"]["box"]["edges"])
    print(kb.triples(subject="case", predicate="contains", distinct="object")["items"])
    print(kb.triples(predicate="contains", object="card", distinct="subject")["items"])
    predicates = kb.triples(distinct="predicate")
    print(predicates["items"], predicates["counts"])

    route = kb.path("case", "card", direction="out", relation="contains")
    print(route["path"], route["truncated"], route["errors"])
    walk = kb.trace("case", direction="out", relation="contains", depth=2)
    print([node["id"] for node in walk["nodes"]], walk["edges"])

    kb.write({}, id="tag", rdfs_label="标签", rdf_type="entity", dcterms_references=[{"id": "card", "note": "柜内样品"}])
    print(kb.references("tag")["items"])
    print(kb.references("card", direction="in")["items"])
    print(kb.cite("tag")["items"])
    links = kb.trace("case", direction="out", depth=1)
    print([(edge["predicate"], edge["category"], edge["object"]) for edge in links["edges"]])

    print(kb.remove(subject="box", predicate="contains", object="card"))
    print(kb.cite("case")["items"])
```

## 选择查询范围

- **正文提及。** [`cite`](api-reference.md#cite) 列出 Markdown 正文里 `[[cite:ID]]` 的目标，默认出向返回 `card`，`direction="in"` 反查返回 `case`。每项含 `id`、`rdfs:label`、`rev`。目标按所选视图解析，未解析的目标仍可能有 ID，名称和修订为空。将非空 `next_offset` 传给 `offset` 续页，传 `rev` 查当时的视图。
- **整节点引用。** [`references`](api-reference.md#references) 列出 [`write`](api-reference.md#write) 写入的引用，每项含 `id`、`rev`、`rdfs:label` 和写入时的 `note`、`locator`。它固定修订，不随目标改名而变。反查返回引用它的节点。正文提及不会出现在这里，整节点引用也不会出现在 `cite` 中。
- **直接关系。** [`add`](api-reference.md#add) 按主语、谓词、宾语 ID 连边，新增时 `added=1`，重复时为 0。[`triples`](api-reference.md#triples) 的 `items` 只含命中的边，这里只有柜到盒。端点按 ID 放在 `nodes`。盒的 `edges` 同时涵盖入边和出边，本例第一页的 `next_offset=1`。保持查询条件，将它传给 `edge_offset` 续取。外层匹配另用 `offset` 翻页，并查看 `missing`。
- **只取一端或统计。** 同一个 `triples` 加 `distinct`。`distinct="object"` 查柜中有什么，`distinct="subject"` 查谁装着色卡，两次都得到去重的 `["box"]`。`distinct="predicate"` 按谓词统计，本例 `counts["contains"]` 有两个不同主语和两个不同宾语。
- **多跳。** 已知两端用 [`path`](api-reference.md#path) 取一条最短路径，本例为 `["case", "box", "card"]`。只知起点用 [`trace`](api-reference.md#trace) 广度优先遍历。默认双向，顺着业务方向查时指定 `direction="out"` 和 `relation="contains"`。遍历也会经过整节点引用等派生边，按 `edges` 中的 `category` 区分。若 `truncated` 为真或 `errors` 非空，先检查深度、节点上限、边预算或缺失项，不能断定不存在路径。

[`remove`](api-reference.md#remove) 省略的位置会匹配任意值，**不带条件会清空关系图**。示例只删除临时库的指定三元组，返回 `removed=1`，柜子的正文仍提到色卡。业务关系只保存当前状态，固定修订读取不会补入当前图。
