# 检索与读取

[SDK 运行前提与任务导航](README_CN.md) · [目录说明](../entities/directory-readme.md) · [Python 实体](../entities/python-entities.md#read)

只有目录线索时用 [`ls`](api-reference.md#ls)。知道名称或别名时用 [`resolve`](api-reference.md#resolve) 获取全部精确匹配项，核对来源后选 ID。知道正文片段或属性时用 [`find`](api-reference.md#find)。已知 ID 或路径时可直接 [`read`](api-reference.md#read)。

下面查找红色圆片，按命中位置回读原句，再把颜色传给一个只回显参数的 Python 实体。两份文件都由示例创建。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase reading ") as root:
    kb = Factbase(root)
    fields = {"color": {"type": "text", "required": True}}
    kb.write({"value": {"fields": fields}}, id="sample", rdfs_label="样品", rdf_type="owl:Class")
    kb.write({"value": {"rdfs:subClassOf": ["sample"]}}, id="tile", rdfs_label="色片", rdf_type="owl:Class")
    (Path(root) / "card.md").write_text(
        "---\nrdfs:label: 圆片\naliases: [红片]\nrdf:type: tile\ncolor: red\n---\n圆形样片。\n",
        encoding="utf-8",
    )
    (Path(root) / "echo.py").write_text('''FACTBASE_ENTITY = {"rdfs:label": "回显"}
def get(context, params):
    return {"rows": [params]}
''', encoding="utf-8")
    kb.register("card.md")
    kb.register("echo.py")

    offset = 0
    while offset is not None:
        page = kb.ls("/files", limit=1, offset=offset)
        print([item["url"] for item in page["items"]])
        offset = page["next_offset"]
    print(kb.resolve("红片"))

    hits = kb.find("圆形", field="body", rdf_type="tile", where={"color": "red"})
    hit = hits["items"][0]
    print(hit["ref"], hit["snippet"])
    excerpt = kb.read(hit["ref"], field=hit["field"], line=hit["line"], count=1)
    print(excerpt["items"])
    print(kb.read(hit["ref"], view="types").rows)

    print(kb.read("echo", raw=True).provenance["meta"])
    live = kb.read("echo", params={"color": hit["properties"]["color"]})
    print(live["data"]["rows"])
```

## 如何使用结果

- **选文件。** 两页各有一个文件。遇到 `directory=True` 时将 `url` 传给下一次 `ls`。目录摘要取自直属且已登记的 README，详见[虚拟目录](../../SKILL.md#按目录浏览)。`resolve` 返回列表，本例唯一匹配的 ID 为 `card`。
- **找原文。** `find` 的 `rdf_type` 精确筛选生效类型，不含子类型。`where` 精确匹配属性。省略检索词可只筛选。带词时可限定 `rdfs:label`、`rdfs:comment`、`body` 或属性路径。本例命中 `@card#1`，摘录返回 `["圆形样片。"]`。有页码时一并传入 `page`。普通整条读取用 `.entity.value`。命中的 `ref` 或 `resource_ref`（`factbase://card#1`）固定修订，裸 ID 或路径读当前内容。
- **查定义。** `view="types"` 返回投影。逐行看 `.rows` 中的 `id`、`rev`、`rdfs:subClassOf`、`fields` 和 `required`。此处 `tile` 固定继承 `sample` 的修订 1，必填的 `color` 定义在父类型。
- **取实时值。** `ls`、`find`、原始读取和固定修订都不会执行 Python。实时读取用当前 ID，只有这时才能传 `params`。子进程执行 `get`，本例的 `data.rows` 为 `[{"color": "red"}]`。按需限制 `timeout`、`max_rows` 和 `max_bytes`。安全模式拒绝执行，仍可用 `raw=True` 查声明。

`find` 与 `ls` 在 `truncated` 为真时按 `next_offset` 续页。查漏时看 `find` 的 `missing`、`unindexed` 和可用的 `warnings`。向量检索还要看 `budget_reached`，必要时调整[检索预算或索引](../retrieval/retrieval-projections.md#vector-recall)。

命中项的 `edges` 独立分页，保持条件后将 `next_offset` 传给 `edge_offset`。节点的直接关系用 [`triples`](relations.md) 查询。固定修订不返回当前业务关系。
