# 实体写入与修订

[SDK 运行前提与任务导航](README_CN.md) · [登记 Markdown](../entities/markdown-entities.md) · [声明 Python 实体](../entities/python-entities.md)

已有文件用 [`register`](api-reference.md#register) 原位登记。由程序提供内容时用 [`write`](api-reference.md#write)，它是新建和改写节点的唯一入口。下面写入一张色卡记录，补充说明的正文，修正一处措辞，最后只删除示例创建的临时记录。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase writing ") as root:
    kb = Factbase(root)
    (Path(root) / "note.md").write_text("色卡说明\n", encoding="utf-8")
    first = kb.register("note.md", expected=0).entity
    card = kb.write({"value": {"color": "红色"}}, id="card", rdfs_label="试色卡", rdf_type="sample").entity

    body = f"色卡说明\n颜色为{card.value['color']}。\n"
    draft = kb.write({"value": body}, id=first.id, expected=first.rev, reason="补充颜色").entity
    final = kb.write(old="颜色为", new="色卡为", id=draft.id, expected=draft.rev).entity
    print(final.id, final.rev, final.value)
    print(kb.read(first.id, rev=first.rev).entity.value)
    removed = kb.delete(card.id, expected=card.rev).entity
    print(removed.id, removed.rev, removed.deleted)
```

说明 `note` 从修订 1 变为 3，末行是“色卡为红色。”。固定读回修订 1 仍只有“色卡说明”。这些单节点写入都返回 `KnowledgeResult`，下一次写入用上次返回的 `.entity.rev` 作为 `expected`。冲突时读取当前内容，再决定如何合并。

## 选择写入范围

- **登记或重登。** 传项目相对路径。首次可用 `expected=0` 限定只创建。重登沿用路径绑定的 ID，字节、生效类型和元数据都没变时复用修订。类型优先取本次 `rdf_type`，其次取文件声明，最后默认 `entity`。显式类型用准确 ID，两种文件都拒绝顶层 `kind`。目录用 `kb.register("notes", recursive=True)` 一次提交，省略 `id`、`rdf_type`、`expected`，从结果的 `["nodes"]` 取各项的 `id`、`rev`、`path`。
- **新建。** 省略 `id` 时生成 ID。字典值放进 `content` 的 `value`。给出正文字符串和 `path` 时创建受管 Markdown 文件，只给 `path` 时绑定已有文件。`rdfs_label`、`rdf_type`、`dcterms_references` 和 `confidence` 在同一次调用中给出。
- **改写。** 传原 ID 和当前修订。省略的方面沿用已存值，`content` 可含 `value`、`path`、`format` 和 `value_type`，其中 `value` 整体替换，不是逐键合并。只换一处文字用 `old` 和 `new`，原文须在目标字段中唯一出现。Markdown 默认改正文，记录用 `field` 指定文本字段，默认是 `value`。`reason` 记入历史。
- **删除。** 先处理[关联三元组](relations.md)，再用 [`delete`](api-reference.md#delete) 指定 ID 和当前修订。例中返回 `card 2 True`，删除标记可查[历史](api-reference.md#log)。删除受管 Markdown 节点也会移除未发生外部改动的对应文件。
