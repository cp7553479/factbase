# 文档知识点审计

[English version](documentation-audit.md)

审计对象包括 `README.md`、`README_CN.md`、`AGENTS.md`、`SKILL.md`、SDK 参考、语义契约和 `fb-cli/README.md`。证据来自 `fb-cli/src/factbase_cli/`、`schema --json`、CLI help 与 `fb-cli/tests/`。

| 文档知识点 | 证据 | 状态 |
|---|---|---|
| 本地 SQLite revision store；Git 只是外部工具 | `project.py`、`store.py`、架构测试 | 正确 |
| 渐进披露；缺失摘要字段保持缺失 | `catalog.py`、`views.py`、`test_batch_f_views.py` | 正确 |
| `search` 默认精确，`--fuzzy` 显式启用 | `Factbase.search`、schema、`test_catalog.py` | 正确 |
| `semantic-search` 是可选、有预算的候选召回 | `semantic.py`、schema、架构测试 | 正确 |
| OKF `.md`/`.py` 扫描不执行 Python | `okf.py`、`test_okf_provider.py` | 正确 |
| `factbase://ID#REV` 是 Agent 引用 | `navigation.py`、架构测试 | 正确 |
| RDF 是有限 Turtle 导出，不是完整标准引擎 | `rdf.py`、schema、`test_batch_e_rdf.py` | 正确 |
| CLI 与 SDK 共用 `Factbase` 应用服务 | `project.py`、`cli.py` | 正确 |
| `edit`、动态 observation、视图、Connector 命令 | schema、各批次测试 | 已纳入教程 |
| 文档验证命令 | pytest、ruff、format、diff check、CLI smoke | 已纳入 AGENTS/README |

## 统一结论

搜索、发现和视图只返回已有的短字段；`read`/`fetch` 才是深读。Markdown 需要 YAML `type`，Python 需要字面量 `FACTBASE_ENTITY`/`ENTITY` 与 `id`，元数据扫描不执行 Python。向量搜索不写事实，Connector 只读且有预算，RDF 导出报告 `namespace`、`triple_count`、`losses`；Factbase 提供有界 RDFLib/OWL-RL 与 RDFS 推理。完整 OWL-DL、完整 SHACL 验证和 SPARQL 处理交给专用外部工具。所有命令示例以 `schema --json`、help、源码和测试为依据；未知参数不得从文档推断。