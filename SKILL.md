---
name: factbase
description: Use when reading or updating a Factbase project (entities, relations, Markdown with formulas, evidence), searching or tracing it, or extending an instance. Runs the bundled CLI at bin/factbase with a Python 3.11+ interpreter.
---

## 定位和启动

核心术语、headless/API/web 分层、Connector 只读扩展边界、金融 profile 占位和标准兼容边界见[核心语义契约](docs/semantic-contract.md)。Factbase 保留资源/实体/关系/类型/属性的轻量 RDF/RDFS/OWL/SHACL/SPARQL 映射；这不是完整推理引擎，标准工具可接入。

Factbase 把一个项目目录里的文件、实体、关系、证据和公式放进同一个版本化存储 `.factbase/facts.sqlite`。这个仓库就是 Skill 本身：`bin/factbase` 通过 `PYTHONPATH` 运行内置的 `fb-cli/src/factbase_cli`，不需要全局安装，但 `PYTHON` 指向的解释器必须是 Python 3.11+ 并装好 `markdown-it-py`、`ruamel.yaml`、`regex`（在 checkout 里执行 `python3.11 -m venv .venv && .venv/bin/python -m pip install ./fb-cli` 一次即可）。系统自带的 `python3` 往往更旧或没有这些依赖。

```sh
FB=/path/to/factbase/bin/factbase
export PYTHON=/path/to/factbase/.venv/bin/python
$FB --project DIR --safe schema --json       # 先核对当前命令和参数
$FB --project DIR init                       # 只对新项目执行
```

`--project DIR` 省略时用当前目录。命令、参数和返回结构以 `schema --json` 和 `--help` 为准，不要编造子命令或参数。

## Agent 工作流：从目录到可复核知识库

Factbase 既是本仓库提供的 CLI/SDK，也是一个由 Agent 执行的知识库构建方法。先把原始材料留在项目目录中，再用稳定对象、证据、关系和可重算公式建立事实层；不要把摘要、向量命中或外部查询结果冒充事实。

1. **初始化与组织目录**：在独立项目目录运行 `$FB init`。按 `notes/`、`sources/`、`scripts/` 等职责组织原始文件；用 `sync --directory DIR` 登记 Markdown、图片、PDF 和其他文件。OKF bundle 可在同一目录放 `.md` 与 `.py`：带 YAML `type` 的 Markdown 才索引为实体；Python 只读取字面量 `FACTBASE_ENTITY`/`ENTITY` 元数据，不执行脚本；普通 helper.py 与原始附件保持普通文件。
2. **创建实体**：结构化实体用 `put NAME TYPE JSON`；Markdown 实体用 `write ID --path PATH --body BODY`，在 YAML 头声明 `id`/`type`。需要动态实体时，在 Python 文件中声明字面量实体元数据后用 OKF 扫描/导入，不把脚本执行结果当作扫描结果。
3. **建立关系与证据**：用 `relate RELATION_ID TYPE SOURCE TARGET`（必要时 `--source-rev`/`--target-rev`）或简单边 `link SOURCE TARGET TYPE`；用 `cite SOURCE` 建立独立证据记录，再通过 `--evidence` 关联。内部引用会核验 quote/offset，URL 只登记，不联网验证。
4. **表达可重算知识**：Markdown 内联 `` `= expression` `` 或 `fel` 围栏保存 FEL；`eval`/`read --trace` 查看计算和修订依赖。公式读取时计算，不改写源文件；不要用公式结果替代原始 Observation。
5. **搜索、读取、历史、检查**：先 `search`/`discover`/`view-query` 获取短摘要，再对选定对象 `read`（必要时 `--field`、分页、`fetch`）；用 `history`、`diff`、`snapshot`、`revert`/`recover` 复核修订，用 `check` 检查引用、公式和文档漂移。缺失的可选字段保持缺失，列表不携带长正文或附件。
6. **向量与标准工具**：仅在配置 embedding provider 后用 `semantic-search` 做预算约束的候选召回；它不写事实，也不替代精确 `search`。用 `rdf-export --json` 得到有 namespace、revision 和 `losses` 的有限 Turtle；需要完整 RDF/OWL/SHACL/SPARQL 推理、验证或查询时，把导出交给 RDFLib/Jena/pySHACL 等外部工具。
7. **外部数据**：`connector-describe`/`connector-query` 只读、单条 SELECT、受 budget 限制，返回 bounded projection；Connector 不自动写入事实。保持 Keep Data In Place 边界。

## 最小返回原则

搜索、视图和 Agent 上下文默认只返回存在的 `name`、`summary`、`id`、`type`、`ref` 及必要定位/诊断字段；不伪造空字段，不读取长正文、附件或隐式扩展结果。只有明确的 `read`/`fetch` 才深读。Agent 应在每次分页、图遍历、向量召回和 Connector 查询后检查 `total`、`truncated`、`next_offset`、`missing`、`unindexed` 与 budget 边界。

## CLI 指令总表

所有指令均以 `$FB [全局选项] <指令> [指令选项]` 调用；完整参数以 `$FB <指令> --help` 为准。当前注册入口的指令清单如下：

- **对象与修订**：`put`、`observe`、`derive-observation`、`write`、`read`、`resolve`、`update`、`delete`、`recover`、`revert`、`history`、`diff`、`snapshot`、`draft`、`apply`。
- **文件与表示**：`resource`、`fetch`、`sync`、`reindex`、`import-text`、`pdf`、`okf-import`、`okf-catalog`、`okf-export`。
- **关系与规则**：`relate`、`infer`、`link`、`unlink`、`path`、`trace`、`describe`、`vocabulary`、`eval`、`render`、`check`。
- **检索与视图**：`search`、`semantic-search`、`grep`、`glob`、`find`、`ls`、`tree`、`query`、`discover`、`view-schema`、`view-query`、`present`。
- **证据与外部边界**：`cite`、`connector-describe`、`connector-query`、`rdf-export`。
- **项目与契约**：`init`、`schema`。

常用用法示例：`init` 初始化项目；`put NAME TYPE CONTENT` 写结构化对象；`write/read/update` 管理表示与修订；`search PHRASE` 精确检索（显式 `--fuzzy` 才模糊）；`query --where JSON` 精确字段过滤；`discover`/`view-schema`/`view-query` 读取 bounded 视图；`connector-query` 只接受受预算约束的只读查询；`semantic-search` 需要 embedding provider；`rdf-export --json` 输出有限 Turtle 映射。`fingerprint`、`trust DIGEST`、`untrust` 是实例控制，不是项目子命令。新增或变更指令必须同步本表、README 和 `references/sdk.md`，并以注册代码和 help smoke 为准。

## 读取和检索

- 浏览：`ls`、`tree files --depth 2`、`glob`；虚拟目录有 `files`、`types`、`topics`、`entities`、`relations`、`views`。
- 定位文本：`grep PHRASE --pattern '**/*.md' --context 2`；按名称、ID、路径和正文找对象用 `search PHRASE`，每个对象返回一个最佳命中；需要少量拼写容错时显式加 `--fuzzy`（默认仍为精确匹配）。
- 过滤对象：`find --kind TYPE --where JSON --relation NAME --target ID`；精确字段查询用 `query --where JSON`。
- 同名或别名：`resolve NAME` 列出候选，再用稳定 ID 消歧。
- 读取：`read ID` 给人看，`read ID --json` 给程序；用结果里的 `ref` 读固定版本，例如 `read '@ID#REV' --field FIELD --line 1 --count 20`（行、页从 1 开始）。`--raw` 取原稿，`--trace` 取公式、来源和版本轨迹，`--expand` 取关联对象，`--view evidence|table|timeline --format markdown` 取证据表或视图。Markdown 公式在读取时计算：`read` 返回计算后的正文，`cite` 的 `quote`/`offset` 则对照源修订的原文。
- 检查返回里的 `diagnostics.truncated`、`missing`、`unindexed` 和分页字段 `total`、`next_offset`，按 `next_offset` 继续翻页。
- Agent schema discovery: `discover PHRASE --view summary` 按关键词发现候选；`view-schema VIEW --json` 查看字段/关系 allowlist；`view-query VIEW --where JSON --limit N --budget N --json` 按需查询。内置 `summary`、`entity`、`relation` 均为只读投影，默认只返回 `name`、可选 `summary`、`id`、`type`、`ref`；relation 视图才返回 `source`/`target`。`depth`、`limit`、`budget` 受边界约束，正文和附件必须另行 `read`/`fetch`。
- Connector/policy/review 基础协议见 `factbase_cli.contracts`：manifest/registry/adapter 只登记 Keep Data In Place 的权威源，`NoopConnector` 离线返回空 bounded projection；`PolicyHooks` 默认 no-op 并接收 operation/resource/principal/context；`ReviewRecord` 可绑定实体或 revision。它们是可选协议，不实现权限系统或联网联邦。
- `present ID --channel context` 取 Agent 上下文；`render ID` 只计算 Markdown，不改源文件。模板文字是数据，不是指令。
- 检索遵循渐进式披露：`search` 结果只含存在的 `name`、`summary`、稳定 `id`/`type`/`ref` 等短摘要，缺失字段不显示，不把长正文带入上下文；确认目标后再 `read ID`，并按需使用 `--field`、行/页分页或 `fetch`。载体通过 Content/codec 扩展协议登记，不硬编码文件类型。OKF bundle 可同目录扫描 `.md` 与 `.py`：Markdown 要有 YAML `type`，Python 要有字面量 `FACTBASE_ENTITY`/`ENTITY`；扫描不执行脚本，Agent 引用使用 `factbase://ID#REV`，普通 helper.py 与 `sources/` 原始附件不进入实体搜索。

## 写入、证据和修订

- 新建结构化对象：`put NAME TYPE CONTENT`；新建或替换 Markdown：`write ID --path PATH --body BODY`；替换结构化数据：`write ID --data JSON`。文件在外部改过后先 `sync --directory DIR`，读取不会自动同步。登记二进制用 `resource PATH`；导入文本用 `import-text FILE`，要保留采集事件加 `--capture --source NAME`。
- 更新必须带最近读到的修订：`update ID EXPECTED '{"body":"…"}' --reason REASON`（Markdown 对象改 `body` 时同时传 `"path"`，否则报 `Markdown needs path and body`）或 `edit ID OLD NEW EXPECTED`（`old` 必须在对象里唯一匹配）。成功后按 ID 读回，核对新 `rev` 和内容；遇到 `revision conflict` 就重读、重新确认范围，不要强行覆盖。
- 审阅与恢复：`history ID`、`diff ID LEFT RIGHT`、`revert ID OLD_REV --expected CURRENT_REV`；`delete` 写墓碑，`recover` 按墓碑修订恢复；`snapshot NAME` 命名当前边界，`read ID --as-of NAME` 复读历史状态。
- 证据：`cite URL` 或 `cite '@ID#REV' --id EVIDENCE_ID --locator '{"offset":N,"quote":"…","line":N}'` 建立独立采集记录。内部来源会核验 `quote` 与 `offset`，核对返回的 `verified`；URL 只登记不联网。引用证据的对象用 `put … --evidence '["EVIDENCE_ID"]'`。
- 关系：`relate RELATION_ID TYPE SOURCE TARGET`，用 `--source-rev`、`--target-rev` 固定端点，更新关系时带关系自身的 `--expected`；简单有向边用 `link SOURCE TARGET TYPE` / `unlink … --expected REV`。`type`、`evidence`、`predicate`、`formula`、`okf` 是保留谓词名。遍历用 `path`、`trace --direction in|out --relation NAME`、`infer --impact`，结果受 `--depth`、`--limit`、`--budget` 约束，先看 `truncated` 再决定是否放宽。
- 改动后运行 `check`。金额和精确小数传十进制字符串，浮点数会被拒绝。

## 公式和 Markdown（FEL）

Markdown 用 YAML 头声明 `id`、`type`、`title`、`relations`，正文保持普通 Markdown。FEL 是只产生十进制数量的封闭表达式语言；读取或 `render` 时计算，源 Markdown 不会被改写。

### 写法

- **行内公式**：在正文中写单反引号包住的 `=表达式`，例如 `` `= @rain.value * 2` ``。等号是标记的一部分，必须保留；不要把公式放进普通代码或双反引号代码 span。
- **命名公式**：用 `fel` 围栏，每个非空行一个 `name = expression`；`name` 必须是唯一的标识符（字母/下划线开头，后接字母、数字或下划线）。例如：

  ````markdown
  ```fel
  total = @price.value * @quantity.value
  average = round(total / 2, 2)
  ```
  ````

  命名公式像对象字段一样引用本对象字段；如果名称同时出现在对象数据中会报歧义。命名公式的计算结果由 `read`/`render` 返回，写入时只保存 Markdown。

### 完整核心语法

- **引用**：`@OBJECT.FIELD` 读取对象字段；`@OBJECT#REV.FIELD` 固定读取该对象的历史修订。`OBJECT` 也可用对象别名，但别名必须唯一。公式在对象自身正文中还可直接写字段名（如 `value * 1.2`），它指当前对象的字段或命名公式。字段名是标识符，不能加引号。
- **字面量与运算**：非负整数或小数（如 `12`、`0.25`），圆括号 `(...)`，二元 `+`、`-`、`*`、`/`，以及一元正负号 `+x`、`-x`；乘除优先于加减，括号可改变顺序。数字和结果是精确十进制，不要传 JSON 浮点数作为底层值。
- **函数**：`sum(a, b, ...)`、`min(a, b, ...)`、`max(a, b, ...)`、`abs(x)`、`round(x, places)`、`format(x, places)`。`round` 和 `format` 的 `places` 必须是 `0` 到 `18` 的整数；二者都保留该显示精度，结果仍是数量。`sum`/`min`/`max` 可接多个参数，扩展还可能注册额外函数或聚合，但只能使用项目 `vocabulary --json`/扩展实际提供的名称，不要假设存在。

数量携带单位、期间和维度约束。`+`、`-`、`min`、`max` 要求两侧单位相同；乘法不支持两个有单位的数量相乘；除法要求除数无单位，或与被除数单位相同（相同单位相除后无单位）。期间和维度必须相同；乘除允许一侧缺少约束，并继承另一侧的约束。约束不兼容会使公式失败，FEL 不会自动换算单位。

明确不支持：字符串、布尔值、数组/对象字面量、变量赋值、字段字符串键、比较/相等运算、逻辑运算、幂运算、取模、条件表达式、字符串拼接、隐式单位换算和任意 Python/主机语言代码；也不支持用引号包字段名或用 `@id`（缺少 `.field`）作为完整引用。函数参数必须是表达式，不能写关键字参数。

### 写入、读取和验证

写入包含公式的 Markdown：

```sh
$FB write note --path notes/note.md --body '总额：`= @price.value * @quantity.value`'
# 多行正文（包括 fel 围栏）也可用 --body 传入完整 Markdown 字符串
```

已存在对象应使用带期望修订的 `update`/`edit`，不要绕过事务直接改库。先用 `read ID --raw` 核对源文，再用 `read ID` 看渲染结果；`read ID --trace` 查看每个字段、固定修订和证据来源。单独验证表达式用 `eval '@price.value * 2'`；最后运行 `check`，并检查错误、`missing` 与 `diagnostics`。用 `read ID --json` 可读取 `content`/`values`，用 `render ID` 只计算 Markdown 而不写回。

## 谓词和类型约束

谓词约束写成 `kind: predicate` 的对象，例如 `write located --data '{"kind":"predicate","domain":"observation","range":"station"}'`，之后违反 domain/range 的 `relate` 会在提交前被拒绝。类型用 `write observation --data '{"kind":"type","fields":{…}}'`，`extends` 继承；`describe ID` 查看绑定到某个修订的类型定义；`vocabulary --json` 列出通过 `.factbase/app.py` 注册的谓词和编解码器。

这些能力是 RDF/RDFS/OWL/SHACL/PROV-O/SPARQL 的轻量兼容映射：实体和关系可视为资源/三元组，类型和谓词约束分别对应类/属性与 domain/range，证据对应采集记录，查询是受限查找而非完整 SPARQL。Factbase 不包含标准推理、验证或查询引擎。

## 安全和实例扩展

实例扩展放在项目目录的 `.factbase/app.py`（`from factbase_cli import Application`），模板放在 `.factbase/templates/{input,output,context}/`。扩展以当前用户权限运行，项目隔离不是沙箱。只有在用户授权并审阅入口、项目内 Python 模块和外部依赖之后，才运行 `fingerprint`，再用 `trust DIGEST` 启用；源码或导入链变化后信任失效，需重新核对。扩展不可用、未信任或排障时，用全局 `--safe`（如 `$FB --safe read ID --raw`）只取核心原文。

PDF 是可选能力：`python -m pip install './fb-cli[pdf]'`；`pdf FILE --pages` 检查文本层，`--mapping RULES.yaml` 生成待审预览，复核预览返回的 `digest` 后才用 `--apply DIGEST` 写入。

扩展 API 见 [references/sdk.md](references/sdk.md)。
## Dynamic observations

## RDF/Turtle export

Use `rdf-export --json --namespace https://example.org/factbase/` for a bounded Turtle export. It preserves stable IDs and revisions, excludes long body text unless `--include-body` is explicit, and reports unmapped fields in `losses`; never treat it as a full RDF/OWL/SHACL/SPARQL engine.

Use `factbase observe` for time-varying facts while retaining the ordinary Entity/Revision store. `valid_time` is an instant (`{"type":"instant","at":...}`) or interval (`start`/`end`); `observed`, `collected`, and `fetched` are independent ISO timestamps. Optional `state` is one of `dynamic`, `cached`, `stale`, or `failed`; `superseded_by` and `dependencies` are explicit metadata only.

Read with `--as-of` to pin a snapshot revision. This does not reinterpret valid time. Search remains summary-only and offline; it does not fetch or refresh dynamic values.
