# Factbase

`Entity` 和 `Relation` 遵循同一 `KnowledgeObject` 协议，按稳定 ID 读取、修订、删除和恢复。实体可重名，关系可重边。每个项目的 `.factbase/facts.sqlite` 保存不可变修订，`entities` 视图列出当前 ID、名称、类型与类型版本、路径、格式、哈希和删除状态。数值、记录、表达式直接存入 SQLite，文档和资源保留原文件。

使用 Python 3.11+，在源码目录执行 `python -m pip install .`；PDF 适配器用 `python -m pip install '.[pdf]'`。每次操作指定项目根目录。新项目使用 SQLite schema 5，打开其他版本会报告 `invalid schema`。旧库保持原样；没有就地升级或旧边格式兼容层。在新目录初始化并从原始材料重新导入，历史修订留在原库。

## 浏览、检索与修改

在空目录执行：

```sh
factbase init
factbase write log1 --path notes/rain.md --body '北站降水量 15 mm'
factbase ls files
factbase tree files --depth 2
factbase glob '**/*.md' --json
factbase grep '降水量 [0-9]+' --regex --context 1 --pattern 'notes/*.md' --json
factbase search 北站 --json
factbase read '@log1#1' --field body --line 1 --count 1 --json
factbase edit notes/rain.md 15 16 1 --reason 复核
factbase read '@log1#2' --raw --json
factbase cite '@log1#1' --id proof1 --locator '{"offset":6,"quote":"15","line":1}'
factbase put 初测 observation '{"value":"15"}' --id obs --evidence '["proof1"]'
factbase find --kind observation --where '{"value":"15"}' --relation evidence --target proof1
factbase present obs --channel context --json
factbase check
```

`ls` 默认一层，`tree` 默认三层，`--depth` 只计目录层级。`files` 展示登记路径，`types` 按类型分组，`topics` 沿主题下钻，`entities` 和 `relations` 按 ID 列出对象、字段和 `@证据ID`，`views` 提供视图入口。可直接 `read entities/obs/value` 或 `read views/evidence/obs`。用 `path` 匹配原始路径，`virtual` 从虚拟根定位。例如 `a.md` 与 `files/a.md` 同时存在时，裸 `files/a.md` 有歧义，读写均拒绝；分别用 `/files/a.md`、`/files/files/a.md`。只有 `ref` 绑定对象和修订，写回用 `@ID#REV`。

`glob` 的 `**` 匹配任意层目录。`grep` 按行区分大小写，默认字面匹配；正则限 256 字符，禁用 `{` 和 `(?`，每行限 20 ms、整次匹配限 2 秒。`search` 忽略大小写，每个对象保留最佳命中，名称、ID、路径优先于正文。`find` 使用精确字段和出边筛选。用 `--offset`、`--limit` 翻页，检查 `items`、`total`、`truncated`、`next_offset`。全文命中含 `ref`、`path`、`snippet`、`field`、`line` 和 PDF `page`。以 `ref` 和这些定位参数执行 `read`，页行从 1 开始。`edit` 要求旧文本唯一匹配且版本一致。

新库随事务更新 SQLite FTS5 trigram 索引，既有 schema 5 库用 `reindex` 建立。短词、正则、历史快照和无 FTS5 的环境扫描修订。缺少模块或分词器时仍可写入；发生写入后恢复依赖并运行 `reindex` 才重新启用索引。检索及读回 PDF 文本层均需 PDF 适配器；空白页、未支持格式和缺失资源见 `unindexed`。历史二进制按哈希核对，索引不替代原件。向量检索和 AI 摘要可作为实例扩展。

## 来源与主题

实体与关系都有 `name`、`type`、`content`，用 `relate ... --name 名称` 命名关系。业务类型独立于文件格式和存储位置。将 PDF 与 Markdown 分别登记为实体，从原件到表示用 `has_representation`，从派生稿到原件用 `derived_from`，各自保留版本。

实体或关系被引用时就是来源。`cite URL` 或 `cite '@ID#REV'` 为每次采集创建独立证据，`--metadata` 记录采集者等信息，`--locator` 保存页、行、列、字段、片段等。字符偏移 `offset` 从 0 开始；内部原文的 `quote` 与 `offset` 一起核验。URL 只登记，不联网；`verified=false` 表示未经引文核验。`--evidence` 可传多个证据 ID。`import-text FILE --capture` 分开保留同内容的多次采集，默认按内容和来源去重。

`type` 的 `extends` 定义继承，`predicate` 定义端点约束。另建 `topic` 实体，用 `broader` 从子主题指向父主题，`narrower` 方向相反；用 `topic` 从对象指向主题。多条分类路径共享对象 ID。`alias` 从别名对象指向目标，`related` 连接相关对象。层级环使事务回滚，`check` 分列错误和警告。

## 草稿与展示

`draft TYPE` 或 `draft TYPE --relation` 生成创建草稿。补全 `params` 后将整个 JSON 传给 `apply`，经 `put` 或 `relate` 同一事务校验。`present ID --view overview` 用快照投影生成展示，`--channel context` 生成 Agent 上下文。返回 `text`、对象引用、组件版本与模板指纹。

实例目录 `.factbase/templates/` 下，`input/TYPE.json` 提供参数默认值，`output/TYPE.md`、`context/TYPE.md` 用 `{{name}}`、`{{content.value}}`、`{{rows}}`、`{{provenance}}` 等公开数据。`--template NAME` 精确指定文件名主干；省略时依次选择本类型、广度优先的祖先、`default`、内置模板。模板只替换数据，不执行代码；`--safe` 只用内置模板。历史对象按当次选择的模板呈现，可用返回指纹识别模板变更。

## Python 知识对象

在空目录执行：

```python
from dataclasses import replace
from decimal import Decimal
from factbase import Content, Entity, Project

kb = Project(".")
kb.init()
kind = kb.save(Entity("读数", "type", {
    "fields": {"value": {"meaning": "降水量（毫米）", "type": "decimal", "required": True}}
}, id="measurement")).entity
rain = kb.save(Entity("北站", kind, Decimal("12.5"), id="rain")).entity
kb.save(Entity("估计值", "formula", Content(expression="@rain.value * 2"), id="estimate"))
kb.save(replace(rain, content=Decimal("13")))
assert kb.eval("@estimate.value")["value"] == "26"
assert kb.eval("@estimate#1.value")["value"] == "25.0"
print(kb.describe("rain", rev=1))
```

完整对象读写共用 `KnowledgeResult`。用 `kb.get(id).entity` 取得实体或关系，`kb.save(entity)` 按 `entity.rev` 检查并发更新。`query` 返回语义摘要，`search` 和分行读取返回分页对象，历史和类型定义用 `content` 表达内容。显式诊断 `read ID --diagnostics --json` 才展开 `diagnostics.storage`。

`put NAME TYPE CONTENT` 与 `kb.put` 共用参数，例如 `factbase put 温度 reading '{"value":21}'`。`Content` 通过 `value_type` 表达值类型，`expression` 保存 FEL，`format` 指定格式，`path` 选择文件介质。记录的 `title`、`type`、`relations`、`value_type`、`content_format` 和 `expression` 由实体及内容参数提供。

`fact` 与其他业务类型一样，按项目需要声明字段。`Entity("观测", "fact", True)` 可直接保存。使用 `Fact("降水量", "north", 20, "May", "mm", ["proof"], qualifiers={"scope": "field"})` 时，证据的 `binding` 应为 `{"s":"north","value":20,"period":"May","unit":"mm","q":{"scope":"field"}}`。写入时绑定 `evidence_revs` 和 `source_rev`。`eval` 的 `trace` 标注 `disclosed`、`calculated` 或 `stored`，`citations` 给出证据版本、来源版本和定位。图片可用 `boxes: [[x0,y0,x1,y1]]`，PDF 增加从 1 开始的 `page`；坐标位置由录入者复核。

## 从空目录开始

```sh
factbase init
factbase write station --data '{"kind":"station","title":"南站"}'
factbase write rain --data '{"kind":"claim","s":"station","value":"12.50","unit":"mm","period":"2026-05","aliases":["south"]}'
factbase write report --path reports/may.md --body '降水量：`= format(@south.value, 2)` mm。'
factbase read report --trace
factbase snapshot may
factbase write rain --expected 1 --data '{"kind":"claim","s":"station","value":"13.00","unit":"mm","period":"2026-05","aliases":["south"]}'
factbase read report --as-of may
factbase eval '@rain.value - @rain#1.value'
factbase check
```

`factbase --project DIR --actor NAME` 后接子命令；默认根目录为当前目录，操作者为本机用户名。`read` 默认显示名称、类型、ID、修订、正文或值及单位；子命令后加 `--json` 取得 Python 结果的 JSON 表示。`check` 有问题时退出码为 1，参数或操作错误为 2，已提交但回调失败为 3。`factbase schema` 和 `factbase read --help` 从 Python 操作签名生成。

```python
from factbase import Project

kb = Project(".", actor="reviewer")
result = kb.read("report", as_of="may", trace=True)
print(result.entity.value, result.provenance)
print(kb.trace("rain", direction="in", relation="depends"))
```

## 快照与视图

`Project.read` 默认返回 `KnowledgeResult(entity, relations, entities, provenance, context, diagnostics)`。`result.to_dict()` 对应 `read ID --json`。主对象为 Python `Entity` 或 `Relation`；Markdown 正文为当前渲染结果，写回原稿用 `get` 或 `read --raw`。`context` 包含快照序号、执行的组件版本和公式结果；`provenance.origin` 区分原文、记录、计算及显式 `inference` 实体的推断。`--trace` 展开计算步骤和定位信息，`--diagnostics` 展开存储记录。

`read ID --expand --depth 2 --limit 20 --budget 100` 展开关联。按 ID 和修订去重，`diagnostics.truncated` 表示达到深度、节点数或边数上限，`missing` 列出解析问题。图的方向与关系通过 `--direction`、`--relation` 选择。

`read ID --view table --format markdown` 先把快照投影为 `Projection`，再交给渲染器。内置 `overview` 概览、`table` 关联表、`timeline` 修订时间线、`evidence` 引文和 `dependencies` 关系边。`--format` 接受 `text`、`markdown`、`json` 或实例格式，`--json` 优先。Python `kb.read(id, view="table")` 返回投影，传 `format="markdown"` 则返回文本。各视图沿用 `--as-of` 或 `--rev`。原稿中嵌入同一快照的视图：

````markdown
```factbase
table rain
```
````

## 身份与修订

- `resolve NAME` 列出全部同名候选。选定 ID 后，`update report 1 '{"body":"复核后的正文"}' --reason '核对原稿'` 按预期修订更新指定范围并从 SQLite 读回。范围为 `body`、`path` 或完整 `data`；冲突时重读再决定。用 `read report --view timeline` 核对时间和理由。

- `write ID` 只替换提供的 `--data`、`--body`、`--path`，其中 `data` 是整个 JSON 对象。首次写文档需同时给路径和正文。ID 允许 Unicode 字母、数字、下划线、冒号和连字符，`auto:` 前缀留给自动关系。内容相同不增加版本。`--expected 0` 仅创建，更新时传上次读到的 `rev` 防止覆盖。
- `sync --directory reports` 递归登记 Markdown、PDF、常用图片和已登记文件；不限定目录时扫描整个项目（跳过 `.git` 和 `.factbase`）。首次登记 Markdown 在 YAML 头缺少 `id` 时补入字符串 ID，移动时保留，复制为新文档时移除或更换。重复 ID 或路径冲突会拒绝整批；缺失只报告，移回文件后再同步。`read` 读取已登记内容，不隐式同步。
- `history ID`、`diff ID 1 2`、`read ID --rev 1` 查看修订；`revert ID 1 --expected REV` 将旧内容作为当前版本。`delete ID --expected REV` 写墓碑并移除未被外部修改的托管文档；`recover ID --expected TOMBSTONE_REV` 按墓碑版本恢复。`--as-of` 接受带时区的 ISO 时间、UTC 日期零点或 `snapshot NAME` 记录的序号边界。`read --rev` 和 `@id#N.field` 按该修订序号解析依赖链；复现指定时点的图用 `--as-of`。
- 单项改写必须传当前版本。`write`、`put` 和 `resource` 的 `--expected` 默认 0，限新建；版本遗漏、过期或无效时原记录保持不变。成功写入在事务中从 SQLite 核对修订，返回原始内容与版本。批量同步和导入在写事务开始时锁定版本基线。
- 写事务用 SQLite `BEGIN IMMEDIATE` 串行化。文档写入前比对原文，同目录临时文件原子替换。操作失败按文件事务日志撤销，进程中断后下一次写入核对提交标识；若发现第三方改动则停止，不强制覆盖。外部编辑器不参与 SQLite 锁，不要在同步过程中同时编辑同一文件。

## 文件内容

`resource PATH` 登记项目内任意二进制文件。`sync` 按原路径识别覆盖，按唯一内容哈希识别旧路径消失后的移动。移动同时编辑或同哈希存在多个候选时，先执行 `resource NEW_PATH --id ID --expected REV`。`fetch ID --rev N` 返回校验过的 Base64 内容。Markdown 修订保存完整文本；二进制修订仅登记位置和 SHA-256，找不到匹配字节时报 `resource revision unavailable`。软删除保留二进制原文件。在可信入口用 `@app.content("xyz")` 注册格式处理器，登记或同步后从 `read ID --json` 的 `context.extracted` 读取结果。

## 共享语义

原生文档可直接保存为 `reports/daily.md`，在头部声明实体关系，在正文保留普通链接和计算表达式：

```markdown
---
id: daily
type: report
title: 日报
sources:
  - resource: ../station.md
relations:
  observes: [north]
x-lab: {instrument: A01}
---
# 日报
[北站](../station.md)：`= @sample.value` mm；初始值 `= @sample#1.value` mm。
```

`station.md` 的 YAML 头声明 `id: north`、`type: station`、`title: 北站`。数据库记录可用 `s: north` 指向同一实体。`sync` 后 `read daily --raw --json` 从 `provenance.header`、`provenance.meta` 和 `entity.content.value` 取得原始头、解析结果和正文；只改正文会保留头部原文。发布时保留原生文档路径和字节。`trace sample --direction in --relation depends` 可由数据库事实找到引用文档。

用 `write` 声明词汇，例如 `factbase write observes --data '{"kind":"predicate","domain":"report","range":"station"}'`。`domain` 限定起点，`range` 限定终点；数值谓词可指定 `range: decimal`、`unit`、`min`、`max`，文本谓词用 `range: text`。类型节点 `kind: type` 可用 `extends` 数组继承类型、`required` 数组指定必填字段。可选字段可省略或填 `null`，必填字段需提供非空值（`0` 和 `false` 均是值）。首次使用开放词汇时自动登记类型实体。`fields` 中可用 `meaning` 解释字段，`type` 支持 `decimal`、`integer`、`text`、`boolean`、`record`、`list`。每次写入绑定类型修订，子类型绑定父类型修订；更新父类型后重新保存子类型以采用新定义。`describe ID --rev N` 读取历史定义，`trace TYPE --direction in --relation type` 反查实例。方向、类型、继承环或值范围不符会拒绝整次写入。文档使用 `type`，结构化记录可用 `type` 或 `kind`；同名属性以结构化字段为准。

图中的 `category` 区分普通引用 `reference`、语义边 `semantic` 和公式依赖 `dependency`。普通链接不自动成为领域断言；`relations`、`link` 和 `s/p/target` 三元组表达语义，支持多值。

## 关系与来源

`relate ID TYPE SOURCE TARGET --content '{"value":{"share":"0.125"}}'` 写入独立关系。用 `--source-rev`、`--target-rev` 固定端点，省略时跟随快照。更正传 `--expected REV`，用 `delete`、`recover` 操作同一 ID。`link A B REL` 自动分配 ID；`unlink A B REL --expected REV` 只在唯一匹配时删除。`infer ID --impact` 反查传播路径，`--valid-at` 选择业务时间，`--as-of` 选择记录快照。用 `vocabulary --json` 查看实例规则，开发扩展见 [对象与内容 SDK](skills/factbase/references/sdk.md)。

`origin=automatic` 的关系按来源修订生成；同一来源重复引用同一目标、谓词与版本时合并。`reindex` 重新提取并返回数量、ID 摘要和缺失项。Markdown 相对链接、`[标题](fb:ID)`、FEL 引用和结构化字段 `s`、`source`、`target`、`args`、`evidence` 自动产生关系。`read` 默认返回本体，`--expand` 展开相关版本。`trace ID` 查看邻域，`path A B` 查最短路径。

`query --where '{"s":"station"}'` 精确匹配数据字段，`search 南站` 搜索 ID、数据和正文。各来源分别写入独立记录。`aliases` 接受非空名称，`resolve "现场 调查"` 按名称或别名列出候选；公式中遇到歧义时用明确 ID。`import-text FILE` 登记原文。`kind=evidence` 使用 `source`、`url`、`page`（如有）、字符偏移 `offset`、`quote` 定位原文，`binding` 绑定值、单位、期间和限定字段。实体和关系均可附 `evidence`，证据可用 `source` 指向关系，用 `field` 选择公开字段。`check` 复核引用、证据、公式、文件与数据库完整性。

## FEL

行内仅计算单反引号中以 `=` 开头的表达式。命名块每行定义一项，行内或其他文档可引用其结果：

````markdown
```fel
delta = @rain.value - @rain#1.value
```
变化：`= format(delta, 2)` mm。
````

`read ID --raw` 返回源文，`read ID --trace` 提供引用版本与证据，`render ID --json` 返回正文、命名结果和追踪。普通代码围栏和缩进代码保持原样。FEL 支持十进制数、引用、括号、四则运算和可信实例注册的函数与聚合。内置函数为 `sum/min/max/abs/round/format`；后两者的第二参数是 0–18 位小数，采用半入舍入。普通记录按声明的类型校验。参与 FEL 计算时，`unit` 为非空字符串，`q` 为限定条件对象。金额用十进制字符串或整数。字段可直接存数值，或使用 `{"value":"1.20","unit":"USD","period":"Q1","dimensions":{"region":"east"}}`。相加要求单位、维度及期间一致；币种换算由实例定义，乘法最多一方带单位。缺值、歧义、循环和越界都报错。计算保留原稿。

## 项目扩展与交换

实例的 Python 入口是 `.factbase/app.py`。在已初始化项目中创建该文件：

```python
from factbase import Application, Registry

app = Application()
math = Registry()

@math.function("double", version="1")
def double(x):
    return x.combine("+", x)

app.include(math)

@app.command("record", write=True)
def record(tx, key: str, amount: int, expected: int = 0):
    """记录读数并核对版本。"""
    tx.put(key, "reading", {"value": amount}, id=key, expected=expected)
    return tx.read(key).to_dict()

@app.view("card")
def card(result):
    return [{"名称": result.entity.name, "读数": result.entity.value}]
```

审阅项目源码与依赖，运行 `factbase fingerprint`，用 `factbase trust DIGEST` 确认所审版本。信任记录位于本机 `~/.config/factbase/trusted/`，绑定项目真实路径及入口及其静态导入的本地 Python 源码路径和内容摘要，包含包初始化、间接导入、条件分支和函数内导入。项目其他脚本及目录可独立变更。导入链变化后重新确认，源码使用项目内真实路径；`factbase untrust` 撤销。未信任时仅使用核心；`factbase --safe read ID --raw` 或 `Project(root, safe=True)` 可在扩展损坏时读取原稿。

本地模块使用普通 `import` 或 `from .helpers import transform`，按 `.factbase/`、项目根目录的顺序查找，在实例独立的模块表中执行已核准的源码快照。`factbase` 保留给 SDK。可信 Python 在进程内以当前用户权限运行，项目隔离不是安全沙箱。外部依赖、原生扩展、动态加载和任意文件访问由实例开发者负责；将第三方依赖固定在项目外的隔离环境中。指纹校验面向本地 Python 源码，外部依赖变更需独立审核。

启用后，`factbase record a 12` 与 `kb.call("record", key="a", amount=12)` 选择其一执行。用 `factbase read a --view card` 和 `factbase eval 'double(@a.value)'` 核对结果。命令首参为 `Transaction`，其余参数按 `str/int/float/dict/list` 注解生成 CLI；布尔开关默认 `False`。必填参数按声明顺序传入，选填参数转为 `--选项`，例如 `title: str | None = None` 对应 `--title`。`tx.call` 在同一事务调用其他公共操作，读命令只读。写入通过 `tx.put` 或 `tx.call`，传目标 ID 与预期版本。

各装饰器均接受名称和字符串 `version`。用 `include` 合并注册表，同类同名项用 `replace=True` 明确替换，核心命令名保留。回调和中间件按注册顺序运行。完整实例见 [扩展测试](tests/test_application.py)。

| 注册点 | 接口 |
| --- | --- |
| `type`、`validator` | 按类型名接收字段副本，或全局接收 `(type, fields)`，抛出 `ValueError` 拒绝写入 |
| `function`、`aggregate` | FEL 传入逐个 `Quantity` 或数量列表，返回 `Quantity` |
| `content`、`parser` | 文件格式处理器接收字节、返回 JSON 数据；`tx.parse(name, text)` 调用文本解析器 |
| `view`、`renderer` | `KnowledgeResult` 转为字典列表；`Projection` 转为字符串 |
| `middleware` | `(tx, command, next)`，调用 `next()` 进入下一层并返回结果 |
| `before_commit`、`after_commit` | 前者 `(tx, command)` 在审计前运行，失败回滚；后者 `(command, result)` 在提交后运行，失败抛出 `CommittedError`，可查 `result` 和 `errors` |

生命周期围绕最外层事务，外部通知放在提交后。修订和命名快照记录组件版本与入口指纹。历史公式、视图和渲染器所需实现变化时报告 `historical component unavailable`；恢复相应代码与信任后重新计算。派生视图按需生成，原文与记录独立保留。

在 `.factbase/plugins.toml` 定义声明式字段校验。列在 `enabled` 的规则参与写入与检查。自定义 Python 校验统一用 `app.validator`。

```toml
enabled = ["measurement"]
[measurement]
kind = "reading"
required = ["unit", "period"]
```

- `pdf FILE --pages` 检查文本层；`pdf FILE --mapping RULES.yaml` 预览按表格、命名正则捕获组和列定义提取的候选。复核后追加 `--apply DIGEST`，原文、映射或来源变化须重新审核。可执行样例见 `tests/test_project.py` 的 `test_pdf`。
- `okf-import DIR` 将非隐藏文件登记为版本化来源，外部目录变更后重新执行导入，`okf-catalog BUNDLE` 查看元数据，`okf-export NEW_DIR --bundle BUNDLE` 按原字节导出，包名取目录名。不指定包名时发布当前节点与索引。
- 开发验证：`python -m pip install '.[dev,pdf]'`，运行 `pytest` 和 `ruff check src tests`。
