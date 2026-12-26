# Python SDK 入门

[English](README.md) · [公开操作参数](api-reference.md#public-operations) · [Agent 工作流](../../SKILL.md#workflow)

按[安装指南](../../README_CN.md#安装)准备 Python 3.11 或更高版本。将任一篇的完整代码块保存为脚本，用安装了 `fb-cli` 的解释器运行。每篇独立创建并清理临时库，演示数据只在块内使用。

```python
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase demo ") as root:
    kb = Factbase(root)
    note = kb.write({"value": {"color": "red"}}, id="card", rdfs_label="色卡", rdf_type="sample").entity
    print(kb.read(note.id, rev=note.rev).entity.value["color"])
```

输出 `red`。普通写入和整条读取返回 `KnowledgeResult`，用 `.entity` 取节点。上例指定了写入返回的修订号。只传 ID 会读当前修订。接入已有库前先确认根目录，构造 `Factbase(root)` 就可能创建存储。

## 按任务选指南

| 你要做什么 | 从哪里开始 |
| --- | --- |
| 打开已有库、新建项目或了解可用命令 | [项目初始化与能力发现](project.md) · `init`、`schema` |
| 登记文件、写记录、改正文或删除节点 | [实体写入与修订](writing.md) · `register`、`write`、`delete` |
| 从目录、名称或关键词找到原文，按需执行 Python | [检索与读取](reading.md) · `ls`、`find`、`resolve`、`read` |
| 查谁提到谁、连接对象或追踪路径 | [有向关系与引用](relations.md) · `add`、`remove`、`triples`、`path`、`trace`、`cite`、`references` |
| 给记录固定来源或核查历史 | [引用、来源与核查](references.md) · `write`、`references`、`log`、`check` |

## 接入应用

SDK 与 CLI 共用操作规格、项目文件和 `.factbase/facts.sqlite`。每个公开操作既是一个 CLI 命令，也是同名 Python 方法，参数、默认值、结果和错误一致，见[操作参考](api-reference.md)。备份时保留文件和数据库，后者保存修订、结构化记录和当前关系图。

扩展用 `tx.call` 在同一连接和事务中调用操作，嵌套读取沿用事务快照。嵌套写入失败即使被捕获也会使事务回滚。直接返回登记结果可保留回调后的整批修订核对。遇到 `CommittedError` 时写入已提交，先查看异常的 `.result` 和 `.errors`。详见[事务边界](../../docs/architecture_CN.md#事务边界)。

HTTP 或 MCP 宿主复用同一应用服务，负责传输、认证、权限、生命周期和部署。转换输入输出时保留操作名、修订检查、预算、缺失字段、分页诊断与提交读回语义。参见[扩展与适配器](extensions-and-adapters.md)、[页面服务](../projects/web-server.md)和[语义契约](../../docs/semantic-contract_CN.md)。
