# 来源、观测与核查

[SDK 运行前提与任务导航](README_CN.md) · [观测类型选用指南](../modeling/observation-types.md) · [来源与证据](../../docs/source-evidence-guide_CN.md)

先按[安装指南](../../README_CN.md#安装)把 `FB_ROOT` 指向 Skill 目录。下面在临时库中用虚构的收入表演示如何读回原始金额。[`init`](api-reference.md#init) 只补齐模板文件。查看定义后，用 [`register`](api-reference.md#register) 依次登记父类型和子类型。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase evidence ") as root:
    kb = Factbase(root)
    print(kb.init(template="basic-project")["added"])
    kb.register("types/Observation.md", expected=0)
    kb.register("types/MoneyObservation.md", expected=0)

    line = "乙厂 2025 年合并营业收入 12.50 万元人民币"
    (Path(root) / "sample.md").write_text(line + "\n", encoding="utf-8")
    source = kb.register("sample.md").entity
    quote = kb.cite(
        f"@{source.id}#{source.rev}", id="quote",
        locator={"field": "body", "line": 1, "offset": 0, "quote": line},
    ).entity
    fields = {
        "subject": "乙厂", "metric": "营业收入", "period": "2025",
        "value": "12.50", "unit": "万元", "currency": "CNY", "accounting_basis": "合并",
    }
    income = kb.put(
        "营业收入", "money_observation", {"value": fields}, id="income",
        evidence=[{"id": quote.id, "rev": quote.rev}],
    ).entity
    print(income.value["value"], income.value["unit"], income.evidence)
    print(kb.read(income.id, rev=income.rev, field="currency")["items"])
    print([row["id"] for row in kb.read(income.id, view="types").rows])

    kb.edit(source.id, "乙厂", "乙厂集团", expected=source.rev, reason="补全名称")
    print([(row["rev"], row["reason"]) for row in kb.log(source.id)])
    proof = kb.read(income.id, rev=income.rev, trace=True).provenance["citations"][0]
    print(proof["source"], proof["source_rev"], proof["verified"])
    print(kb.read(proof["source"], rev=proof["source_rev"]).entity.value)
    print(kb.check())
```

## 从观测回到原文

- **定位原句。** [`cite`](api-reference.md#cite) 用 `@ID#REV` 指定库内来源。行、列、页从 1 开始，`offset` 从所选文本开头按字符从 0 计。HTTP(S) URL 只记录地址、定位和采集信息，`verified` 为假。
- **核对字段。** [`put`](api-reference.md#put) 保存记录及引文修订。读回的金额为 `12.50` 万元，币种摘录为 `['CNY']`。金额类型继承 `numeric_observation` 的字段。只写普通数值时，单独登记父类型即可，无需币种。
- **核实修订。** [`log`](api-reference.md#log) 显示来源已到修订 2。记录仍指向引文 `quote#1`，沿引文读到 `sample 1 True` 和更名前的原句。`verified=True` 表示引文匹配。更正记录时传原 ID、当前 `expected`、完整内容和对应的证据修订。
- **核查项目。** [`check`](api-reference.md#check) 检查存储完整性、约束、引文定位和文件漂移等。本例得到 `{"ok": True, "errors": [], "warnings": []}`。来源可信度及口径仍需结合原始材料判断。
