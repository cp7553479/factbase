# Factbase 核心语义契约

本文件定义 Factbase 的最小、可验收语义。它约束核心数据层，不要求每个项目采用完整本体，也不把可选来源、评审或 UI 变成写入门槛。

## Connector 扩展边界

Store 继续由内置 SQLite 提供修订、事务和读回校验；Connector 是只读外部数据边界。Connector 通过 manifest 描述能力与预算，必须提供受预算约束的 schema 描述和查询投影，不得把查询结果自动写成事实。SQLite connector 使用本地只读连接，`connector-describe` 默认只返回表名和列元数据，`connector-query` 仅接受单条 SELECT 并按 `budget` 返回有限行；PostgreSQL 等实现可作为插件加入 registry，不引入网络依赖或 NL-to-SQL。

## 定位与分层

Factbase 是 local-first、headless 的研究事实层：人保留原始材料，Agent 操作稳定对象、关系、证据和可复算派生结果。依赖方向自上而下，业务语义只在核心/Application Service 实现一次：

1. **核心领域与 Application Service**：`Entity`、`Relation`、`Revision`、`Content/Representation`、FEL、规则/本体约束和事务读回；`Project`/`dispatch` 是统一应用服务入口。
2. **适配器**：CLI（`cli.py`）和 Python SDK 复用 Application Service；未来 HTTP API、Web projection 和 MCP 只能转换输入/输出、鉴权上下文和错误，不能复制领域逻辑或绕过事务。
3. **Store**：SQLite revision store、快照、文件登记、原子替换和索引；它持久化领域对象，不拥有 CLI/API 语义。
4. **Entity/Relation**：稳定资源身份、字段/正文、端点、证据和修订；Relation 是领域对象，不是图数据库旁路。
5. **Ontology/RDF/OWL adapter**：类型、谓词、domain/range 和 Turtle 映射适配器；只提供有限互操作，不声称完整 OWL 推理、SHACL 验证或 SPARQL 引擎。
6. **Vector candidate index**：可选的 `semantic-search` 候选召回层；只返回候选并受预算约束，不能成为事实、修订来源或替代精确 `search`。
7. **Connector**：Keep Data In Place 的只读外部适配器，按 manifest/budget 返回 bounded projection，不自动写事实。
8. **OKF providers**：`okf.py` 的 Markdown/Python provider 负责安全元数据扫描和表示读写；AST 扫描不执行 Python，普通 helper 不进入实体索引。

每层只拥有自己的职责：适配器不重复业务规则，Store 不解释领域语义，索引/Connector 不写入事实，provider 不定义身份或版本。

### 架构复核结论

- **依赖与职责**：`Project`/`dispatch` 是唯一 Application Service；CLI、SDK、未来 API/MCP 只做适配。Entity/Relation、Ontology adapter、Connector 和 OKF provider 没有独立写入路径。
- **精确与向量分离**：默认初始化只创建 SQLite revision store；`SQLiteVectorIndex` 仅在显式使用 `semantic-search` 且有 embedding provider 时参与，不能改变 `search`、写入或启动的默认路径。
- **返回与预算**：列表/搜索保持摘要优先，缺失字段省略，长正文和附件通过 `read`/`fetch` 深读；`limit`、`depth`、`budget`、`next_offset` 和 `truncated` 是适配器共同的边界。精确检索与向量候选召回不互相冒充。
- **生命周期与防御**：SQLite 连接由 Store 的事务边界管理并及时关闭；错误在原因最近的层报告。没有为权限、联网、完整 OWL 推理或通用 CMS 增加无业务依据的防御层。
- **命名与扩展**：通用概念使用 Resource/Entity/Relation/Representation/Revision/Connector/Provider；OKF 的 `.md`/`.py` provider 保留原始表示和历史，不把 helper.py 当实体。验收检查位于 `tests/fixtures`、`tests/docs` 和 `fb-cli/tests/test_architecture_contract.py`，不进入产品核心。

- **Headless core**：CLI/SDK、SQLite 修订库、文件表示、关系图、公式与校验；无 UI、无服务依赖也能工作。
- **API service（后续可选层）**：以受限 HTTP/API 暴露 core 的读取、检索和写入语义。API 必须保留资源权限边界、稳定引用、乐观并发、渐进式披露和错误诊断，不能绕过事务直接改库。
- **Web projection（后续可选层）**：CMS/网页展示、表单和视图，只是 API/core 的投影。它可以支持类似 WordPress 的内容管理体验，但不拥有独立事实、版本或权限语义。

Factbase 不等于 WordPress：WordPress 以网站、主题、插件和编辑工作流为中心；Factbase 以可追溯知识对象、修订和 Agent 可组合 API 为中心。可以提供一键部署的服务端 API 或可选网页投影，但本批不实现完整 CMS、用户系统、托管、同步或协作平台。

## 核心术语

### Resource、Entity 与 Representation

- **Resource** 是可被稳定引用的对象（实体、关系、文件资源或未来的集合/视图）。Resource 有稳定 `id`，可在不同表示之间保持身份。
- **Entity** 是带类型、字段/正文、关系和修订历史的知识资源。Entity 不是文件的同义词。
- **Representation** 是资源的载体或编码，例如 Markdown、结构化 record、PDF、图片或注册的 codec。表示可替换或并存；原始文件字节有独立 `sha256`，不代替实体内容身份。
- **Content hash** 只描述规范化知识内容；**file hash** 只描述某个文件的原始字节。路径、格式化和修订元数据不得混入内容哈希语义。

OKF bundles may contain Markdown and Python representations in one directory. Markdown becomes an entity only with YAML `type`; Python is indexed only from a literal `FACTBASE_ENTITY`/`ENTITY` metadata declaration, while helper modules remain ordinary files. Metadata scanning never executes Python. Agent-facing resource references use `factbase://ID#REV`; local file URLs are an implementation detail and are not exposed as resource identity.

### Assertion、Observation 与 Derived

- **Assertion** 是项目声称的关系、字段值或定义；可以来自人工记录，也可以附带证据，但无来源的定义/推导仍合法。
- **Observation** 是带主体、指标/值、单位、期间或有效时间的观测。金融 profile 将补充实体范围、币种、口径、精度、采集时间和质量状态；本批只定义术语占位，不实现完整金融模型。
- **Derived** 是由明确输入、公式和修订依赖计算得到的结果。派生结果必须可重算、可 trace，不能伪装成原始观测。
- **Dynamic knowledge** 是随有效期、采集时间或新修订变化的知识。读取必须区分当前状态、固定 revision 和 `as-of` 快照；系统不得静默覆盖历史或自动裁决冲突。

### Revision、Provenance 与 Audit

- **Revision** 是一次追加式不可变修订。更新使用 `expected` 做乐观并发检查；删除是墓碑，恢复生成新修订；关系端点和证据可固定到 revision。
- **Provenance** 描述知识的来源、采集记录和定位（例如文件路径、页码、行号、偏移、引文或 URL 登记）。它帮助复核，不证明外部世界真实性；来源和证据默认可选。
- **Audit** 是系统对事务、约束、哈希、读回和引用定位的可验证记录。Audit 不等于金融监管审计，也不强制每个对象经过人工评审。

## IRI、命名空间与标准边界

稳定 `id`/`ref` 是 core 的本地引用。未来互操作 profile 可以将资源映射到 IRI，并声明项目 namespace；在未定义 namespace 前，不把本地 ID 猜作全球 IRI。

`factbase://` is the stable local resource URI for entities and relations; it resolves to the current Markdown or explicitly declared Python representation without changing revision semantics.

- RDF：Entity/Relation 可映射为资源和三元组，Representation/Provenance 可保留为附加资源。
- RDFS/OWL：`type`、字段和关系谓词可映射为类、属性及有限的层级声明。
- SHACL：类型/谓词的 domain、range 和字段约束可导出为 shapes；当前 core 不是完整 SHACL validator。
- PROV-O：来源、采集事件和派生依赖可映射为实体、活动和代理；当前 core 不声称是 PROV runtime。
- SPARQL：`search`、`find`、`query` 提供受限查找能力；当前 core 不是 SPARQL parser、endpoint 或推理引擎。

The semantic layer remains part of the knowledge base rather than a file-indexing veneer: resources, entities, relations, types and properties have RDF-style mappings; finite RDFS/OWL class, property and predicate declarations are retained; domain/range constraints can participate in `check`; SHACL shapes and SPARQL are export/restricted-query boundaries, and dedicated RDF/OWL/SHACL/SPARQL tools may be connected for full processing.

标准兼容的验收要求是：明确导出映射、namespace、损失项和不支持项；不要以“可映射”宣传为完整标准实现。完整 RDF/SPARQL/OWL/SHACL 能力应委托 Apache Jena 等专用工具。

## 渐进式披露与 API 约束

检索默认只返回存在的 `name`、`summary`、`id`、`type`、`ref` 和必要定位/诊断字段，不复制长正文、附件或隐式公式结果。选定资源后再 `read`，按字段、行/页和 `fetch` 分段读取。API service 和 Web projection 必须继承这一默认，不能因 UI 或自然语言接口绕过披露边界。

所有写入走统一事务并返回读回结果；冲突、缺失、未索引、截断和外部来源未验证必须显式报告。服务层未来应在资源级施加身份认证/授权，但本地 core 不凭空引入远程权限模型。

## 金融 profile 术语占位

后续金融最小纵切应围绕 `Observation`、`Metric`、`Subject`、`Period`、`Currency`、`Unit`、`AccountingBasis`、`PrecisionPolicy`、`AsOf`、`SourceRevision` 和 `QualityStatus` 建模。验收至少要求：金额使用 Decimal；币种、单位、期间/时区和实体范围明确；精度/舍入策略可复现；来源修订可固定；缺失、冲突、过期和未经验证的值不被静默当作事实；派生指标能够 trace 到输入和来源。

本 profile 不包含行情供应、主数据治理、自动汇率换算、监管认证或自动事实裁决。

## 验收矩阵

| 契约 | 最小验收 | 当前状态 |
|---|---|---|
| Resource/Entity/Representation | 稳定 `id`；结构化与文件表示可区分；两类 hash 不混用 | 已有，需补文档样例 |
| Assertion/Observation/Derived | 原始断言与公式派生可区分；派生可 trace | 部分已有，金融 profile 待实现 |
| Revision/Dynamic | append-only、expected conflict、固定 rev、snapshot/as-of 可复读 | 已有 |
| Provenance/Audit | 可选证据、内部 quote/offset 校验、事务读回核对 | 已有，外部快照待实现 |
| Progressive disclosure | 搜索摘要不含长正文；read/fetch 深读；分页诊断 | 已有 |
| IRI/standards | namespace、导出格式、损失项和不支持项明确 | Turtle 导出已实现；完整标准引擎仍不在范围 |
| API/CMS layers | core 无 UI；服务层不绕过 core；网页只是投影 | 仅契约，待后续实现 |
| Financial accuracy | Decimal、单位/期间/币种/口径/精度/来源修订可验收 | Batch B 已实现；`Project.observe`/`derive-observation` 与 `finance.observation` 已落地，并由 `fb-cli/tests/test_batch_b_observation.py` 的财报风格 fixture、边界、证据、历史和摘要检索回归覆盖 |
| Multimodal | 原件 hash、representation/codec、locator、派生链 | Batch C 已实现并有 `fb-cli/tests/test_batch_c_representation.py` 覆盖 |
| Dynamic time | `valid_time`（事实发生时间）与 `observed`/`collected`/`fetched`（观测、采集、抓取时间）分开；`as_of` 只选历史快照；状态与替代关系显式 | Batch D 最小实现；动态读取仍离线且不自动刷新 |

## 分批建设入口

1. **Batch A（本文）**：稳定术语、边界和验收矩阵；不扩展完整金融模型或 CMS。
2. **Batch B**：用真实财报/估值样例实现金融 Observation 最小纵切和质量诊断。
3. **Batch C**：统一多模态 Representation/locator/派生链，并可接外部索引，不实现 ANN。
4. **Batch D**：明确 valid/as-of、采集时间、supersession 和动态重算诊断，不做自动冲突裁决。
5. **Batch E**：实现明确的 RDF/JSON-LD/Turtle export profile、namespace、SHACL shapes 和受限查询文档，委托专用标准引擎完成完整推理。
6. **Batch F**：在 core 语义稳定后提供 API service 与可选 web projection；权限、资源范围、渐进披露和 revision conflict 必须复用 core。

## 后续批次语义验收清单

### Batch B：金融 Observation 最小纵切（本批边界）

范围内是基于现有 Entity/Content/Project 事务的 `observe` 与 `derive-observation`：Observation 必须有 subject、metric、Decimal 字符串 value、明确 period、三字母 currency 和非空 unit；accounting_basis、precision_policy、as_of、source_revision、evidence 和 quality_status 可选（默认 quality_status 为 `unverified`）。缺失必填或非法精度/期间/币种在写入边界拒绝；可选字段缺失不伪造默认事实；不做汇率、单位或期间自动换算，冲突状态必须显式标为 `conflicted`。列表仍只返回摘要，`read`/`trace` 深读修订与证据；派生值保存为 `DerivedObservation` 和 FEL expression，不伪装成原始值。

范围外是行情供应、完整本体/OWL/SHACL/SPARQL、监管认证、自动冲突裁决、CMS 和时序数据库。兼容性要求是复用原有 `put`/`read`/`search`/`eval`、SQLite revision/readback、Decimal 字符串约定和 Markdown 工作流；标准仅保留现有 RDF/PROV 可映射声明。预算默认离线、单对象、FEL 原有数值/深度限制，不读取长正文、不联网、不无限重算。

每个批次在报告中逐条填写“通过/不适用/失败”，并附测试命令、测试文件或人工检查记录；不能只用“测试通过”替代语义验收。

1. **需求语义**：列出每个输入、输出和行为的必填、可选、缺失字段；证明必填缺失在最接近的边界被拒绝，可选缺失不会被伪造默认值，未要求字段不会悄然改变语义。测试：完整、缺必填、缺可选、额外字段各一例，并核对错误位置和结果 JSON。
2. **默认值**：能安全且无歧义地默认时优先默认；默认会改变事实、单位、时间、权限或来源含义时必须明确报错或要求显式输入。测试：默认路径、显式等价路径、危险默认负例；人工检查没有为“防御”增加无业务依据的必填门槛。
3. **渐进式披露**：列表/search/API 默认只返回摘要和定位，不带长正文、附件或隐式扩展结果；深读才取得正文，且分页/截断可继续。测试：长正文、附件、多结果和 `next_offset` 样例，检查响应字段、大小和 `truncated`。
4. **标准声明**：逐项区分“已实现、可映射、计划导出、明确不支持”；兼容声明不得冒充完整 RDF/OWL/SHACL/SPARQL 引擎。测试：文档与 `schema`/实际 CLI 对照；若有导出，运行 round-trip 和损失报告；人工检查没有“支持标准”而无范围限定的措辞。
5. **事实分类**：原始 Assertion/Observation、Derived 公式结果、Dynamic 当前/as-of 结果、缓存/索引结果必须可区分，并标注来源、修订或计算状态；缓存不能冒充事实。测试：同一对象的原始读取、派生 trace、历史读取、缓存失效/重建各一例。
6. **兼容性优先**：不为架构纯洁性破坏现有 CLI/API、文件、ID、修订、返回字段或 Markdown 工作流；行为变化必须有迁移说明和回归测试。测试：完整现有测试套、旧样例/golden fixture、旧命令的 help/JSON 合约对照。

### Batch D：动态知识与时间语义

Observation 可选 `valid_time`（`{type: instant, at}` 或 `{type: interval, start, end}`）以及独立的 `observed`、`collected`、`fetched` ISO 时间戳。时间缺失保持缺失，不用写入时间伪造事实；`as_of` 仍是 revision/snapshot 读取边界，不等同于 valid time。`state` 可明确标为 `dynamic`、`cached`、`stale` 或 `failed`，`superseded_by` 与 `dependencies` 仅登记关系，不自动裁决冲突或隐式重算。读取默认离线、固定 revision；刷新、provider、调度、循环依赖解析和无限预算均不在 core 范围内。搜索只返回摘要，不触发动态读取。
7. **错误邻近与可行动性**：错误在最接近原因的层产生，指出对象/字段/修订/定位和修复动作；不静默吞错、不猜测修复。测试：非法类型、冲突 revision、越界 locator、单位不兼容、预算耗尽等负例，检查稳定错误类别和建议动作。
8. **预算边界**：声明性能、上下文、网络和计算预算；默认不联网、不读取不必要正文、不无限遍历或无限重算。测试：limit/depth/budget/分页/超大正文/离线运行/网络失败；检查 `truncated`、`missing`、`unindexed` 和耗时/响应大小指标。
9. **实现一致性**：代码 schema、README/SKILL/SDK、示例和测试必须描述同一行为；禁止只改文档或只改实现而遗漏另一侧。测试：schema/help 快照、示例实际执行、文档命令 smoke test、全套 pytest/ruff/diff check。
10. **交付闭环**：报告列出改动文件、实际命令及结果、未验证项、兼容性影响和下一批边界；外部状态写入后读回核对。人工检查：工作区只含本批范围，commit 前审阅 diff，不推送半成品。

### Batch E worker spec 与验收证据

### Batch F：Ontology View 与 Agent schema discovery

- **范围内语义**：`discover`、`view-schema` 和 `view-query` 是 local-first/headless 的只读投影；候选只来自当前快照，视图不复制事实、不创建 revision。内置 `summary`、`entity`、`relation` 视图声明字段与关系 allowlist，并复用现有 `search`/`find`/`query` 的渐进披露。
- **范围外**：Connector 联邦查询、Action/Permission、CMS、联网刷新和完整 OWL/RDFS 推理均不实现。
- **输入字段**：`view`、`phrase`/`where`、`kind` 可选；`offset`、`limit`、`depth`、`budget` 有安全上限。未知 view、非法分页、超出 depth 或耗尽预算在读取边界报可行动错误；缺失短摘要保持缺失，不伪造正文或附件。
- **输出契约**：返回 `items`、`total`、`offset`、`truncated`、`next_offset`、`budget`、`schema`；项目默认只含 `name`、可选 `summary`、`id`、`type`、`ref`，relation view 额外按 allowlist 提供 `source`/`target`。不带长正文、附件或动态结果。
- **兼容性与预算**：不改变既有 `search`/`read`/`query`、ID、文件、Markdown 或 revision 语义；读取离线、单快照、最多 `budget` 个候选，`depth` 不得超过视图声明，分页可用 `next_offset` 继续。
- **验收证据：通过**。`fb-cli/tests/test_batch_f_views.py` 覆盖 discover、schema、query、三种 allowlist、分页、depth/budget、未知 view、长正文不泄漏及 search/read 兼容；CLI smoke 分别运行 `discover --json`、`view-schema --json`、`view-query --json`。完整 pytest、ruff check、ruff format --check 与 `git diff --check` 是交付检查。
- **后续边界**：Factbase 保持 Keep Data In Place 的轻量 local-first 存储；未来 connector 可在 sandbox 中声明式读取外部权威数据，不复制全量数据。View 可扩展为项目定义的只读投影，但必须继续遵守字段/关系 allowlist、渐进披露和预算。来源/证据可用普通关系组合，revision 是事实的第四维；revision 上的 comment/审批是可选注解，不改变原始事实语义；search/read/write/fetch/query/infer/connector/action 未来可接 no-op policy/auth hooks，但本批不实现权限。
- **参考实现边界**：NVIDIA/auto-ontology 的定位是部署型企业语义目录与 NL-to-SQL 服务栈（hosted API、数据库/vector store、RBAC、Vault、SQL connectors、agent graph 和 MCP）；Factbase 仅吸收其 connector/Keep Data In Place、可定制 view 与 schema discovery 设计启发，不复制该 hosted stack，也不声称具备其 SQL 构造、验证执行或权限能力。Factbase 的 connector 必须保持外部权威数据原地读取，View 仍是本地只读上下文投影。

- **输入**：当前快照、显式 namespace（可选，默认本地示例 namespace）、`include_body`（可选，默认 false）。缺失 namespace 使用文档化安全默认；正文缺失不报错且不伪造内容。
- **输出**：`turtle`、`namespace`、`triple_count`、`losses`。资源/实体/关系/类型/字段/Observation 的稳定 ID、revision 和可表达的 Decimal/日期字符串保留；无法映射字段进入损失报告。默认渐进式披露，不读取/输出长正文和附件。
- **兼容性与标准边界**：新增只读 `rdf-export`，不改变既有写入、ID、修订、Markdown 或搜索契约。实现的是可复读 Turtle profile；不实现 JSON-LD parser、完整 RDF/OWL 推理、SHACL 验证、PROV runtime 或 SPARQL endpoint，外部 Jena/RDFLib/pySHACL 负责这些能力。
- **预算**：离线、单快照、线性遍历当前对象；不联网、不读取附件、不递归深读。`include_body` 必须显式开启，损失逐字段报告而非静默丢弃。
- **证据**：CLI smoke `PYTHON=.venv/bin/python bin/factbase --project /tmp/fb-e rdf-export --json` 返回合法 JSON、namespace、triple_count 与 losses；`ruff check`/format/diff check 及完整 pytest 为交付检查。负例/round-trip 需由外部 Turtle 工具验证；本 profile 不声称内部具备 parser。

### Worker spec 模板

### Batch G：Connector/Policy/Review hooks

- **范围内语义**：`ConnectorManifest` 声明权威源、能力、sandbox 和预算；`ConnectorRegistry` 只登记 adapter，`NoopConnector` 提供离线可执行基线。adapter 只按资源和字段读取 bounded projection，不复制全量外部数据。
- **Policy/auth**：`OperationContext` 记录 operation/resource/principal/context。`PolicyHooks.before/after` 默认 no-op；本批不拒绝操作、不实现用户、RBAC、联邦平台或云端 benchmark。
- **Review**：`ReviewRecord` 绑定 target 与可选 revision，comment/approval/review 是可选关系/资源，不修改原始事实。
- **语义边界**：Factbase 保留 RDF/Turtle 导出及 RDF/OWL/SHACL/SPARQL 的轻量互操作映射，不实现完整推理、验证或查询引擎；领域规则留在 SKILL。
- **边界与验收**：协议对象离线、无网络副作用；View/connector/policy 都遵守摘要优先、显式深读和预算。`fb-cli/tests/test_architecture_contract.py` 与现有批次测试覆盖架构边界、摘要披露、动态时间、Turtle 导出和视图契约；完整 pytest、ruff、format 和 diff check 为交付检查。

### Batch H：最小可用集成

Batch H 保持 Batch G 的默认行为：`PolicyHooks` 仍是 no-op，拒绝由显式 hook 抛出清晰错误；connector registry 只登记离线 adapter，`read` 强制 manifest budget 并保持 Keep Data In Place。`ReviewRecord` 必须包含稳定 target（以及可选固定 revision），通过 `to_dict`/`from_dict` 读写；正文不进入 search 摘要。完整权限、CMS、联邦和联网不在范围内。

### Batch C：多模态 Representation 验收证据

- **需求语义：通过**。`Project.resource` 复用既有文件资源，支持 PDF、图片和任意二进制；`media_type`、`representation_kind`、原始字节 `sha256`、`locator`、`derived_from` 均按存在性登记，缺失可选字段不伪造，非法 MIME 在登记边界拒绝。
- **默认值：通过**。扩展名可推断 MIME，未识别时保持缺失；载体 kind 安全默认为 `file`，不改变知识语义。
- **渐进式披露：通过**。`search` 只返回摘要，不含附件正文或 base64；`read` 返回资源定位，`fetch` 才读取并校验字节，支持 `max_bytes`。
- **事实分类：通过**。资源表示保留独立文件 hash；`derived_from` 可绑定原件 ID/固定修订引用，不把附件正文混入实体内容 hash。
- **错误邻近与预算：通过**。测试覆盖非法 MIME、负预算和超预算，错误分别指出 MIME 或 `max_bytes` 修复动作。
- **执行证据：** `cd fb-cli && ../.venv/bin/python -m pytest -q tests/test_batch_c_representation.py`；完整回归命令见交付报告。范围外 OCR、ANN、向量数据库和完整媒体处理平台未实现。

后续委派必须把以下内容填入 worker spec；没有验收证据的“完成”不算完成：

```text
批次/目标：
范围内语义：
范围外（明确不做）：
输入与字段：必填 / 可选 / 缺失时行为 / 默认值及其安全理由
输出契约：字段、摘要与深读边界、事实/派生/动态/缓存标记
兼容性：现有命令/API/文件/修订必须保持什么；迁移策略
标准边界：已实现 / 可映射 / 计划导出 / 不支持
预算：性能、上下文、网络、遍历和存储上限
执行测试：命令、正例、负例、回归/golden、人工检查步骤
完成证据：改动文件、测试原始结果、文档同步、未验证项、commit SHA
```
