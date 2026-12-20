# Factbase

Factbase 是一个面向 Agent 和人的**项目知识库工具**。它把项目中的普通文件、知识实体、关系、公式和修订放在同一个可查询的项目上下文里，同时保留人可以直接阅读和编辑的原始内容。

它要解决的不是“把所有资料变成数据库”，而是几个经常同时出现的问题：

- 同一个对象在 Markdown、PDF、表格或结构化记录中反复出现，却没有稳定的身份；
- 一个结论或数字需要知道依据了哪份材料、哪一版、哪一页或哪一行；
- 计算结果要能复算，且能解释依赖的对象和修订；
- 知识会被修订，但读取者仍需要查看历史版本，而不是只看到最后一次覆盖；
- Agent 需要结构化查询，人仍需要保留原文、文件路径和熟悉的 Markdown 工作流。

Factbase 的底层是本地项目目录中的文件和 SQLite 修订库。它不要求 Git，也不替代 Git；版本是知识对象的业务修订历史，不是提交、分支或远程仓库历史。它不是普通文件索引：资源、实体、关系、类型和属性保留轻量 RDF/RDFS/OWL/SHACL/SPARQL 语义映射，约束可参与 `check`，完整标准处理交给可接入的专用工具。

## 知识模型

Batch H 的 connector/policy/review/evaluation 契约已提供最小离线集成：registry 只读取 bounded projection，policy 默认 no-op，review 绑定 target/revision，trace 可 JSON 序列化并重放；不启用联网、权限系统或 CMS。

### 实体与内容

实体是有稳定 ID 的知识对象，例如站点、观察、人物、定义或一份笔记。实体可以有类型、字段、正文、关系和修订。Markdown 仍是普通 Markdown，只在 YAML 头中声明必要的元数据；正文不被锁进专用格式。

实体的**内容哈希**用于判断实体内容是否改变、支持去重或校验。它描述规范化后的知识内容，不等于文件的字节哈希。文件哈希描述某个路径上文件的原始字节；同一实体可以有不同文件表示，同一文件也可能因格式化或元数据变化而改变。两者不能混用，也不能用文件哈希冒充实体身份。

实体有稳定 `name`，可选用于发现的短 `summary`。`search` 默认只返回存在的短字段、稳定 ID/type/ref 等摘要，不读取长正文；选定对象后再用 `read` 渐进式取得内容，避免 Agent 检索扩大上下文。载体通过统一的 Content/codec 表示协议扩展，实体不硬编码 Markdown、PDF 或图片类型。该模型可轻量映射到 RDF/RDFS/OWL/SHACL/PROV-O/SPARQL 的资源、类型、属性、约束、采集记录和查找子集，但不实现完整标准引擎。

### 来源与证据

来源是知识来自何处的描述，可以是项目内文件、外部 URL、访谈记录或其他材料。证据是对某个来源具体位置的引用，例如页码、行号、偏移和引文。来源与证据不是所有实体都必须具备的专用层：没有外部来源的定义、推导或人工记录仍然是合法知识。

内部来源的引文和定位可以校验；URL 只登记，不默认联网抓取。证据字段用于帮助追溯，不代表 Factbase 能证明外部世界的真实性。

### 关系

关系连接实体，表达领域语义、普通引用或计算依赖。关系端点用稳定的对象引用，可以固定到特定修订。Markdown 链接和公式引用可以产生自动关系；自动关系由来源重建，不应当当作独立手工事实。

### 公式

公式是知识的一部分，不是隐藏在应用代码里的副作用。FEL 支持对象字段引用、固定修订引用、基本算术和有限的聚合/格式化函数；读取时计算，`--trace` 可显示操作数和修订。

公式应保持小而明确。单位、期间或维度不兼容时拒绝计算，不进行未经声明的自动换算。公式语言不执行任意代码，也不试图成为通用编程语言。遇到无法解释的表达式，优先给出诊断并保留原文，而不是猜测结果或静默修正。

### 版本

每次写入产生新的不可变修订；历史、差异、固定修订读取和快照读取都针对知识对象，而不是针对 Git。更新可带 `--expected` 做乐观并发检查；冲突时保留现状。删除是墓碑，恢复会产生新的修订。

版本记录的是“这个知识对象曾经是什么”，不是完整的文件同步系统，也不是审计机构。审阅意见、评论和评审结论是可选注解：可以关联到实体或修订，但不应改变实体本身的语义，也不应成为每条知识的强制字段。

### 模板与视图

模板服务于输入、输出和上下文展示。它们只读取快照公开数据并替换内容，不执行代码。模板是 Skill 层的表达与交互约定，不是底层数据模型；项目可以没有模板，也可以用自己的模板。

同一 OKF bundle 可以共存 `.md` 与 `.py`。带 YAML `type` 的 Markdown 才索引为实体；Python 只有包含字面量 `FACTBASE_ENTITY`/`ENTITY` 元数据声明时才索引，普通 `helper.py` 不进入搜索。扫描元数据不执行脚本，Agent 使用 `factbase://ID#REV` 稳定引用，读取时才解析声明的表示。

## 使用边界

Factbase 适合：研究笔记、项目事实、可追溯的观察和计算、Agent 可检索的本地知识，以及需要保留原文和历史的结构化记录。

Factbase 不试图成为：

- Git、同步服务、远程协作系统或通用文档管理器；
- 自动判断来源真伪的事实审查机构；
- 强制所有内容都带来源/证据/评审的合规系统；
- 自动替用户做单位换算、语义推断或数据清洗的黑箱；
- 用复杂防御层替代清晰数据模型和明确错误信息的框架。

未来 connector 只用于 Keep Data In Place：在隔离环境中按声明式接口读取外部权威数据，不复制 hosted ontology/SQL 服务栈的数据。View 是可定制的只读上下文投影，继续遵守字段/关系 allowlist、渐进披露与预算；来源/证据可由关系组合，revision/version 是事实的第四维，comment/approval 只挂在 revision 上而不改变原始事实。权限暂不实现，search/read/write/fetch/query/infer/connector/action 仅预留默认 no-op 的 policy/auth hook。

## 最短路径

要求 Python 3.11+，依赖 `markdown-it-py`、`ruamel.yaml`、`regex`。

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install ./fb-cli
export PYTHON=$PWD/.venv/bin/python
export FB=$PWD/bin/factbase
mkdir /tmp/factbase-demo && cd /tmp/factbase-demo
$FB init
$FB write rain --data '{"value":"15","value_type":"decimal","unit":"mm"}'
$FB write note --path notes/rain.md --body '降水量：`= @rain.value` mm'
$FB read note
$FB check
```

`read note` 会把公式显示为 `降水量：15 mm`，但不改写源文件。`--project DIR` 指定项目目录；省略时使用当前目录。`bin/factbase` 是本仓库提供的 Skill 入口，`PYTHON` 指定解释器，省略时使用 `python3`。

## 常用操作

```sh
# 登记文件与文本
$FB sync --directory notes
$FB resource reports/source.pdf
$FB import-text transcript.txt --capture --source interview

# 查找与读取
$FB ls && $FB tree files --depth 2
$FB search 降水量 --limit 20
# 需要容忍少量拼写差异时显式开启模糊匹配
$FB search 降水量 --fuzzy --limit 20
$FB discover 降水量 --view summary --limit 20
$FB view-schema relation --json
$FB view-query relation --limit 20 --budget 100 --json
$FB grep '降水量' --pattern 'notes/*.md' --context 1
$FB resolve 南站
$FB read '@log1#1' --field body --line 1 --count 20

# 关系、证据与修订
$FB relate edge1 observes rain station

Dynamic observations keep valid time separate from collection metadata. For example:

```sh
$FB observe price asset price 12.50 '{"type":"instant","at":"2025-01-01"}' USD share \
  --valid-time '{"type":"interval","start":"2025-01-01","end":"2025-02-01"}' \
  --observed 2025-02-02T01:00:00+08:00 --collected 2025-02-02T02:00:00+08:00 \
  --fetched 2025-02-02T03:00:00+08:00 --state cached
```

`valid_time` describes when the fact applies; `observed`, `collected`, and `fetched` are separate provenance timestamps. Use `--as-of SNAPSHOT` for a fixed revision history, not for valid-time filtering. Core is offline and never refreshes, supersedes, or recomputes a value automatically.
$FB trace obs --direction in --relation depends
$FB cite '@log1#1' --id proof1 --locator '{"offset":6,"quote":"15","line":1}'
$FB history note && $FB diff note 1 2
$FB snapshot may && $FB read note --as-of may
$FB revert note 1 --expected 3
```

检索结果保留 `items`、`total`、`truncated`、`next_offset`、`missing`、`unindexed` 和可复读的 `ref`。图遍历会去重、防环，并报告深度、数量或预算截断。金额和精确小数使用 `Decimal` 或十进制字符串，不使用 `float`。

## CLI、Python API 与扩展

`fb-cli` 同时提供 `factbase_cli` Python 包。CLI 和 Python API 共用 `Project` 操作层；带 `@operation` 的方法既是子命令也是 API 方法。项目级扩展位于 `.factbase/app.py`，模板位于 `.factbase/templates/{input,output,context}/`。扩展以当前用户权限运行，不是沙箱；启用前审阅代码、运行 `fingerprint` 并显式 `trust`。`--safe` 跳过扩展。

实体和关系 JSON 输出包含稳定的 `content_hash`；它只哈希规范化内容，不包含动态关系、修订元数据或文件路径。文件资源的 `sha256` 仍独立表示文件字节内容。

PDF 支持是可选依赖：`python -m pip install './fb-cli[pdf]'`。详见 [SDK 参考](references/sdk.md)。

## 验证与文档入口

### RDF/Turtle 互操作 profile（Batch E）

`rdf-export --json` 导出当前快照的最小 Turtle 映射，并返回 `namespace`、`triple_count` 和 `losses`。默认只导出摘要/结构字段，不导出正文；需显式传 `--include-body`。稳定本地 ID 通过显式 `--namespace` 拼接为 IRI，revision 以 `fb:revision` 保留。该 profile 可映射 RDF/RDFS/PROV/SHACL 概念，但不是 RDF parser、OWL 推理器、SHACL validator 或 SPARQL endpoint；完整能力交给 Jena/RDFLib/pySHACL。

- [核心语义契约](docs/semantic-contract.md)：资源、表示、断言、修订、Connector 只读边界、溯源、标准边界和分批验收。

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest && ruff check src tests && ruff format --check src tests
```

- [SKILL.md](SKILL.md)：Agent 使用 Factbase 的操作入口。
- [AGENTS.md](AGENTS.md)：修改本仓库时的架构和开发约定。
- [fb-cli/tests/](fb-cli/tests/)：按协议组织的可运行样例。
