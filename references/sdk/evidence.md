# 来源、观测与核查

[SDK 运行前提与任务导航](../sdk_CN.md) · [来源与证据](../../docs/source-evidence-guide_CN.md)

要让一条观测能追到原句，先用 [`cite`](../api-reference.md#cite) 固定来源修订和引文位置，再把引文修订写入 [`observe`](../api-reference.md#observe) 的 `evidence`。原始数据留在来源端。下面用一行自造文本演示，`1.00`、`XXX`、日期和单位都没有业务含义，只写入临时库。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase evidence ") as root:
    kb = Factbase(root)
    (Path(root) / "sample.md").write_text("测试值 1.00 XXX\n", encoding="utf-8")
    source = kb.register("sample.md").entity
    quote = kb.cite(
        f"@{source.id}#{source.rev}", id="quote",
        locator={"field": "body", "line": 1, "offset": 4, "quote": "1.00"},
    ).entity
    obs = kb.observe(
        "演示值", subject="demo", metric="test", value="1.00",
        period={"type": "instant", "at": "2000-01-01"}, currency="XXX", unit="unit",
        evidence=[{"id": quote.id, "rev": quote.rev}], id="obs",
    ).entity
    print(obs.value["value"], obs.value["quality_status"], obs.evidence)

    kb.edit(source.id, "测试值", "演示值", expected=source.rev, reason="调整标签")
    print([(row["rev"], row["reason"]) for row in kb.log(source.id)])
    proof = kb.read(obs.id, rev=obs.rev, trace=True).provenance["citations"][0]
    print(proof["source"], proof["source_rev"], proof["verified"])
    print(kb.read(proof["source"], rev=proof["source_rev"]).entity.value)
    print(kb.check())
```

## 从观测回到原文

- **定位原句。** `cite` 用 `@ID#REV` 指定库内来源。行、列、页从 1 开始，`offset` 从选定文本开头按字符从 0 计。例中“测试值 ”占四个字符。传 HTTP(S) URL 只记录地址、定位和采集信息，不抓取网页，`verified` 为假。
- **保存数值。** `observe` 要求有限十进制字符串，期间用 `instant` 或 `interval`，不会换算币种或单位。例中 `.evidence` 含 `ObjectRef(id='quote', rev=1)`。修订观测时传原 ID、当前 `expected` 和完整观测内容。
- **核实修订。** [`log`](../api-reference.md#log) 返回修订列表，可查 `rev`、`actor`、`at`、`reason` 和删除标记 `deleted`。示例中来源已到修订 2，`read(..., trace=True)` 仍给出 `sample 1 True`。按这对 ID 和修订回读可见“测试值”。`verified=True` 表示引文匹配，观测的质量状态仍是 `unverified`。[`references` 和图遍历](relations.md) 无法代替这一步。
- **核查项目。** [`check`](../api-reference.md#check) 检查存储完整性、约束、引文定位和文件漂移等。本例得到 `{"ok": True, "errors": [], "warnings": []}`。分别处理错误和警告，来源可信度及口径仍需结合原始材料判断。
