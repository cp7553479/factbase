# 引用、来源与核查

[SDK 运行前提与任务导航](README_CN.md) · [观测类型选用指南](../modeling/observation-types.md) · [来源与引用](../../docs/source-evidence-guide_CN.md)

整节点引用用 [`write`](api-reference.md#write) 的 `references` 写入，每条可以带批注和来源定位。写入时核对目标并固定修订。下面在临时库中用虚构的收入表演示如何沿引用读回原始金额。[`init`](api-reference.md#init) 只补齐模板文件。查看定义后，用 [`register`](api-reference.md#register) 依次登记父类型和子类型。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase references ") as root:
    kb = Factbase(root)
    print(kb.init(template="basic-project")["added"])
    kb.register("types/Observation.md", expected=0)
    kb.register("types/MoneyObservation.md", expected=0)

    line = "乙厂 2025 年合并营业收入 12.50 万元人民币"
    (Path(root) / "sample.md").write_text(line + "\n", encoding="utf-8")
    source = kb.register("sample.md").entity
    fields = {
        "subject": "乙厂", "metric": "营业收入", "period": "2025",
        "value": "12.50", "unit": "万元", "currency": "CNY", "accounting_basis": "合并",
    }
    income = kb.write(
        {"value": fields}, id="income", name="营业收入", type="money_observation",
        references=[{"id": source.id, "locator": {"field": "body", "line": 1, "offset": 0, "quote": line}}],
    ).entity
    print(income.value["value"], income.value["unit"], income.references[0].rev)
    print(kb.read(income.id, rev=income.rev, field="currency")["items"])
    print([row["id"] for row in kb.read(income.id, view="types").rows])

    kb.write(old="乙厂", new="乙厂集团", id=source.id, expected=source.rev, reason="补全名称")
    print([(row["rev"], row["reason"]) for row in kb.log(source.id)])
    reference = kb.references(income.id)["items"][0]
    print(reference["id"], reference["rev"], reference["locator"]["quote"])
    print(kb.read(reference["id"], rev=reference["rev"]).entity.value)
    print(kb.references(source.id, direction="in")["items"])
    print(kb.check())
```

## 从记录回到原文

- **写入引用。** 每条引用用 `id` 指向目标节点，可附 `note` 和自由的 `locator`。行、页从 1 开始，`offset` 从所选文本开头按字符从 0 计。省略 `rev` 时固定到目标的当前修订。目标不存在报 `missing`，修订不存在报 `missing revision`，目标已删除且未指定修订报 `deleted`。
- **保留或替换。** 重写记录时省略 `references` 会沿用已存的引用，传 `references=[]` 才清空。整节点引用随修订保存，改写不会改动旧修订。
- **定位原句。** 读回的金额为 `12.50` 万元，币种摘录为 `['CNY']`。金额类型继承 `numeric_observation` 的字段。只写普通数值时，单独登记父类型即可，无需币种。
- **核实修订。** [`log`](api-reference.md#log) 显示来源已到修订 2。引用仍指向 `sample 1`，沿固定的修订读到更名前的原句。来源可信度及口径仍需结合原始材料判断。
- **查反向引用。** [`references`](api-reference.md#references) 默认列出节点引用的目标，`direction="in"` 列出引用它的节点。两项都分页返回 `items` 和 `next_offset`，传 `rev` 时按所选视图解析。
- **核查项目。** [`check`](api-reference.md#check) 检查存储完整性、约束、引用和文件漂移等。本例得到 `{"ok": True, "errors": [], "warnings": []}`。

## 正文提及

Markdown 正文里的 `[[crite:ID]]` 是提及，由 [`cite`](api-reference.md#cite) 按所选视图列出目标，不固定修订，也不会进入 `references`。两者各自存取，见[关系与引用](relations.md)。

## 迁移旧版项目

修订版本 8 的项目把整节点引用存为节点上的 `evidence`、`evidence_revs`，以及引用节点上的 `source`、`source_rev`。当前核心在打开、检查和写入时拒绝它，报 `unsupported project schema 8`。更新代码后关闭所有写入进程，在[安装](../../README_CN.md#安装)时建好的环境中运行一次性迁移：

```sh
"$PYTHON" "$FB_ROOT/scripts/migrate_references.py" "$PROJECT"
```

迁移把每个修订写入新库，序列、修订号、时间和操作者不变。节点上的 `evidence` 列表和引用节点（`kind: evidence`）带修订的 `source` 变成整节点引用，引用节点改以 `evidence` 为类型，其余属性原样保留，其他节点上名为 `source` 的业务字段不受影响。三元组、快照和提交记录原样复制，索引重建，内容有变化的修订不带走旧向量，项目文件不被改写。目标缺失或已有名为 `references` 的字段时，迁移在替换前报错，原库不变。旧库保留为 `.factbase/facts.v8.sqlite`，用 `check` 确认后手动删除。库旁存在 `pending.json`、日志或 WAL 文件、未完成的 `facts.sqlite.new` 或旧库备份，或库不是修订版本 8 时，迁移拒绝运行。

旧版本同样拒绝打开迁移后的库。仍在用旧版本读取该项目的实例要先更新再迁移。

输出 `revisions`（迁移的修订数）、`references`（转换的引用数）和 `previous`（旧库路径）。
