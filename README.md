# Factbase

Factbase 是一个版本化的项目知识库：资料仍可保存为普通 Markdown 或项目文件，实体、关系、证据和公式则拥有稳定 ID。每次写入都会产生修订，读取可以带上来源、引用和计算轨迹。

## 从 Skill 入口开始

要求 Python 3.11+。在 Factbase checkout 中，Skill 入口会通过 `PYTHONPATH` 运行内置的 `skills/factbase/fb-cli/src/factbase_cli` package，不需要先全局安装：

```sh
cd /path/to/factbase
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase --help
mkdir /tmp/factbase-demo && cd /tmp/factbase-demo
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase init
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase write rain --data '{"value":15}'
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase write note --path notes/rain.md --body '降水量：`= @rain.value` mm'
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase read note
PYTHON=/opt/homebrew/bin/python3.11 skills/factbase/bin/factbase check
```

也可以独立安装 CLI package：`python -m pip install ./skills/factbase/fb-cli`；发行包名是 `factbase-cli`，导入包是 `factbase_cli`，命令仍为 `factbase`。

实际使用时可将 `PYTHON` 换成任意 Python 3.11+ 路径。也可以把 `skills/factbase/bin` 加入 `PATH`，但仍要设置 `PYTHON` 指向 Python 3.11+；`--project DIR` 可为每条命令指定研究项目，默认使用当前目录。

`write --data` 保存结构化内容；`--path` 与 `--body` 登记 Markdown 文件。读取不会隐式同步外部文件。`read --json` 适合程序，`read --trace` 展开公式、来源和版本。

## 资料、检索和关系

已有资料可以登记或导入：

```sh
factbase sync --directory notes
factbase resource reports/source.pdf
factbase import-text transcript.txt --capture --source interview
```

常用检索：

```sh
factbase search 降水量 --limit 20
factbase grep '降水量' --pattern '**/*.md' --context 1
factbase find --kind report
factbase query --where '{"value":15}'
factbase read '@rain#1' --json
```

`search` 按名称、ID、路径和正文排序；`grep` 匹配文件行；`find` 支持类型、字段、路径和出边过滤；`query` 做精确字段过滤。检索结果带 `ref`，分页时检查 `total`、`truncated`、`next_offset`、`missing` 和 `unindexed`。`ls`、`tree`、`glob` 用于浏览虚拟文件和对象目录。

实体和关系都有自己的 ID。关系可用 `relate` 或 `link` 写入，用 `path`、`trace`、`infer` 查询图：

```sh
factbase write station --data '{}'
factbase relate edge1 observes rain station
factbase trace rain --direction in
factbase path rain station
```

关系端点可以用 `--source-rev` 和 `--target-rev` 固定到历史修订；遍历结果可能因 `--depth`、`--limit` 或 `--budget` 截断，必须检查返回的诊断信息。

## 证据、修订和恢复

引用独立来源或固定对象时使用 `cite`：

```sh
factbase cite '@rain#1' --id proof --locator '{"offset":0,"quote":"15"}'
factbase cite https://example.test/report --metadata '{"collector":"analyst"}'
```

`locator` 可记录字段、行、页、偏移和引文；每次采集是独立证据记录。PDF、Markdown 和结构化事实可以分别登记，再用关系表达表示或派生关系。

写回必须使用从读取结果得到的预期修订：

```sh
factbase update note 1 '{"body":"复核后的正文"}' --reason 复核
factbase history note
factbase diff note 1 2
factbase revert note 1 --expected 2
factbase delete note --expected 2
factbase recover note --expected 3
```

版本不匹配会拒绝写入；成功后应按 ID 读回核对。`@ID#REV`、`--rev` 和 `--as-of` 用于复读历史状态，`snapshot NAME` 可命名当前提交边界。

## Markdown、公式和 Python API

Markdown 可以用 YAML 头声明 ID、类型和关系：

```markdown
---
id: monthly
type: report
title: 月报
relations:
  observes: [rain]
---

降水量：`= @rain.value` mm。
```

`render ID` 只计算正文不修改源文件；`eval` 计算单个 FEL 表达式；`read --raw` 读取原文，`read --trace` 读取计算和证据轨迹。金额和精确小数使用十进制字符串，不要用浮点数。

Python API 与 CLI 使用同一个 `Project` 操作层：

```python
from factbase import Entity, Project

project = Project(".", actor="analyst")
project.init()
project.save(Entity("降水", "measurement", {"value": "12.5"}, id="rain"))
result = project.read("rain", trace=True)
print(result.entity.id, result.entity.content.value)
```

命令签名和参数以运行时为准：`factbase schema --json`；核心操作定义在 `skills/factbase/fb-cli/src/factbase_cli/project.py`。仓库顶层 `src/factbase` 仍是可安装 Python API；CLI package 是独立分发单元。

## 扩展和安全边界

项目扩展放在 `.factbase/app.py`，用 `Application` 和 `Registry` 注册类型、解析器、校验器、视图或命令。展示模板放在 `.factbase/templates/`：`output/TYPE.md` 面向人，`context/TYPE.md` 面向 Agent。模板只读取快照公开数据，不执行代码。

扩展不是沙箱，以当前用户权限运行。启用前审阅入口、导入链和依赖，再运行 `factbase fingerprint` 并用 `factbase trust DIGEST` 明确信任；代码变化后重新核对。扩展失效或不可信时，用 `factbase --safe read ID --raw` 读取核心原文。

PDF 支持是可选依赖：

```sh
python -m pip install '.[pdf]'
factbase pdf report.pdf --pages
factbase pdf report.pdf --mapping rules.yaml
factbase pdf report.pdf --mapping rules.yaml --apply DIGEST
```

`--apply` 只接受预览返回的 digest，并在写入前核对 PDF 未变化。

## 验证和进一步阅读

```sh
python -m pip install '.[dev,pdf]'
pytest
ruff check src tests
ruff format --check src tests
git diff --check
```

- `skills/factbase/SKILL.md`：Agent 使用入口、检索、证据、写回和扩展指南。
- `skills/factbase/references/sdk.md`：扩展 SDK 参考。
- `tests/`：可运行的协议和用例。
