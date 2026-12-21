# Python SDK 参考

[English version](sdk.md) · [语义契约](../docs/semantic-contract_CN.md)

`fb-cli` 提供 `factbase_cli` Python 包。CLI 与 SDK 共用 `Factbase` 应用服务；标记 `@operation` 的方法定义公开操作。`Factbase.get` 读取存储对象，`Factbase.read` 按快照读取并渲染；写入保留 `id`，并用 `rev` 做乐观并发检查。

核心对象可参考：`Entity`、`Relation`、`ObjectRef`、`Factbase`。`ObjectRef(id)` 跟随快照，`ObjectRef(id, rev)` 固定修订。实体 `content_hash` 只描述规范化知识内容，文件资源的 `sha256` 只描述原始字节；精确值拒绝 `float`。

`search` 默认精确匹配，`fuzzy=True` 才启用模糊匹配。`discover`、`view_schema`、`view_query` 提供只读 bounded 视图；列表只返回存在的短字段，正文要通过 `read` 或 `fetch` 明确深读。OKF 同目录扫描 `.md` 与 `.py`：Markdown 需要 YAML `type`，Python 需要字面量 `FACTBASE_ENTITY`/`ENTITY` 和 `id`，扫描不执行 Python。稳定引用为 `factbase://ID#REV`。

扩展位于 `.factbase/app.py`，以当前用户权限运行，未提供沙箱隔离；审阅后执行 `fingerprint` 和 `trust DIGEST`，源码变化会使信任失效，排障可用 `--safe`。`resource` 登记文件，`fetch` 受 `max_bytes` 限制。`semantic-search` 只做有预算的候选召回；Connector 只读且不会自动写入事实。`observe` 与 `derive_observation` 区分原始和派生观测；`as_of` 选择修订/快照，不等同于 `valid_time`。`rdf_export` 输出有限 Turtle 和损失报告，不是完整 RDF/OWL/SHACL/SPARQL 引擎。

精确签名以 `factbase schema --json` 和对应 `--help` 为准。