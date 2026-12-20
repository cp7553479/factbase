# Factbase

Factbase 是一个面向研究和项目工作的本地知识库：把 Markdown、脚本、文件、实体、关系和可复算的计算结果放在同一个项目上下文里，同时保留人可以直接阅读和编辑的原始材料。

## 项目简介

研究资料常常分散在笔记、PDF、表格和代码中。同一个对象在不同文件里反复出现，却没有稳定身份；一个数字想追溯来源和历史修订，也不容易。Factbase 用稳定 ID、关系和 revision 把这些内容连接起来，让人继续使用熟悉的文件工作流，让 Agent 可以可靠地搜索、读取和追踪知识。

Factbase 不是 Git、同步服务、远程协作平台或 CMS。它也不会替你判断来源真假、自动换算单位、刷新外部数据或裁决冲突。它更像一个放在项目目录里的、可读可查的事实层。

## 功能

- **实体与关系**：稳定 ID、类型、字段、正文、关系、证据和不可变 revision；支持历史、差异、快照和恢复。
- **多种表示**：Markdown、结构化对象和已登记文件可以共存；实体内容 hash 与文件字节 `sha256` 分开计算。
- **公式与派生结果**：受限的 FEL 表达式支持字段引用、固定 revision、基本算术和有限聚合。读取时计算，`trace` 可以看到输入和修订依赖。
- **渐进式读取**：搜索和视图先返回短摘要、稳定 `id/type/ref` 与定位信息；选定对象后再用 `read` 读取正文，按字段或分页控制上下文大小。
- **精确和向量检索**：`search` 默认精确匹配，显式加 `--fuzzy` 才启用词级模糊匹配。`semantic-search` 是可选的向量候选召回，需要 embedding provider；它不会写入事实，也不替代精确搜索。
- **动态观察**：`observe` 分开记录事实有效时间、观察时间、采集时间和抓取时间；`as-of` 用来读取固定历史快照。系统保持离线，不会自动刷新或重算。
- **OKF bundle**：同一目录可以扫描 `.md` 和 `.py`。带 YAML `type` 的 Markdown 才会进入实体索引；Python 需要字面量 `FACTBASE_ENTITY` 或 `ENTITY` 元数据，扫描过程不会执行脚本。普通 `helper.py` 不会被当成实体。
- **SQLite 与 Connector**：SQLite 保存 revision、事务、快照、文件登记和索引。Connector 用于按预算只读外部数据，不会把查询结果自动写成事实。
- **RDF/Turtle 导出**：`rdf-export` 提供带 namespace、revision 和 `losses` 的有限 Turtle 映射。完整的 RDF/OWL/SHACL/SPARQL 处理可以交给 RDFLib、Jena、pySHACL 等专用工具。

Agent-facing 的稳定资源引用是 `factbase://ID#REV`。类型、属性、domain/range、证据和派生依赖可以映射到 RDF/RDFS/OWL/SHACL/PROV 概念，但 Factbase 本身保持轻量。

## 快速开始

要求 Python 3.11+。

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install ./fb-cli

mkdir -p /tmp/factbase-demo
cd /tmp/factbase-demo
export FB=/path/to/factbase/bin/factbase
export PYTHON=/path/to/factbase/.venv/bin/python
$FB init
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body '降水量：`= @rain.value` mm'
$FB read note
$FB check
```

`read note` 会计算公式并显示结果，但不会改写源 Markdown。`--project DIR` 可以指定项目目录；省略时使用当前目录。完整命令和参数以 `schema --json` 及各命令的 `--help` 为准。

## 使用示例

```sh
# 浏览和检索
$FB ls
$FB tree files --depth 2
$FB search 降水量 --limit 20
$FB search 降水量 --fuzzy --limit 20
$FB discover 降水量 --view summary --limit 20
$FB read '@rain#1' --field body --line 1 --count 20

# 文件、证据、关系和历史
$FB sync --directory notes
$FB resource reports/source.pdf
$FB cite '@rain#1' --id proof1 --locator '{"offset":0,"quote":"15","line":1}'
$FB relate edge1 observes rain station
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline

# 视图、Connector 和 Turtle
$FB view-schema relation --json
$FB view-query relation --limit 20 --budget 100 --json
$FB connector-describe --json
$FB connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
$FB rdf-export --json --namespace https://example.org/factbase/
```

查询和图遍历会返回 `total`、`truncated`、`next_offset`、`missing` 或 `unindexed` 等信息，便于继续分页或判断结果边界。`--as-of` 固定 revision/snapshot，不会把历史读取混同于动态事实的 `valid_time`。

## Python SDK

`fb-cli` 同时提供 `factbase_cli` Python 包。CLI 和 SDK 共用 `Project` 操作层，写入时会按对象 revision 做乐观并发检查。

```python
from decimal import Decimal
from factbase_cli import Entity, ObjectRef, Project, Relation

kb = Project(".")
kb.init()
kb.save(Entity("甲", "person", "甲", id="a"))
kb.save(Entity("乙", "company", "乙", id="b"))
stake = kb.save(Relation(
    "stake", "holding", ObjectRef("a", 1), ObjectRef("b"),
    {"share": Decimal("0.125")},
)).entity
print(stake.id, stake.rev)
```

对象、Content/Representation、codec、Observation、扩展和事务接口见 [references/sdk.md](references/sdk.md)。项目扩展放在 `.factbase/app.py`，会以当前用户权限运行；启用前请先审阅代码并使用 `fingerprint`/`trust`，排障时可以用 `--safe`。

## 架构

Factbase 采用 headless、分层设计：

1. **Core / Application Service**：实体、关系、revision、表示、FEL、规则和事务读回；`Project`/`dispatch` 是统一操作入口。
2. **Adapters**：CLI 和 Python SDK 复用同一操作层；未来的 HTTP、Web 或 MCP 也只是输入输出适配。
3. **Store**：SQLite revision store、快照、文件登记、原子替换和索引。
4. **Providers**：OKF Markdown/Python provider 负责安全扫描与表示读写；Ontology/RDF adapter 负责有限标准互操作。
5. **可选检索与外部数据**：vector candidate index 和 Connector 都受预算约束，前者只返回候选，后者只读外部数据。

## 目录

```text
bin/factbase              # 命令入口
SKILL.md                  # Agent 使用说明
AGENTS.md                 # 开发约定
fb-cli/
  src/factbase_cli/       # CLI、Project、领域模型和 SQLite store
  tests/                  # 协议与回归测试
references/sdk.md         # Python SDK 参考
docs/semantic-contract.md # 核心语义契约
```

用户数据保存在项目目录的 `.factbase/facts.sqlite` 和相应文件中，不要求 Git，也不需要把研究数据放进源码仓库。

## 开发与验证

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest
ruff check src tests
ruff format --check src tests
```

文档修改可以用下面的命令检查空白错误：

```sh
git diff --check
```

## 当前状态与限制

当前版本已经包含 CLI、Python SDK、SQLite revision store、OKF `.md`/`.py` provider、渐进式披露、动态 observation、有限 Turtle export、Connector/Policy/Review 协议和可选 vector candidate recall，并有对应测试。PDF 是可选依赖；语义搜索需要 embedding provider。

后续可以继续完善 RDF/JSON-LD/SHACL export profile，提供可选 HTTP API 和 Web projection，同时保持 revision、预算、摘要优先和只读 Connector 的边界。完整权限、联网刷新、联邦查询、CMS、ANN/向量数据库、自动冲突裁决和标准推理引擎不在当前 core 范围内。

## 相关文档

- [AGENTS.md](AGENTS.md)：架构与开发约定
- [SKILL.md](SKILL.md)：Agent 使用入口
- [Python SDK 参考](references/sdk.md)
- [核心语义契约](docs/semantic-contract.md)
