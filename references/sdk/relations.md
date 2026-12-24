# 有向关系与正文引用

[SDK 运行前提与任务导航](../sdk_CN.md) · [正文标记规则](../markdown-entities.md#body-references)

查“说明里提到了谁”用 [`references`](../api-reference.md#references)。查“柜里装了什么”用显式写入的有向三元组。查“哪段原文支持这个数值”用[绑定到观测的引文](evidence.md)。三者分别记录，不能互相推断。

下面自建一个柜子，柜中有盒，盒中有色卡。柜子的说明直接提到色卡，但从柜子沿 `contains` 找到色卡需要两跳。

```python
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase graph ") as root:
    kb = Factbase(root)
    kb.put("色卡", "sample", {"value": {}}, id="card")
    kb.put("盒", "container", {"value": {}}, id="box")
    note = {"path": "case.md", "value": "柜内样品见 [[crite:card]]。\n"}
    kb.put("柜", "container", note, id="case")
    print(kb.references("case")["items"])
    print(kb.references("card", direction="in")["items"])
    print(kb.triples(subject="case")["items"])

    print(kb.add("case", "contains", "box"))
    print(kb.add("box", "contains", "card"))
    matches = kb.triples(subject="case", edge_limit=1)
    print(matches["items"], matches["nodes"]["box"]["edges"])
    print(kb.objects(subject="case", predicate="contains")["items"])
    print(kb.subjects(predicate="contains", object="card")["items"])
    print(kb.predicates()["counts"])

    route = kb.path("case", "card", direction="out", relation="contains")
    print(route["path"], route["truncated"], route["errors"])
    walk = kb.trace("case", direction="out", relation="contains", depth=2)
    print([node["id"] for node in walk["nodes"]], walk["edges"])

    print(kb.remove(subject="box", predicate="contains", object="card"))
    print(kb.references("case")["items"])
```

## 选择查询范围

- **正文提及。** 默认出向返回 `card`，反查返回 `case`，此时三元组为空。每项含 `id`、`name`、`rev`，未解析的目标仍可能有 ID，名称和修订为空。将非空 `next_offset` 传给 `offset` 续页。传 `rev` 可查指定节点修订当时的引用视图。
- **直接关系。** [`add`](../api-reference.md#add) 按主语、谓词、宾语 ID 连边，新增时 `added=1`，重复时为 0。[`triples`](../api-reference.md#triples) 的 `items` 只含命中的边，这里只有柜到盒。端点按 ID 放在 `nodes`。盒的 `edges` 同时涵盖入边和出边，本例第一页的 `next_offset=1`。保持查询条件，将它传给 `edge_offset` 续取。外层匹配另用 `offset` 翻页，并查看 `missing`。
- **只取一端或统计。** [`objects`](../api-reference.md#objects) 查柜中有什么，[`subjects`](../api-reference.md#subjects) 查谁装着色卡，两次都得到去重的 `["box"]`。[`predicates`](../api-reference.md#predicates) 按谓词统计，本例 `counts["contains"]` 有两个不同主语和两个不同宾语。
- **多跳。** 已知两端用 [`path`](../api-reference.md#path) 取一条最短路径，本例为 `["case", "box", "card"]`。只知起点用 [`trace`](../api-reference.md#trace) 广度优先遍历。默认双向，顺着业务方向查时指定 `direction="out"` 和 `relation="contains"`。遍历也能经过证据等派生引用，按 `edges` 中的 `category` 区分。若 `truncated` 为真或 `errors` 非空，先检查深度、节点上限、边预算或缺失项，不能断定不存在路径。

[`remove`](../api-reference.md#remove) 省略的位置会匹配任意值，**不带条件会清空关系图**。示例只删除临时库的指定三元组，返回 `removed=1`，柜子的正文仍提到色卡。业务关系只保存当前状态，固定修订读取不会补入当前图。
