# 实体写入与修订

[SDK 运行前提与任务导航](README_CN.md) · [登记 Markdown](../entities/markdown-entities.md) · [声明 Python 实体](../entities/python-entities.md)

已有文件用 [`register`](api-reference.md#register) 原位登记。由程序提供完整内容时用 [`put`](api-reference.md#put)。下面把临时色卡记录的颜色写入说明，修正一处措辞，最后只删除示例创建的临时记录。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase writing ") as root:
    kb = Factbase(root)
    (Path(root) / "note.md").write_text("色卡说明\n", encoding="utf-8")
    first = kb.register("note.md", expected=0).entity
    card = kb.put("试色卡", "sample", {"value": {"color": "红色"}}, id="card").entity

    body = f"色卡说明\n颜色为{card.value['color']}。\n"
    draft = kb.update(first.id, first.rev, {"body": body}, reason="补充颜色").entity
    final = kb.edit(draft.id, "颜色为", "色卡为", expected=draft.rev).entity
    print(final.id, final.rev, final.value)
    print(kb.read(first.id, rev=first.rev).entity.value)
    removed = kb.delete(card.id, expected=card.rev).entity
    print(removed.id, removed.rev, removed.deleted)
```

说明 `note` 从修订 1 变为 3，末行是“色卡为红色。”。固定读回修订 1 仍只有“色卡说明”。这些单节点写入都返回 `KnowledgeResult`，下一次写入用上次返回的 `.entity.rev` 作为 `expected`。冲突时读取当前内容，再决定如何合并。

## 选择写入范围

- **登记或重登。** 传项目相对路径。首次可用 `expected=0` 限定只创建。重登沿用路径绑定的 ID，字节、生效类型和元数据都没变时复用修订。类型优先取本次 `type`，其次取文件声明，最后默认 `entity`。显式类型用准确 ID，两种文件都拒绝顶层 `kind`。目录用 `kb.register("notes", recursive=True)` 一次提交，省略 `id`、`type`、`expected`，从结果的 `["nodes"]` 取各项的 `id`、`rev`、`path`。
- **写完整记录。** `put` 默认只创建。修订时传原 ID、当前修订和完整内容。字典值放进 `content` 的 `value`，创建受管 Markdown 时给出正文字符串和 `path`。
- **改一部分。** [`update`](api-reference.md#update) 只替换指定的 `body`、`path` 或 `data`。传 `data` 时给出要保留的完整数据，不能当作逐键合并。只换一处文字用 [`edit`](api-reference.md#edit)，原文须在目标字段中唯一出现。Markdown 默认改正文，记录可用 `field` 指定文本字段。
- **删除。** 先处理[关联三元组](relations.md)，再用 [`delete`](api-reference.md#delete) 指定 ID 和当前修订。例中返回 `card 2 True`，删除标记可查[历史](evidence.md)。删除受管 Markdown 节点也会移除未发生外部改动的对应文件。

已有原生 `Entity` 时可用 `kb.save(entity)`，它把 `entity.rev` 作为 `put` 的 `expected`。与转换内容的 `kb.encode`、`kb.decode` 一样，`save` 是 SDK 辅助方法，不在公开操作清单中。
