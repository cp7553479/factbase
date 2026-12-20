# Factbase 开发约定

本仓库本身就是一个 Skill，不是一个必须嵌入其他产品的服务。`SKILL.md` 面向使用 Factbase 的 Agent，`bin/factbase` 是可执行入口，`fb-cli/` 是底层 CLI 与 Python API，研究数据应放在独立的项目目录，不进源码仓库。

Factbase 是支持实体、关系、文件和公式的本地知识库；每次编辑都留下可追踪的版本历史。保持 `history`、`diff`、`snapshot`、`revert` 和 `expected revision` 语义，不把系统描述成过度复杂的不可变事实数据库或完整 provenance 图。来源与证据是可选的普通关联；标准映射、Connector 和外部查询结果不得改变这一核心定位。

## 架构边界

### 底层 CLI 与 Python API

底层负责稳定、可组合、可测试的知识操作：对象与关系模型、追加式修订、文件登记、查询、图遍历、FEL 计算、事务、序列化和读回校验。`Project` 的 `@operation` 方法同时是 CLI 子命令和 Python API；新增操作先在 `project.py` 定义，再由 `cli.py` 按 schema 适配。CLI 负责参数解析、JSON 输入输出和退出码，不在 CLI 层复制领域逻辑。

- [bin/factbase](bin/factbase)：设置 `PYTHONPATH` 后执行 `python -m factbase_cli.cli`；`PYTHON` 指定解释器。
- [fb-cli/src/factbase_cli/project.py](fb-cli/src/factbase_cli/project.py)：公共操作层和参数签名。
- [fb-cli/src/factbase_cli/cli.py](fb-cli/src/factbase_cli/cli.py)：CLI 适配、输入输出、退出码。
- [fb-cli/src/factbase_cli/store.py](fb-cli/src/factbase_cli/store.py)：SQLite 修订、快照、写入日志和原子文件替换。
- [fb-cli/src/factbase_cli/entity.py](fb-cli/src/factbase_cli/entity.py)：实体、关系、内容、事实和对象引用。
- [fb-cli/src/factbase_cli/application.py](fb-cli/src/factbase_cli/application.py)：应用扩展、事务、指纹和信任。
- [fb-cli/src/factbase_cli/local.py](fb-cli/src/factbase_cli/local.py)：项目扩展和模板加载。
- 其他模块按职责分工：`catalog.py` 检索，`navigation.py` 路径与引用，`graph.py` 图，`rules.py` 谓词约束，`ontology.py` 类型，`fel.py` 公式，`templates.py` 模板，`views.py` 视图，`okf.py` Markdown/OKF，`records.py` 证据定位，`documents.py` 文档提取。

底层不依赖 Git 的存在、命令或内部对象。不要把提交、分支、远程、工作树状态塞进实体版本协议；如果调用方使用 Git，它只是外部协作工具。底层也不把“来源”“证据”或“评审”做成所有实体必须经过的专用框架：它们是可选的领域对象/注解和辅助关系，不能阻止没有这些字段的普通知识对象工作。

### Skill 与模板

Skill 负责把底层能力组织成 Agent 可执行的工作流、命令解释、默认选择和安全提示；它不应重新实现存储、修订或公式语义。模板负责展示和输入体验，只读取公开快照数据、替换内容，不执行代码，也不定义底层身份、版本或一致性规则。

当 CLI 能力和 Skill 说明重复时，CLI/API 的实际 schema 是行为真相，`SKILL.md` 与 README 只解释如何使用，并在命令签名变化时同步。不要为了一个展示需求向底层加入只属于某个 Skill 的状态。

### 渐进式披露与轻量标准映射

检索先返回实体已有的 `name`、可选 `summary`、稳定 `id`/`type`/`ref` 等摘要字段；字段缺失或为空时省略，不要用默认值伪造字段，也不要在搜索结果中读取或复制长正文。Agent 只有在选定单实体后才调用 `read`（必要时再用 `--field`、分页或 `fetch`）取得具体内容，以控制上下文长度。载体通过可扩展的 representation/codec 协议登记，不能把实体硬编码为 Markdown、PDF 或图片，也不得为适配本体而压成纯文本。

本体层只承诺可互操作的轻量映射：实体/关系可映射 RDF 资源与三元组，`type`/字段对应 RDFS/OWL 类和属性，类型及谓词约束对应 SHACL 的 domain/range 语义，证据与采集记录可对应 PROV-O，`search`/`find`/`query` 提供受限的 SPARQL 风格查找能力。Factbase 不声称是完整 RDF/OWL 推理器、SHACL 验证器、PROV 运行时或 SPARQL 引擎；不为标准兼容引入重量级依赖。

## 编程取舍

优先选择清楚的数据模型、窄接口、可读错误和可验证的不变量，而不是层层防御、隐式魔法或提前抽象。错误应在最接近原因的位置报告，并携带足够上下文；不要静默吞错、猜测用户意图或把不兼容输入自动“修好”。对确实可以继续的非关键诊断，可保留原文并报告 warning；错误宽容不等于错误隐瞒。

公式语言保持受限、可解释、无任意代码执行。类型、单位、期间和维度不兼容时明确拒绝，不自动换算。复杂功能只有在已有对象模型和实际用例要求时才加入；不要用通用工作流、强制审计或专用来源框架包装简单事实。

## 数据不变量

- 所有写入走 `Project.dispatch` 的统一事务：middleware → `before_commit` → 本体与图审计 → 序列化 → 读回核对 → 提交。拒绝必须回滚；`after_commit` 异常包装为 `CommittedError`，退出码为 3，数据可能已提交。
- 修订只追加。`expected` 与当前修订不一致时报 `revision conflict` 并保留现状；删除写墓碑，恢复产生新修订；SQLite 触发器拒绝 UPDATE/DELETE。
- 实体写入返回前读回核对，不一致报告 `readback mismatch`。
- 实体内容哈希与文件哈希严格分离：实体内容哈希针对规范化后的知识内容，用于内容一致性/去重；文件哈希针对某个文件的原始字节，用于文件校验。不要让文件格式化、路径或文件元数据改变被误当成实体语义，也不要用实体哈希替代文件校验。
- 关系端点用 `ObjectRef`；金额和精确数值用 `Decimal` 或十进制字符串，拒绝 `float`。
- 检索返回 `items`、`total`、`truncated`、`next_offset`、`missing`、`unindexed` 和可复读的 `ref`；图遍历去重、防环并报告预算截断与缺失。
- 评论、评审和人工判断是可选注解。它们可以引用实体或修订，但不改变实体的核心内容，也不应成为所有写入的前置门槛。
- 模板只读快照公开数据，不执行代码。扩展以当前用户权限运行，不是沙箱；启用前必须 `fingerprint` 并显式 `trust`，源码改变后信任失效。`--safe` 跳过扩展。

## 防回归：本轮纠正过的架构错误

以下规则来自本轮曾经出现、现已纠正的方向；修改时不得重新引入：

1. **不要把 Factbase 绑定 Git。** 知识修订是 Factbase 自己的对象历史，不能要求 Git 仓库、提交或分支才能运行。
2. **不要建立来源/证据专用的强制框架。** 来源和证据用于追溯，但不是每种知识的必经流程；无来源的定义、推导和人工记录必须仍然可表达。
3. **不要过度防御。** 不要用重复校验、复杂权限层或泛化的失败保护掩盖简单模型问题；保留必要的不变量，其他错误给出直接诊断。
4. **不要混淆实体内容哈希与文件哈希。** 内容身份、文件字节校验和路径表示是不同概念，接口和文档必须分别命名、分别计算。
5. **不要把评论/评审当成核心事实。** 评论和评审是可选注解，不得成为实体写入或读取的隐含必需字段，也不得改变事实本体的语义。
6. **不要让模板或 Skill 反向污染底层模型。** 展示偏好、Agent 流程和项目约定应留在 Skill/模板层；只有跨场景、可测试的知识操作才进入 CLI/API。

不要在仓库根新增 `src/`、`pyproject.toml` 或第二个包入口；根目录只放 Skill 文档、入口脚本和 `fb-cli/`。

## 验证

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest
ruff check src tests && ruff format --check src tests
```

`pytest` 全部通过才算完成。改 `application.py`/`local.py` 重点运行 `test_application.py`、`test_contract.py`；改实体或公式重点运行 `test_objects.py`、`test_cms.py`。改 `@operation` 签名或退出码时，从仓库根用已装好依赖的 3.11+ 解释器运行 `PYTHON=.venv/bin/python bin/factbase <命令> --help`。文档变更至少运行 `git diff --check`；命令或行为变化还要同步 [README.md](README.md)、[SKILL.md](SKILL.md) 和 [references/sdk.md](references/sdk.md)。

## 交付

不提交、不推送；提交和发布由主人决定。交付时报告改动文件、实际运行的验证命令和结果，以及未验证或依赖缺失的部分。
