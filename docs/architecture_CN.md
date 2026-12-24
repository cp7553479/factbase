# Factbase 架构

[English](architecture.md) · [操作契约](../references/api-reference.md) · [SDK](../references/sdk_CN.md)

Factbase 用稳定的节点 ID 绑定项目文件，也允许节点直接保存结构化记录。主语和宾语通过谓词连接。CLI 和 Python SDK 共用 `Factbase` 操作。

## 数据归属与身份

| 数据 | 存放位置 | 生命周期 |
| --- | --- | --- |
| Markdown 头部与正文、Python 声明与代码 | 项目文件 | 原位编辑，可自行使用 Git 跟踪 |
| 节点元数据、内容、文件哈希、证据引用 | `Store` 管理的 `.factbase/facts.sqlite` | 追加不可变修订，删除时写入墓碑 |
| 显式写入的主语、谓词、宾语三元组 | 绑定同一 SQLite 连接的 RDFLib `Graph` | 当前集合，由 `add` 和 `remove` 改变 |
| 节点当前版本、路径与别名查找、全文和可选向量索引 | 查询投影 | 可从对应数据派生 |

请将数据库和项目文件一起备份。重新扫描文件无法恢复关系、结构化记录或节点历史。Store 要求 SQLite 的 `user_version` 为 8，唯一索引 `nodes.path` 存放按文件系统规则匹配的路径键。结构 7 无法保证这一含义，Store 会在恢复日志或写入前拒绝打开。请保留原库，如需新建项目请另选目录。程序不会自动迁移。

Python 中的 `Entity` 表示节点，`ObjectRef` 指向节点并可固定修订。固定引用写作 `factbase://ID#REV`。名称、别名、文件路径和 Provider 参数不会改变节点身份。内容哈希描述规范化内容，文件 SHA-256 单独校验原始字节。

## 原位登记

`register` 接受项目内规范相对路径，文件可以是 Markdown 或含字面量 `FACTBASE_ENTITY` 声明的 Python。目录登记需要 `--recursive`。扫描会跳过普通辅助脚本、运行时目录和符号链接。已登记的 Python 实体如果声明缺失或无效，整批登记都会失败。

登记时读取文件并静态解析元数据，将文件声明和参数指定的 ID 与路径归属核对。修订保留磁盘上的真实路径，路径索引按所在目录的大小写规则匹配。同一路径只能绑定一个 ID。新文件未指定 ID 时使用去掉扩展名的文件名。

Markdown 头部和 `FACTBASE_ENTITY` 只用 `type` 声明类型。顶层出现 `kind` 时，即使传入覆盖参数也会拒绝登记。`type` 参数仅覆盖本次登记，省略时采用文件当前声明。两者都要求精确匹配类型 ID。若当前节点或其他普通节点占用 ID `entity`，显式指定或声明 `entity` 会失败。只有未传参数且文件未声明类型时，默认类型才可自动改用 `type:entity`。

显式 `expected` 要求修订匹配，其中零表示仅创建。省略时使用 `BEGIN IMMEDIATE` 锁定的当前状态。文件字节、实际类型 ID 和有效元数据均未改变时，节点修订和固定的类型修订都保持不变。例如，回填登记返回的 `type:entity` 再省略该参数，只要实际类型相同，就沿用原绑定。Store 在提交前核对原始字节，登记过程不会改写文件。

`Store.plan` 确定 ID、路径、类型、修订和节点自身的本体约束。它同时规划缺失的隐式类型，要求根类型满足自己的定义，并在事务内保留已规划路径。登记目录时，`Store.plan_batch` 先解析批内声明的类型及父类型，再处理依赖它们的实体。同一批文件共用每个缺失类型的计划。

`register` 先规划整批输入，再进入策略钩子和中间件。普通 `put` 在中间件内处理输入。内容处理器返回后，才校验它提供的字段终值。嵌套写入共享会话，复用已创建的类型，拒绝已被嵌套操作改写的过期计划。回调结束后，分发层逐个核对登记结果和会话中的当前修订，扩展原样返回的登记结果也会参与核对。回调修改或删除任一成员时整批回滚。

## 关系图

`Store.session` 提供 `store.graph`，由 `persistence.triples.SQLite` 为 RDFLib `Graph` 提供存储。每个词项都是由 Factbase ID 生成的 `URIRef`。用 `uri(id)` 绑定词项，`None` 表示该位置不限，`key(term)` 取回 ID。遍历投影可用 `reasoning.graph.authored(store, subject=..., predicate=..., object=...)` 获取匹配的边。历史视图的 SQLite 适配器返回空图，四个图查询及其嵌套调用都遵循这一规则。

`triples` 以主语、谓词、宾语为联合主键去重，另有以谓词和宾语开头的两个覆盖索引。过滤查询和删除直接将已知位置绑定到 SQL。读取操作直接调用 `Graph.triples`、`subjects`、`predicates` 和 `objects`。后三者返回去重 ID。分页多读一项即可确定 `truncated` 和 `next_offset`。

扩展策略和谓词节点的端点约束同时生效。域和值域要求的每个类型 ID 都必须出现在对应端点固定的类型及其父类型 ID 中。仅显示名称相同不能满足约束。写入与 `check` 共用同一套规则。

重新登记文件不改变图中的关系。删除节点前，先移除以它为主语或宾语的三元组。三元组没有独立 ID、修订、载荷或端点版本。需要保存日期、数值、置信度或证据时，将主张写成节点，再用 ID 连接相关节点。文档链接、固定证据引用、类型引用与 FEL 依赖在遍历时计算，不会写入三元组表。

## 事务边界

1. `OperationSpec` 提供分发、schema 和 CLI 共用的处理器、签名、模式与说明。`write` 属性由模式决定。
2. 分发层开启一个 SQLite 会话。按当前 ID 和路径查找时使用索引。历史读取按指定边界选择节点修订，不刷新 Provider。
3. `Store.commit` 追加有变化的节点修订，读回插入的载荷并更新定位和全文索引。受管 Markdown 修改使用暂存、原子替换和恢复日志。RDFLib 在同一会话连接中增删关系。
4. 写入按变更范围检查约束，首错即停。`check` 全量检查并收集多项独立诊断。即使调用者捕获了嵌套写入的异常，外层事务仍会回滚。只有会话拥有提交权。提交后钩子失败时抛出携带已提交结果的 `CommittedError`。

源码位于 `fb-cli/src/factbase_cli/`。`runtime/` 负责分发，`operations/` 实现业务操作，`store.py` 与 `persistence/` 负责存储，`reasoning/` 负责约束、遍历和 FEL，`projections/` 负责检索与展示，`integrations/` 处理文档、Python 实体、模板与 RDF 导出。

## 读取与扩展

`ls` 浏览目录。`find` 默认匹配已存元数据，先筛选、排序和去重，再分页。可选向量召回只采纳当前修订。`full-text-search` 返回文档片段。`find` 的 fulltext 和 hybrid 模式复用文本定位，只显示位置。

命中节点带元数据、自定义属性和独立的背景边分页。投影先按主语索引读取出边，再按宾语索引读取入边，自环只列一次。`triples` 把命中边放在 `items`，把端点放在 `nodes`。`predicates` 按过滤条件统计不同主语和宾语的数量。`trace` 广度优先遍历，`path` 只返回最短路径。

只有实时 `read` 才会执行 Python 实体。它先校验参数对象和执行预算，再将经过 Store 哈希校验的文件字节交给子进程。原始读取、历史读取和字段摘录都不执行实体。安全模式拒绝执行。详见 [Python 实体](../references/python-entities.md)。

受信任扩展使用本机权限。Connector 只提供有界、只读投影。证据记录可定位的原文，来源评估由消费项目负责。外部推理及 HTTP、MCP、SPARQL、OWL、SHACL 服务由宿主或扩展提供。
