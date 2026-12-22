# Factbase 中文指南

Factbase 是面向研究和项目工作的本地优先、文档型本体知识库系统：把可读的 Markdown、结构化实体、文件、关系、证据和可重算公式连接起来，同时保留追加式修订历史。本体层保持轻量，当前实现提供 `type`、`property` 和 `relation` 定义，以及有界的验证与约束；不宣称实现完整的 OWL/SHACL/SPARQL 能力。

参见[金融公司研究案例](docs/financial-research-case-study_CN.md)，了解从收集资料、复核证据到更新研究报告的实际工作流。

[English guide / 英文指南](README.md)

[SDK、应用服务与 HTTP/MCP 边界参考](references/sdk_CN.md)

## 能力与边界

Factbase 提供稳定实体/关系 ID、revision、历史、差异、快照、墓碑与恢复；支持 Markdown、结构化记录和已登记文件，并严格区分实体内容 hash 与文件字节 `sha256`。FEL 是受限十进制公式语言，读取时计算，可追踪输入。搜索和视图先返回短摘要，`read`/`fetch` 才深读；精确搜索默认启用，模糊搜索需显式 `--fuzzy`。OKF 可扫描 `.md`/`.py`，但不执行 Python 元数据。

`semantic-search` 提供需要 embedding provider 的有预算向量候选召回；Connector 只读且有预算；`rdf-export` 输出有限 Turtle。Factbase 将知识保存在项目目录中，提供可读、可检索、带修订历史的事实层。

插件采用 **Plugin Manifest / Plugin Registry**（插件清单 / 插件注册表）这一声明式约定。注册表位于项目目录的 `.factbase/plugins.json`，只保存插件声明，不保存知识数据。可用 `$FB plugin-list` 查看声明；用 `$FB plugin-register --path MANIFEST` 从 JSON 文件注册，或用 `$FB plugin-register --manifest JSON` 直接注册；用 `$FB plugin-remove ID` 删除声明。Manifest 必须包含 `id`、`kind`、`transport`；支持的 kind 是 `mcp`、`http`、`reasoner`、`visualization`，支持的 transport 是 `stdio`、`http`。这些操作只校验和持久化声明：不会安装包、启动进程、进行认证或健康检查；HTTP/MCP 托管仍不在 Factbase 实现范围内。

### 当前范围

- 存储：项目文件与本地 SQLite；Git 是可选的外部协作工具。
- 集成：有限 Turtle 导出、只读有预算 Connector、可选向量候选召回。
- 明确限制：当前范围不包括 HTTP/MCP 托管服务、Postgres 后端、完整 OWL-DL 引擎、完整 SHACL 验证、SPARQL 执行、静默刷新外部数据、自动单位换算和自动冲突裁决。Factbase 提供有界的 RDFLib/OWL-RL 与 RDFS 推理。

### 与 Auto Ontology 的比较

除数据库发现外，Auto Ontology 中与 Factbase 相关的模式还包括：为术语、关系和指标建立 grounding；校验生成的查询；记录 lineage 并进行 certification；通过 CLI/API/MCP 暴露同一语义层；以及从人工评审的修正中学习。Factbase 当前提供有界的本地发现/搜索、显式证据与修订历史、读回校验，并由 CLI 与 SDK 共享应用语义。其余内容是比较维度或未来方向，不代表 Factbase 已实现；托管 API/MCP、完整查询校验和自动学习修正目前都不是现有功能。

## 快速开始

在已安装的 Skill 目录中运行，直接使用其中的入口和现有 Python 环境。需要 Python 3.11+：

```sh
FACTBASE=/path/to/factbase
export FB="$FACTBASE/bin/factbase"
export PYTHON=/path/to/factbase/.venv/bin/python
mkdir -p /tmp/factbase-demo && cd /tmp/factbase-demo
$FB init
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB read rain
$FB check
```

开发者如需从源码获取，可单独执行：

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install ./fb-cli
```

`--project DIR` 指定项目目录。命令和参数以 `$FB schema --json` 及 `$FB <command> --help` 为准。

## 常用操作

```sh
$FB search 降水量 --limit 20
$FB search 降水量 --fuzzy --limit 20
$FB discover 降水量 --view summary --json
$FB write note --path notes/rain.md --body '降水量：`= @rain.value`'
$FB sync --directory notes
$FB cite '@rain#1' --id proof --locator '{"offset":0,"quote":"15","line":1}'
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline
$FB view-query relation --limit 20 --budget 100 --json
$FB rdf-export --json --namespace https://example.org/factbase/
```

Agent 稳定引用是 `factbase://ID#REV`。结果可能包含 `total`、`truncated`、`next_offset`、`missing`、`unindexed`，必须检查后再判断结果是否完整。

## CLI 完整使用教程

所有命令形式为 `$FB [全局参数] <操作> ...`。常用全局参数是 `--project DIR`、`--safe`；支持 JSON 的操作可使用 `--json`。完整参数必须以 `$FB schema --json` 和 `$FB <操作> --help` 为准。

### 1. 初始化

```sh
$FB init
$FB schema --json
$FB --help
```

`schema --json` 是机器可读的契约。脚本应结合 `$FB <操作> --help`
使用它，而不要复制可能过期的完整参数表。下面按任务分组，覆盖 CLI
中的全部操作。

### 2. 插件与项目资源

```sh
$FB plugin-list
$FB plugin-register --path plugin.json
$FB plugin-register --manifest '{"id":"local","kind":"reasoner","transport":"stdio"}'
$FB plugin-remove local
$FB resource sources/report.pdf
$FB fetch resource-id --max-bytes 100000
```

插件命令只校验并持久化声明，不安装、启动、认证或健康检查服务。
`resource` 登记项目文件，`fetch` 返回经过 hash 校验的字节；清单和资源
的具体形式以 help 为准。

### 3. 创建实体、Observation 与文档

```sh
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body '降水量：`= @rain.value`'
$FB sync --directory notes
$FB resource sources/report.pdf
$FB import-text sources/notes.txt
$FB capture PROVIDER_ENTITY --help
```

OKF 目录可同时放 `.md` 和 `.py`。Markdown 必须有 YAML `type`；Python 必须有字面量 `FACTBASE_ENTITY`/`ENTITY` 元数据。扫描不执行 Python。`okf-import`、`okf-catalog`、`okf-export` 的字段先查 help。

`capture` 将一次 provider 结果物化为带 revision 的实体，不是静默刷新。
`observe` 与 `derive-observation` 是显式的财务值/派生值流程：

```sh
$FB observe 'Revenue FY2024' Acme revenue 1250.000000 '{"type":"interval","start":"2024-01-01","end":"2024-12-31"}' USD million --quality-status verified
$FB derive-observation 'Revenue estimate' '1 + 2' --unit million
```

### 4. 搜索、检查与读取

```sh
$FB ls
$FB tree files --depth 2
$FB glob '**/*.md' --limit 20
$FB grep 'revenue' --pattern '**/*.md' --context 2
$FB search 降水量 --limit 20
$FB search 降水量 --fuzzy --limit 20
$FB find --kind observation --where '{"value":"15"}'
$FB resolve rain
$FB read rain --json
$FB read '@rain#1' --field body --line 1 --count 20
$FB fetch resource-id --max-bytes 100000
```

`describe` 报告 revision 绑定的类型定义，`resolve` 列出精确名称/别名匹配，
`vocabulary` 报告当前 predicate 和 codec 策略。`query` 按精确字段过滤存活节点；
`find` 还支持业务类型、路径和出边条件。

### 5. 关系、证据与推理

```sh
$FB relate edge1 observes rain station
$FB link rain station observes
$FB cite 'https://example.org/source' --id proof
$FB cite '@rain#1' --id proof2 --locator '{"offset":0,"quote":"15","line":1}'
$FB path rain station --depth 3 --budget 100
$FB trace rain --direction out --relation observes
$FB infer rain --impact --budget 100
$FB reason --budget 100 --json
$FB unlink edge1
$FB query --kind observation --where '{"value":"15"}'
```

`relate`/`link` 创建边，`unlink` 将手工边写成 tombstone。`infer` 做有界的
逆向/对称/传递推导或影响遍历；`reason` 计算有界 RDFS/OWL 风格蕴含。
`path` 与 `trace` 是有预算的图遍历；URL 或固定对象引用用 `cite`。

### 6. 公式、渲染与检查

```sh
$FB eval '@rain.value * 2'
$FB render note
$FB read note --trace
$FB describe rain
$FB vocabulary --json
$FB check
```

FEL 是十进制算术和对象字段引用组成的受限语言，不是通用代码执行器。

### 7. 版本、快照、索引与恢复

```sh
$FB update rain 1 '{"value":"16"}' --reason correction
$FB edit note '15' '16' 1
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline
$FB revert rain 1 --expected 2
$FB delete rain --expected 2
$FB recover rain
$FB reindex
```

`expected` 应使用最近读到的 revision；冲突时重新读取并明确决定，不要强行覆盖。

`reindex` 重建文档路径索引，不改变 revision。Observation 的 `valid_time`
与 revision/snapshot 的 `--as-of` 不同；这些命令不会联网刷新外部数据。

### 8. 只读视图与 Connector

```sh
$FB discover revenue --view summary --limit 20 --budget 500 --json
$FB view-schema relation --json
$FB view-query relation --limit 20 --budget 100 --json
$FB connector-describe --json
$FB connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
```

视图和 Connector 结果是有边界的只读投影，不会自动写成事实。

### 9. 向量搜索与 RDF 导出

```sh
$FB semantic-search revenue --limit 20 --budget 100 --json
$FB rdf-export --json --namespace https://example.org/factbase/
$FB rdf-export --json --namespace https://example.org/factbase/ --include-body
```

向量搜索需要 embedding provider，只返回候选。Factbase 提供带可解释蕴含结果的有界 RDFLib/OWL-RL 与 RDFS 推理，不提供完整 OWL-DL、完整 SHACL 验证或 SPARQL 执行。RDF 导出是带 `losses` 的有限 Turtle；更广泛的标准处理交给外部工具。

### 10. 原子应用与呈现

```sh
$FB apply '{"operation":"put","params":{"type":"observation","name":"rain","content":{"value":"15"},"expected":0}}'
$FB present --help
$FB pdf --help
```

自动化前先用 help 核对 apply payload。

`present` 根据 output/context 模板呈现有界快照投影；`pdf` 检查 PDF 页或在
批准 digest 前复核映射 claim。OKF bundle 可这样操作：

```sh
$FB okf-catalog bundle/
$FB okf-import bundle/
$FB okf-export bundle/ --help
```

这些命令检查、导入或导出 OKF 元数据和源节点，不执行 Python 元数据。
`grep`、`glob`、`ls`、`tree` 是有界的虚拟文件浏览工具；`edit` 只在文本字段
或 Markdown 正文中替换一个唯一字面量。

## Python、扩展与验证

参见[架构图](docs/architecture_CN.md) · [English](docs/architecture.md)，了解 `Locator`/`ObjectRef` 模型和有意保留的分层边界。

Python 包名为 `factbase_cli`，CLI 与 SDK 共用 `Factbase`，详见 [SDK 中文参考](references/sdk_CN.md)。项目数据位于 `.factbase/facts.sqlite`。`.factbase/app.py` 扩展以当前用户权限运行，不是沙箱；审阅后执行 `fingerprint`/`trust`，排障用 `--safe`。

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest
ruff check src tests
ruff format --check src tests
cd ..
git diff --check
```

- [AGENTS.md](AGENTS.md) · [SKILL.md](SKILL.md)
- [语义契约](docs/semantic-contract_CN.md) · [English](docs/semantic-contract.md)
- [SDK 中文参考](references/sdk_CN.md) · [English](references/sdk.md)

## 文档索引

以下列出全部面向用户的维护文档；内部审计和架构评审记录不放入产品文档入口：

- [产品总览](docs/product-overview_CN.md) · [English](docs/product-overview.md)
- [API 参考](references/api-reference.md) · [CLI 中文教程](docs/cli-guide_CN.md)
- [中文架构](docs/architecture_CN.md) · [Architecture](docs/architecture.md)
- [中文语义契约](docs/semantic-contract_CN.md) · [Semantic contract](docs/semantic-contract.md)
- [中文金融研究案例](docs/financial-research-case-study_CN.md) · [English case study](docs/financial-research-case-study.md)
- [中文来源与证据指南](docs/source-evidence-guide_CN.md) · [Source and evidence guide](docs/source-evidence-guide.md)
- [知识方法论](docs/knowledge-methodology_CN.md)
- [Neo4j 对比](docs/comparison-neo4j.md) · [RDF 系统对比](docs/comparison-rdf-systems.md) · [Wikibase/Wikidata 对比](docs/comparison-wikibase-wikidata.md) · [本体对比](docs/ontology-comparisons.md)
- [SDK 中文参考](references/sdk_CN.md) · [Python SDK reference](references/sdk.md)
