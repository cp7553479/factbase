# 在 Normal 中查询财务披露

日常浏览只需[启动 Normal](../README.md#启动)。需要按公司、期间和口径复查财报时，再启用本目录。项目根目录的 `.factbase/facts.sqlite` 保存节点和图，`database/financial.sqlite` 保存原文定位、观测修订和计算记录。备份时两者和原件一起保留。

## 启用空库

先完成 Normal 初始化。以下命令在新项目根目录运行，使用安装了 Factbase（包含 RDFLib 和 pySHACL）的 Python 和支持 STRICT 表的 SQLite。已有财务库时跳过建表，见[接续既有项目](#接续既有项目)。已有 Turtle 文件时把需要的声明合入现有文件，保留原有前缀和约束。

```sh
cd "$KB"
sqlite3 -bail database/financial.sqlite < database/financial.sql
cp -n database/ontology.ttl database/shapes.ttl .
```

用以下 Python 登记库说明和查询。每个查询只读项目内的财务库。

```python
from factbase_cli import Factbase

fb = Factbase(".")
fb.register("database/financial.md")
fb.register("database/views", recursive=True)
for view in ("balance", "income", "cash_flow", "narrative"):
    fb.add(view, "fin:queries", "financial")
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
from database.record import disclose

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
        db.execute("""INSERT INTO financial_observation
                      (observation_id, company_id, financial_statement_item_id, period_start, period_end,
                       scope, segment, basis, currency, normalized_unit, field, period_kind)
                      VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""", (
            key + "-24", "DEMO", key, "2024-01-01", "2024-12-31", "合并", "", "IFRS", "CNY", "元", key, "annual",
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
- 人数分期末和平均，薪酬分董事履职、全体董事、董监高及员工，逐项说明覆盖范围。净利润和税前利润用不同科目。范围不明时保留待核验状态。

## 期间与读取

按原列登记实际起止日（含首尾，YYYY-MM-DD），不要用报告封面期间替代比较列。期间含义只取观测的 `period_kind`。财年按发行人日历填写，例如六月结账公司的第一季可以是上年七月至九月。保留原表头、展示码和列序作为证据，不从日期长度或科目名推断期间。

| period_kind | 含义 |
| --- | --- |
| annual、quarter、half_year、month | 单个财年、季度、半年、月 |
| cumulative、rolling | 起点至今累计、滚动窗口 |
| custom | 原件明确界定的其他区间 |
| instant | 时点，起止相等。期初和期末分别填实际日期 |
| duration | 有起止、含义未明的区间，不能当作已确认期间 |

新观测的 `financial_statement_item_id` 和基础科目 `field` 相同。区间起日早于止日。同一主体、基础科目、起止、范围、分部、准则、币种、统一单位下，年度、全年累计和滚动可以各有一条。导入器按这些维度和 `period_kind` 找现有观测，生成新 ID 时也包含期间含义。更正沿用唯一命中的原 ID 和实际科目，先核对报表及可比口径。数据库保留实际科目以容纳存量重名，若裸科目和限定科目重复命中或期间未明，先核对原件，勿任选一条或再次新增。

```python
from database.financial import read

selection = {"company_id": "DEMO", "as_of": "2025-03-01", "field": "revenue"}
print(fb.read("income", params={**selection, "history": True})["data"])
print(read(".", **selection, period_kind="annual", period_start="2024-01-01", period_end="2024-12-31"))
```

`field` 或裸 `financial_statement_item_id` 查基础科目的全部期间，限定名如 `revenue__period_cumulative` 传给 `financial_statement_item_id` 精确查实际科目。按需指定 `statement`、`period_kind`、起止和各维度。附注用 `statement="notes"`。报表视图自行指定报表类别。

`as_of` 默认为当前 UTC 时刻。日期按 UTC 当日结束处理，披露和修订时间统一按 `YYYY-MM-DDTHH:MM:SSZ` 入库。报告披露和修订生效均不晚于截止时刻才可见，无报告的待核或待补行仅按生效时间。默认取各观测最大可见修订号，再筛 `comparability_basis_id`。`history=True` 返回全部可见修订。分页沿用相同条件及返回的 `as_of`，把 `next_offset` 传给 `offset`，为空时结束。

## 存取外部结果

项目或研究技能负责公式、选取输入、计算和核验。用 `record_calculation` 在开启外键的同一事务追加 `financial_calculation` 和 `financial_calculation_input`。每个角色固定一条披露或上游结果的 ID 和修订。以下把外部提供的结果和输入清单原样登记。

```python
from database.record import record_calculation

db = sqlite3.connect(DATABASE)
db.execute("PRAGMA foreign_keys = ON")
key = dict(company_id="DEMO", calculation_id="external", revision=1)
with db:
    record_calculation(db, **key, label="外部指标", period_kind="annual",
                       period_start="2024-01-01", period_end="2024-12-31", scope="合并", basis="IFRS",
                       formula="外部工作表!B3", formula_version=1, as_of=when, value="7.3000", unit="分",
                       status="待核验", verification="待核对外部工作表",
                       inputs=[dict(role="金额", observation_id="revenue-24", input_revision=1)])
db.close()
saved = trace(".", **key)
print(saved["result"])
for item in saved["inputs"]:
    print(read(".", company_id=item["company_id"], observation_id=item["observation_id"],
               revision=item["input_revision"], as_of=saved["result"]["as_of"]))
```

上游结果用 `input_calculation_id` 代替 `observation_id`，以该 ID 和 `input_revision` 继续 `trace`。输入按角色分页。记录公式及版本、截止时刻、单位、约数标记、口径和核验依据，缺值留空，重算追加修订。结果标识由项目分配，区分各期间和口径。

## 接续既有项目

`init --template` 只补缺失文件。先停写，保留完整备份，在副本比对合入本目录的 financial.sql、financial.py 和 record.py。按项目流程撤下旧动态计算视图及其登记和关系，避免重新注册旧文件。同步修改导入器（包括仍按十列插入的研究脚本和项目扩展），用上面的具名列写入，读回直接取 `field`、`period_kind`。确认接续后再切换项目。

下例适用于原十列观测表、披露视图选取 `o.*` 且结果表尚无期间含义列的 Normal。先合并自定义列和视图，保存观测表上自定义索引和触发器的定义，在删除旧表后、提交前按新表结构重建。

按公司和观测 ID 逐条核对历次原列、固定来源及节点映射，准备 UTF-8 的 `periods.csv`，首行 `company_id,observation_id,field,period_kind`。每条旧观测对应一行，剔除多余映射，裸科目也须确权。区间无法细分填 `duration`。同一 ID 历次含义冲突或实际科目后缀与映射不符时，先核实再迁移。保留原件和映射清单。

```python
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

schema = Path("database/financial.sql").read_text(encoding="utf-8")
start = schema.index("CREATE TABLE financial_observation (")
create = schema[start:schema.index(";", start)]
with closing(sqlite3.connect("file:database/financial.sqlite?mode=rw", uri=True)) as db, db:
    db.execute("PRAGMA foreign_keys=OFF")
    db.execute("PRAGMA legacy_alter_table=ON")
    db.execute("BEGIN IMMEDIATE")
    db.execute("CREATE TEMP TABLE mapping(company_id TEXT, observation_id TEXT, field TEXT, period_kind TEXT, PRIMARY KEY(company_id, observation_id))")
    with open("periods.csv", encoding="utf-8", newline="") as f:
        db.executemany("INSERT INTO mapping VALUES (:company_id,:observation_id,:field,:period_kind)", csv.DictReader(f))
    db.execute("ALTER TABLE financial_observation RENAME TO old_observation")
    db.execute(create)
    db.execute("""INSERT INTO financial_observation
                  (observation_id, company_id, financial_statement_item_id, period_start, period_end,
                   scope, segment, basis, currency, normalized_unit, field, period_kind)
                  SELECT o.observation_id, o.company_id, o.financial_statement_item_id, o.period_start, o.period_end,
                         o.scope, o.segment, o.basis, o.currency, o.normalized_unit, m.field, m.period_kind
                  FROM old_observation o
                  LEFT JOIN mapping m USING (company_id, observation_id)""")
    db.execute("DROP TABLE old_observation")
    db.execute("ALTER TABLE financial_calculation ADD COLUMN period_kind TEXT")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("存在失效引用")
```

缺映射或约束冲突会回滚。切换前用 `PRAGMA foreign_key_list(子表名)` 确认披露表及其他引用观测的子表仍指向 `financial_observation`，核对视图、原列、修订及输入关系。后续写连接各自启用外键。旧结果的期间含义留空。已有专表保留原样，历史记录可在旧库或升级副本用以下只读 SQL 按计算 ID 取回原值和固定输入，不能据此认定历史期间配对正确。

```sql
SELECT m.*, e.* FROM net_profit_margin m JOIN disclosure_evidence e
  ON e.company_id = m.company_id
 AND (e.observation_id, e.revision) IN ((m.profit_id, m.profit_revision), (m.revenue_id, m.revenue_revision))
WHERE m.calculation_id = :id;
```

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
