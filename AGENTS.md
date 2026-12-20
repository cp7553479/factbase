# Factbase 开发约定

本文件约束在本仓库修改代码、测试和文档的 agent。用户用法见 `README.md`，Agent 操作语义见 `skills/factbase/SKILL.md`。研究项目数据属于独立项目目录，不要把研究数据、`.factbase/` 或生成的 SQLite 文件混入源码仓库。

## 代码与入口

- `skills/factbase/fb-cli/` 是独立的 `factbase-cli` Python package，导入包为 `factbase_cli`，命令为 `factbase`；Skill 顶层入口代理其内置源码。
- `skills/factbase/bin/factbase` 通过 `PYTHONPATH` 启动内置 package；验证 Skill 时使用这个入口并明确选择 Python 3.11+。
- `store.py` 管身份、修订和 SQLite；`entity.py` 定义 `Entity`、`Relation`、`Content`、`ObjectRef`；`application.py` 定义 `.factbase/app.py` 的 `Application` / `Registry` 协议；`local.py` 加载实例模块并计算指纹。
- `catalog.py` 是检索协议，`navigation.py` 是虚拟目录，`graph.py` 是关系遍历，`rules.py` 是谓词与推导，`fel.py` 是公式，`templates.py` / `views.py` 是投影和渲染，`okf.py` 是 Markdown 头和 OKF bundle，`documents.py` 是 PDF 适配器。
- `tests/` 按协议组织：项目操作看 `test_project.py`，图和对象看 `test_objects.py`，检索和模板看 `test_cms.py`，扩展信任边界看 `test_application.py`，类型、公式和检索细节看 `test_entities.py`、`test_contract.py`、`test_catalog.py`。

## 不可破坏的边界

- 所有写入必须经过 `dispatch` 的统一事务。`before_commit` 拒绝必须回滚；`after_commit` 异常抛出 `CommittedError`，退出码为 3，数据已经提交。不要直接绕过事务写库。
- 写操作使用 `expected` 修订号；冲突报告 `revision conflict` 并保留现状。`entity_write=True` 的操作返回前会读回核对，失败报告 `readback mismatch`。新增写操作沿用这两套机制。
- 检索结果要保留 `items`、`total`、`truncated`、`next_offset`、`missing`、`unindexed` 和可复读的 `ref`。图遍历必须去重、防环，并标注预算截断与缺失。
- `KnowledgeObject` 同时约束实体和关系；关系端点使用 `ObjectRef`，可以固定修订。金额和精确数值用 `Decimal` 或十进制字符串，拒绝 `float`。
- 模板只读取快照公开数据，不执行代码。实例扩展以当前用户权限运行，不是沙箱；通过 `fingerprint` / `trust` 显式启用，`--safe` 只运行核心能力。

## 验证

- Python 行为变更至少运行 `.venv/bin/pytest`；当前解释器没有 pip 时，用 `uv pip install --python .venv/bin/python '.[dev,pdf]'` 安装依赖。检索、分类、来源或模板变更重点运行 `tests/test_cms.py`；图、内容协议、引用或固定版本变更重点运行 `tests/test_objects.py`。
- 修改 Skill 入口或 `skills/factbase/fb-cli/` 后，使用实际 Python 3.11+ 路径运行：`PYTHON=/path/to/python3.11 skills/factbase/bin/factbase --help`。在临时目录实际验证 `init`、写入和读回；不要用系统 Python 3.9 代替。
- 修改 `Project` 命令签名或 `SKILL.md` 参数时，同步检查 README 和 `skills/factbase/references/sdk.md`，并在干净目录按 README 的 Skill 入口示例运行。
- 文档变更至少检查 Markdown 结构和命令示例；交付前运行 `git diff --check`、查看 `git diff` 与 `git status`，只保留本任务所需改动。

## 交付边界

不提交或推送未经要求的变更，不绕过评审宣称已发布。报告实际运行的命令和结果；失败、依赖缺失或未验证部分必须明确说明。
