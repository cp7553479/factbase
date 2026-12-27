# 在 Normal 中查询财务披露

日常浏览只需[启动 Normal](../README.md#启动)。需要按公司、期间和口径复查财报时，再启用本目录。项目根目录的 `.factbase/facts.sqlite` 保存节点和图，`database/financial.sqlite` 保存原文定位、观测修订和计算记录。备份时两者和原件一起保留。

## 启用空库

先完成 Normal 初始化。以下命令在新项目根目录运行，使用安装了 Factbase（包含 RDFLib 和 pySHACL）的 Python 和支持 STRICT 表的 SQLite。已有财务库时跳过建表。已有 Turtle 文件时把需要的声明合入现有文件，保留原有前缀和约束。

```sh
cd "$KB"
sqlite3 -bail database/financial.sqlite < database/financial.sql
cp -n database/ontology.ttl database/shapes.ttl .
```

用以下 Python 登记库说明和查询。每个查询只读项目内的财务库，净利率使用利润表的收入和净利润。

```python
from factbase_cli import Factbase

fb = Factbase(".")
fb.register("database/financial.md")
fb.register("database/views", recursive=True)
for view in ("balance", "income", "cash_flow", "narrative", "net_margin"):
    fb.add(view, "fin:queries", "financial")
fb.add("net_margin", "prov:wasDerivedFrom", "income")
```

按[实例设置](../README.md#实例设置)审阅查询和导入模块，把 `fin:View` 加入 `live_types`，重启页面服务。打开 `/library/database/views/income_statement.py`，把 `library` 换成登记名。空库显示没有数据行。页面只用登记的 `parameters`，需要固定公司或截止日时修改对应文件的参数并重新登记。历史节点不执行代码。

## 录入一份报告

正式使用时，先保存并核对法定披露原件、主体代码和全称。每个版本各建一条报告，记录网址、原件 SHA-256 和披露时刻。已登记来源时，`source_ref` 填 `factbase://ID#REV`，可从页面打开固定修订。研报、行情和自行推算的数字留在分析层。

下面的虚构例子仅在**临时空库**运行。在同一个 Python 会话中继续，模拟一份报告的收入和利润。示例用短文本代替 PDF。

```python
import sqlite3
from hashlib import sha256
from pathlib import Path

from database.financial import DATABASE, trace
from database.record import disclose, record_margin

source = Path("sample.md")
source.write_text("# 示例年报\n利润表（元）\n营业收入 100.00\n净利润 10.00\n", encoding="utf-8")
fb.register("sample.md")
db = sqlite3.connect(DATABASE)
db.execute("PRAGMA foreign_keys = ON")
when = "2025-03-01T08:00:00Z"
with db:
    db.execute("INSERT INTO company VALUES ('DEMO', '示例公司')")
    db.execute("INSERT INTO financial_report VALUES (?,?,?,?,?,?,?,?,?)", (
        "DEMO", "annual", "示例年报", "2024-01-01", "2024-12-31", when,
        source.resolve().as_uri(), sha256(source.read_bytes()).hexdigest(), "factbase://sample#1",
    ))
    for key, label, amount in [("revenue", "营业收入", "100.00"), ("net_profit", "净利润", "10.00")]:
        db.execute("INSERT INTO financial_statement_item VALUES (?, 'income', ?)", (key, label))
        db.execute("INSERT INTO financial_observation VALUES (?,?,?,?,?,?,?,?,?,?)", (
            key + "-24", "DEMO", key, "2024-01-01", "2024-12-31", "合并", "", "IFRS", "CNY", "元",
        ))
        disclose(db, company_id="DEMO", observation_id=key + "-24", revision=1,
                 report_id="annual", effective_at=when, reason="首次披露", section="示例年报",
                 table_name="利润表", locator=label + "行", quote=label + " " + amount,
                 raw_value=amount, raw_unit="元", unit_evidence="利润表表头",
                 value=amount, decimals=2, comparability_basis_id="group", status="人工", verification="人工摘录")
db.close()
```

按[表定义](financial.sql)扩展到其他年份和报表。

| 内容 | 录入规则 |
| --- | --- |
| 科目和期间 | `financial_statement_item` 每科目定义一次。资产负债表用 `balance`，起止日同为余额日。利润表用 `income`，现金流量表用 `cash_flow`，附注用 `notes`。观测起止日按表内列填写，比较期可以早于报告期。 |
| 维度 | 各公司分别编号。每期、科目、范围、分部、准则、币种、统一单位各建一条观测。分部用如 `产品/设备` 的维度和值，整体用空串。不同锚点并列时分开定义科目。 |
| 原文与精度 | 每次用 `disclose` 追加修订。保留原符号、单位、单位证据、原文小数位和引语。统一值用有限十进制字符串。PDF 填从 1 开始的物理页 `pdf_page`，印刷页另填 `printed_page`，定位写表名、行列或正文段落。 |
| 口径和更正 | 同一观测的 `revision` 按生效先后递增，保留旧行，记录原因。重述指向新报告。可比条件变更时换 `comparability_basis_id`，说明写 `comparability_basis_note`，口径登记册编号填 `k_id`。单项更正沿用相同口径代码。 |
| 核验 | 按实际覆盖填人工、待核验、机检、已互证或待补，`verification` 留核验依据或检索缺口。真零填 `"0"`，原表横杠保留在 `raw_value`，缺值填 `None`。旧数据仅有年份、值和单位时保留已知信息，未知来源留空、标待核验，用实际可确认时间生效，不按财年末倒填。 |
| 文字 | `narrative` 用独立条目标识，`quote` 逐字摘录，`note` 单放自评，`value` 留空。政策、研发、文化可用 `tag` 区分。 |

## 保留原值和计算依据

以稳定的 `company_id` 关联报告和观测。封面证券代码、交易所及适用日期随来源留存，不用代码覆盖主体 ID。报告的 `disclosed_at` 取该版本的确切公开时刻，缺时刻的原件保留在来源节点，暂不进入按时点取数的报告。修订的 `effective_at` 表示该版数据何时生效，`recorded_at` 由库在写入时记录。迁移时保留原登记时间的证据，不把迁移日当作重述日。`as_of` 按公开和生效时间回看，不复原当时的物理库。

- `evidence_ref` 固定对应证据节点的修订。`assurance` 记录原报表审计范围，与摘录核验状态分开。约数设 `approximate=1`。上下界将比较符和统一单位的界值分别写入 `comparison`、`bound_value`，`value` 留空。保留原文星号及其脚注。百万美元的 4,585 记为 `raw_value="4,585"`、`raw_unit="USD million"`、`value="4585000000"`、`normalized_unit="USD"`。
- 同一止日的季度、累计、年度和滚动期按起止日期区分。人数分期末和平均，薪酬分董事履职、全体董事、董监高及员工，逐项说明覆盖范围。净利润和税前利润用不同科目。范围不明时保留待核验状态。
- 除下文专用净利率外，研究结果写入 `financial_calculation`，与 `financial_calculation_input` 在同一事务追加。每个公式角色固定一条披露或上游计算的 ID 和修订，按输入的统一单位计算。记录公式、版本、口径、舍入和核验依据，传递约数。输入缺失时结果留空，阈值判断可将结论写入 `note`。未知计算时间留空。重算另增修订。节点和 JSON 交付引用固定键，不另维护数值。

## 取数和复算

```python
selection = {"company_id": "DEMO", "as_of": "2025-03-01"}
print(fb.read("income", params={**selection, "financial_statement_item_id": "revenue", "history": True})["data"])
print(fb.read("net_margin", params=selection)["data"])
for calculation_id in record_margin(".", **selection):
    print(trace(".", calculation_id)["rows"])
```

示例净利率为 `10.0000`%，按精确比值计算，仅在最终百分数上按半偶规则保留四位小数。仅配对同公司、期间、范围、分部、准则、可比口径、币种和单位的两条有报告的输入，各自保留核验状态。没有配对则无行，缺值或收入为零时结果为空。显式调用 `record_margin` 只保存本页有结果的计算，记录公式、公式版本、截止时刻和两条输入的 ID、修订号。以后 `trace` 按原版本联到报告和原页。

`params.as_of` 默认为当前 UTC 时刻。日期按 UTC 当日结束处理，披露和修订时间统一按 `YYYY-MM-DDTHH:MM:SSZ` 入库。查询和存证将截止时刻规范为相同格式。报告披露和修订生效都不晚于截止时刻才参与选版，再取各观测最大修订号。报表可用 `history=True` 查全部可见版本。分页沿用返回的 `as_of` 和 `next_offset`，后者作为 `offset`，为空时结束。附注可直接用 `database.financial.read(".", statement="notes")`。

## 用 SHACL 检查需要独立引用的金额

[OWL 词汇](ontology.ttl)定义共享术语，[SHACL 形状](shapes.ttl)只约束显式发布到图中的报告和金额。普通数据库行保持原位。需要独立引用或建立关系时才发布节点。用同一个项目写命令中的 `tx.write` 和 `tx.call("add", ...)` 创建节点及必需的边。所有操作成功后才校验整个事务，写入示例见 Factbase 根目录下的 `$FB_ROOT/references/sdk/vocabulary.md` 中的 “Validate a transaction”。SDK 记录中的 `fin:amount` 传十进制字符串，由核心按词汇声明投影为 `xsd:decimal`。用 `fb.triples(subject="obs1", semantic=True)` 查看类型和推导关系。

以下是供标准工具单独验证的数据图。共享词汇使用绝对前缀，项目内的相对 IRI 由核心按项目标识解析。不要把样例写进项目词汇文件。

```turtle
@prefix fin: <https://factbase.local/id/fin:> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

<issuer> a fin:Company .
<annual> a fin:Report ; fin:reportedBy <issuer> .
<obs1> a fin:Observation ; fin:amount "100.00"^^xsd:decimal ; fin:unit "CNY" ;
    fin:periodStart "2024-01-01"^^xsd:date ; fin:periodEnd "2024-12-31"^^xsd:date ;
    fin:reportedIn <annual> ; fin:locator "PDF 18，利润表，营业收入行，本期列" .
```

把上段存为临时目录的 `valid.ttl`。复制为 `invalid.ttl`，追加下段。此金额用了字符串，且缺少期间和定位。分别用 `pyshacl -s shapes.ttl valid.ttl` 和 `pyshacl -s shapes.ttl invalid.ttl` 验证，应先通过再失败。

```turtle
<obs2> a fin:Observation ; fin:amount "100.00" ; fin:unit "CNY" ; fin:reportedIn <annual> .
```

`fin:reportedIn` 声明原始来源，属于 `prov:hadPrimarySource`。计算结果指向输入用 `prov:wasDerivedFrom`，更正实体指向前身用 `prov:wasRevisionOf`。整节点引用用 `dcterms:references` 固定修订，正文提及用 `[[cite:ID]]`，两者都不自动声明派生。
