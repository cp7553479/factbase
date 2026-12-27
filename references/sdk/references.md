# 引用、来源与核查

[SDK 运行前提与任务导航](README_CN.md) · [观测类型选用指南](../modeling/observation-types.md) · [来源与引用](../../docs/source-evidence-guide_CN.md)

整节点引用用 [`write`](api-reference.md#write) 的 `dcterms_references` 写入，每条可以带批注和来源定位。写入时核对目标并固定修订。下面在临时库中用虚构的收入表演示如何沿引用读回原始金额。[`init`](api-reference.md#init) 初始化存储后，从 `FB_ROOT` 指向的 Skill 目录复制示例声明。查看定义后，用 [`register`](api-reference.md#register) 依次登记父类型和子类型。

```python
from os import environ
from pathlib import Path
from shutil import copy
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase references ") as root:
    kb = Factbase(root)
    kb.init()
    examples = Path(environ["FB_ROOT"]) / "references" / "modeling"
    types = Path(root) / "types"
    types.mkdir()
    copy(examples / "Observation.md", types)
    copy(examples / "MoneyObservation.md", types)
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
        {"value": fields}, id="income", rdfs_label="营业收入", rdf_type="money_observation",
        dcterms_references=[{"id": source.id, "locator": {"field": "body", "line": 1, "offset": 0, "quote": line}}],
    ).entity
    print(income.value["value"], income.value["unit"], income.dcterms_references[0].rev)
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
- **保留或替换。** 重写记录时省略 `dcterms_references` 会沿用已存的引用，传 `dcterms_references=[]` 才清空。整节点引用随修订保存，改写不会改动旧修订。
- **定位原句。** 读回的金额为 `12.50` 万元，币种摘录为 `['CNY']`。金额类型继承 `numeric_observation` 的字段。只写普通数值时，单独登记父类型即可，无需币种。
- **核实修订。** [`log`](api-reference.md#log) 显示来源已到修订 2。引用仍指向 `sample 1`，沿固定的修订读到更名前的原句。来源可信度及口径仍需结合原始材料判断。
- **查反向引用。** [`references`](api-reference.md#references) 默认列出节点引用的目标，`direction="in"` 列出引用它的节点。两项都分页返回 `items` 和 `next_offset`，传 `rev` 时按所选视图解析。
- **核查项目。** [`check`](api-reference.md#check) 检查存储完整性、约束、引用和文件漂移等。本例得到 `{"ok": True, "errors": [], "warnings": []}`。

## 正文提及

Markdown 正文里的 `[[cite:ID]]` 是提及，由 [`cite`](api-reference.md#cite) 按所选视图列出目标，不固定修订，也不会进入 `references`。两者各自存取，见[关系与引用](relations.md)。

## 迁移旧版项目

关闭所有写入进程。结构 8 或 9 的项目使用[安装](../../README_CN.md#安装)时建好的环境迁到原目录之外尚不存在的目录。

```sh
"$PYTHON" "$FB_ROOT/scripts/migrate_references.py" "$PROJECT" "$DESTINATION"
"$FB_ROOT/bin/factbase" --project "$DESTINATION" check
```

脚本复制整个项目，在副本中转换声明、Markdown 文件头、Python 实体元数据和每个修订的键，重建三元组 IRI 与索引。保留原 ID、修订号、序列、时间、操作者、正文、引用定位和快照。输出原修订数、补建的元类数、引用数和三元组数。自定义页面和外部调用者需改用[标准字段](vocabulary.md)。若项目使用向量，按[索引指南](../retrieval/retrieval-projections.md)重新生成。

### 处理旧谓词

旧谓词的 `range` 为 `decimal` 或 `text` 时，脚本将其转为 `owl:DatatypeProperty`，值域分别为 `xsd:decimal` 和 `xsd:string`。其他类型 ID 保留为对象属性的值域，未指定值域的谓词转为 `owl:ObjectProperty`。用 `schema --json` 的 `ontology` 查看节点和 `ontology.ttl` 的声明。`find` 仅检索已登记或写入的节点。

如果当前标量声明含 `unit`、`min`、`max`，或仍有 `s`、`p` 指向标量谓词的独立记录，脚本会列出相关 ID 并删除未完成的目标目录。要保留观测身份、出处和限定条件，请在原项目的独立副本中处理。

1. 用旧版 SDK 修订相关记录，保留 ID、引用和修订历史。把值放到以谓词 ID 命名的字段，单位放在同一观测节点的独立属性，主体用显式关系连接。原有对象边若使用了标量谓词，先给关系选择独立的对象属性。
2. 在项目根目录的 `ontology.ttl` 声明单位属性及其数据类型。在 `shapes.ttl` 中用 `sh:targetClass` 选择观测类，按 `sh:path` 分别约束数值和单位。用 `sh:datatype`、`sh:minInclusive` 和 `sh:maxInclusive` 指定数据类型和原上下限。用 `sh:hasValue` 配合 `sh:maxCount 1` 要求唯一指定单位。必填值用 `sh:minCount 1`。需要限制关系端点时使用 `sh:class`，定义域和值域只提供推断依据。见[形状示例](vocabulary.md#validate-a-transaction)。
3. 在副本中修订旧声明，移除已由形状接管的限定字段，再迁移到新目录。执行 `check`，用合规值、错误单位和越界值验证写入结果。原库继续保留。
