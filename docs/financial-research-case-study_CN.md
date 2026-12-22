# 将 Anthropic 作为私有公司研究：证据优先的案例

这是一份研究工作笔记，不是估值结论，也不是对 Anthropic 未公开账目的断言。公开记录包含产品发布、伙伴公告、安全材料和融资报道，但私有公司不会像上市公司一样提供统一的标准化财务报表。本案例因此把过程纪律放在结论之前：每条观察都有分类，每条关系都有证据路径，每个未知都保持未知。

## 研究问题与范围

起点不是“Anthropic 值多少钱”，而是一组可检验的问题：

- 有日期的一手资料对产品、模型、分发、治理和安全说了什么？
- 哪些云、芯片、分发和企业关系被明确记录？
- 不把新闻标题写成公司账目的前提下，资本形成和基础设施获取能说到什么程度？
- 所收集的公开记录没有披露哪些商业与财务变量？
- 哪些投资假设来自证据，什么新证据会推翻它们？

先记录研究笔记、范围、收集日期和排除项。它们不是 Anthropic 的事实。一个足够的小本体包括 `Company`、`Product`、`Model`、`Partner`、`FundingEvent`、`Observation`、`Source`、`Claim`、`Risk` 和 `Market`。只有在对象有稳定身份、且确实参与论证时才创建它。

## 1. 先建来源台账，再建事实库

从 Anthropic 新闻稿和产品文档、模型与 system card、伙伴公告、相关伙伴申报、公开记录和谨慎归属的报道中，收集允许保存的副本或研究笔记。记录发布日期、访问日期、作者、来源类型、版本和使用的准确段落。URL 是指针，不是验证；`cite` 记录出处，但不会抓取或核验网页。

```sh
FACTBASE=/path/to/factbase
FB="$FACTBASE/bin/factbase"
PYTHON="$FACTBASE/.venv/bin/python"
export PYTHON
mkdir -p /tmp/anthropic-research && cd /tmp/anthropic-research
$FB init
$FB schema --json
$FB put --help
$FB observe --help
$FB relate --help
$FB cite --help
```

确认文件类型后再登记：

```sh
$FB resource sources/anthropic-newsroom.html
$FB resource sources/claude-product-docs.md
$FB sync --directory sources
$FB import-text sources/research-notes.txt
$FB tree sources --depth 2
$FB glob '**/*.md' --limit 50
```

`resource` 登记路径，`sync` 扫描支持的本地文件，`import-text` 导入 UTF-8 文本；这些操作都不表示句子已经为真。台账中保持四种标签：

1. **官方披露**——Anthropic 或伙伴关于自身行动的表述。
2. **外部报道**——来自独立报道或公开记录、带日期和出处的表述。
3. **研究推断**——前提和推理规则明确的结论。
4. **在本记录中未披露**——资料集合的边界，绝不是零值或占位值。

“在本次收集的公开资料中没有找到”是研究状态，不是数字不存在的证据。

## 2. 拆分事实

不要把一篇新闻稿变成一条过大的公司事实。拆成可以分别支持的断言：公告日期、点名的模型、可用性、对手方、使用场景、政策表述和商业条款。事件、金额和估算应是不同对象。

```sh
$FB put anthropic company '{"legal_name":"Anthropic PBC","status":"private"}' --id anthropic
$FB put claude product '{"owner":"anthropic","description":"Anthropic Claude product family"}' --id claude
$FB put aws partner '{"relationship":"cloud and distribution relationship"}' --id partner-aws
$FB put anthropic-amazon-event funding_event '{"announced_date":"2023-09-25","status":"reported event"}' --id anthropic-amazon-event
```

只有当来源给出准确的十进制数、币种、期间、报告主体和范围时，才把“报道金额”写成 observation。`observe` 用来记录测量值，不用来表示“未知”：

```sh
$FB observe 'Reported commitment' anthropic reported_commitment 123.45 '{"type":"instant","date":"2023-09-25"}' USD million --quality-status reported
```

上面的数字是刻意使用的示例，不能复制进 Anthropic 数据集。真实记录只能替换为来源支持的准确数值，并在证据中保留原文。命令不会隐式进行币种或单位换算。

## 3. 公司研究模板

每个公司页面都用相同模板，但叙述中不以猜测填空：

- 身份、法律形式、公开使命、管理层和总部；
- 产品与模型家族，分开记录发布日期和能力断言；
- 分发：直接产品、API、云渠道和具名企业安排；
- 伙伴：对手方、关系谓词、日期、发布方和来源类别；
- 市场：客户问题、替代方案、竞争者、采用信号和监管；
- 资本与基础设施：事件、对手方、已表述承诺和准确措辞；
- 财务边界：指标、报告主体、期间、会计定义和缺失字段；
- 治理与安全：政策、评测、事件、控制、批评和日期；
- 假设：前提、相反证据和能够改变判断的测试。

模板是研究工具，不是把收入、利润率、估值、客户集中度、所有权或每 token 成本填成事实的许可。

## 4. 事实、关系和证据必须连在一起

选定段落后，写最小事实并附上证据。当前 CLI 的参数形式是 `relate <id> <type> <source> <target>`；`link` 使用 `link <source> <target> <relation>`。关系本身不是证明。

```sh
$FB put claude-3 model_release '{"company":"anthropic","announced_date":"2024-03-04","claim":"model family announced"}' --id claude-3
$FB cite 'https://www.anthropic.com/news/claude-3-family' --id src-claude-3 --locator '{"quote":"exact source passage","line":1}'
$FB relate rel-anthropic-claude develops anthropic claude-3
$FB relate rel-claude-source supported-by claude-3 src-claude-3
$FB link anthropic partner-aws works-with
```

如果来源只说 Amazon 与 Anthropic 宣布了关系，就只保存这条有边界的边。没有额外资料，不得扩展为排他性、全部算力、客户数量、经济条件或所有权。

财务资料分层保存：`funding-event-2023` 是公告事件和来源措辞；`investor-amazon` 是对手方；`reported-amount` 只有金额准确且范围清楚时才建立；`capital-intensity-hypothesis` 是连接基础设施和开发前提的研究推断。最后一项不属于直接观察层。

## 5. 检索与复核

先找候选，再深入读取选定对象：

```sh
$FB search Anthropic --limit 20
$FB discover compute --view summary --limit 20 --budget 500 --json
$FB find --kind observation --where '{"company":"anthropic"}' --limit 50
$FB read anthropic --json
$FB read '@claude-3#1' --field body --line 1 --count 20
$FB path anthropic partner-aws --depth 3 --budget 100
$FB trace claude-3 --direction out --relation supported-by
```

在声称结果完整之前检查 `total`、`truncated`、`next_offset`、`missing` 和 `unindexed`。配置了 semantic search 时，它只能召回候选，不是证据。`connector-query` 是有边界的只读查询；`reason --json` 计算有边界的逻辑蕴含，不会替研究者解决冲突来源。

## 6. 商业模式：沿证据链写

商业部分按以下顺序展开：

1. **产品**：Anthropic 在什么日期、什么版本中对模型或产品作了什么表述。
2. **分发**：由谁点名了哪些渠道和伙伴。
3. **客户问题**：资料实际描述了哪些使用场景。
4. **竞争**：比较有文档支持的能力、价格或分发，不编造份额。
5. **经济性**：只记录公开价格或条款；标价不是毛利。
6. **持久性**：能力、信任、分发、转换成本或基础设施获取是否重要，并列出前提和反证。

这样可以让读者从研究过程理解商业模式，而不是接受宣传式结论。伙伴关系边可能说明一个可用渠道，但不证明排他或盈利。相互矛盾的报道保留为带日期的独立断言，除非另写结论并说明调和规则。

## 7. 算力与资本：受约束的证据问题

基础设施对商业问题很重要，但公开资料通常不给出完整成本账。只跟踪具名云或芯片伙伴、公告承诺、作出表述的一方、模型和产品规模信号，以及带单位和期间的公开价格或容量。外部估算必须标为估算，不能并入公司账目。

不要从参数量、token 猜测、新闻标题或行业曲线推导算力成本；不要把战略承诺写成 Anthropic 已确认的资本开支。较稳妥的结论可能是：基础设施获取似乎具有战略重要性，而成本负担仍是未验证假设；同时列出验证所需的缺失披露。

## 8. 财务披露边界

维护三本账：

- **直接披露**：来源支持的准确金额、期间、币种、定义和报告主体；
- **外部报道**：有出处的融资或商业表述，不能自动视为经审计账目；
- **研究判断**：资本密度、可能的经营杠杆、稀释、治理或估值情景，每项列出前提和不确定性。

除非范围一致且计算透明、可复现，否则不能把不同公告相加成“累计融资”。不能从使用量、价格页、伙伴规模或客户公告推导收入；不能从沉默推导利润、自由现金流、估值、持股比例、客户集中度或算力成本。

FEL 可以从已有且兼容的 observation 计算，但不会验证输入，也不会换算单位：

```sh
$FB derive-observation 'Gross margin scenario' '@reported_revenue - @reported_cost' --unit USD --currency USD
$FB eval '@reported_revenue - @reported_cost'
$FB read gross-margin-scenario --trace
```

只有在两个输入都存在且有来源支持时，这些命令才适用。输出是情景，不是 Anthropic 披露的财务结果。

## 9. 治理、风险与投资假设

把政策、评测、system card、事件、组织变化和批评作为带日期的对象。可建立的风险对象包括误用、基础设施集中、供应链依赖、监管、安全治理执行、信息不对称和伙伴依赖。政策承诺不是已经实现安全的证明；单一事件也不能泛化为所有产品。

```sh
$FB put compute-dependence risk '{"statement":"External infrastructure dependence may constrain scale or economics","status":"hypothesis"}' --id risk-compute-dependence
$FB relate rel-partner-risk contributes-to partner-aws risk-compute-dependence
$FB put infrastructure-hypothesis claim '{"statement":"Infrastructure access is strategically material","status":"research inference"}' --id hypothesis-infrastructure
$FB relate rel-risk-hypothesis tests risk-compute-dependence hypothesis-infrastructure
```

边只展示推理路径，不认证结论。可检验的假设例如：分发伙伴可能降低获客摩擦；基础设施承诺可能增加容量，也可能提高依赖；安全可信度可能影响企业采用；单凭模型能力不能证明持久回报。对每个假设都写明什么会加强、削弱或推翻它。

## 10. 修订与证据读回

来源被更正、模型被替代或报道澄清早期表述时，研究会改变。编辑前先读当前修订：

```sh
$FB history claude-3
$FB read claude-3 --json
$FB update claude-3 1 '{"description":"corrected description"}' --reason correction
$FB diff claude-3 1 2
$FB snapshot before-q2-update
$FB read claude-3 --as-of before-q2-update
$FB check
```

每个重要结论都做证据读回：来源、定位符、事实或边、修订号、有效时间和分类。证据冲突时保留两个断言，并说明调和规则，不要抹掉历史。

## 11. 最终研究备忘录

成稿分为**观察到的事实**、**外部报道**、**推断**、**未公开**、**投资假设**和**下一步验证**。读者应能从判断走到前提，从前提走到原子事实，再从事实走到准确来源段落。私有公司的边界应贯穿全文：缺失数字保持缺失，不确定性成为待验证问题，而不是被制造成数字。

本流程以当前本地 CLI 为准：版本化实体与文件、引用、有边界的图遍历、FEL、快照、完整性检查、可选向量召回、只读连接器和有边界的 RDF/RDFS/OWL 风格推理。它不假设 hosted 服务、静默刷新网页、自动单位换算、完整 OWL-DL/SHACL 验证或自动冲突解决。
