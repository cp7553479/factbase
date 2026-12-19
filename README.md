# Factbase

Python 3.11+ 的本地证据账本。安装 `uv tool install .`，运行 `factbase --help`。不联网，不需要模型或账号。开发测试：`uv run --extra dev pytest`。

## 创建项目

```sh
factbase init
factbase put '{"kind":"entity","id":"sample"}'
factbase put '{"kind":"claim","id":"mass","s":"sample","p":"weight","value":"0.10","unit":"kg"}'
factbase query --s sample --p weight
factbase doctor
```

`init` 在当前目录建立 `.factbase/config.yaml`（格式标记 `schema: 1`）和 `facts.sqlite`。读写使用最近祖先项目；全局参数 `--project DIR` 放在子命令之前。可停写后移动整个目录。`backup FILE` 创建 SQLite 快照；`--project NEW restore FILE` 只恢复到未初始化目录，随后执行 `--project NEW doctor` 检查完整性。只恢复可信快照。

结果为 JSON。成功退出 0，核验超差退出 1，输入、存储或规则错误退出 2。`batch FILE` 按依赖顺序读取 UTF-8 JSONL，一行一条，单事务，失败整批回滚。每条记录有 `kind`，`id` 可省略（规范化 JSON 的 SHA-256）；全项目共用 ID 空间。同 ID 同内容重放不追加，不可就地覆盖陈述。用新 ID 纠错并保留原证据。

## 本地 PDF 表格（可选）

在源码目录用 `uv tool install '.[pdf]'` 安装含 PyMuPDF 和 regex 的版本。在新项目运行 `factbase init`，用 `factbase extract --pdf sample.pdf --pages` 检查文本层和行布局。扫描图像不做 OCR。下例适用于第一页含 Trial、Mass 与 End 之间每行形如 `Dry 1,200.01` 的表格，保存为 `.factbase/mapping.yaml`：

```yaml
subject: experiment
header: Trial
tables:
  samples:
    start: Mass
    stop: End
    pattern: '^(?P<label>\w+) +(?P<mass>[\d,.]+)$'
    columns:
      mass: {period: run, unit: kg}
checks:
  - {table: samples, column: mass, left: Dry, op: '+', right: Wet, expected: Total}
```

`label` 捕获行名，其余命名组对应列。列默认按十进制解析，也可设 `type: text` 或 `type: entity`；用 `missing: ['-']` 声明缺失标记。`start` 和 `stop` 匹配整行，表可跨页。

1. `factbase extract --pdf sample.pdf` 只预览。可加 `--mapping FILE` 指定映射，`--source URL` 记录出处。对照原件核对候选值、期间、单位、页码、引文和坐标框；字符偏移基于该页布局文本。
2. 原命令追加 `--apply DIGEST`，将 DIGEST 替换成预览的 `digest`。一次写入匹配页、证据、主张和公式；主张不自动升格为事实。
3. 将每个 `checks[].verify` 数组作为参数传给 `factbase` 执行勾稽，再用 `factbase trace ID` 复核来源。

## 建模与审阅

- `type` 可列 `parents`，`entity` 可列 `types`，都使用 ID 数组。先记录自由谓词，之后以同名 `predicate` 收紧约束：`domain` 为主体类型，`range` 为目标类型或 `text`、`decimal`，`required` 为限定条件键数组，数值可设 `min`、`max`。`migrate FILE` 提交完整的新类型、实体或谓词记录，`version` 从 1 递增；存量记录必须通过复核。
- `claim` 使用 `s`、`p`、`value` 或关系 `target`，`q` 是限定对象。`query --target ID` 反查，`path FROM TO [--reverse]` 返回交替排列的实体和关系 ID。路径包含未裁决的主张。
- `import FILE URL` 保存 UTF-8 文本和出处。`search PHRASE` 查上下文，`extract PHRASE` 对原文逐字匹配并持久化 `evidence`，定位为换行规范化后的字符偏移。通过 `evidence` 数组引用。`fact` 还要求非空证据和 `reason`；`inference` 要求 `args` 和 `reason`。人工判断不等于自动验证。
- `conflicts` 比较同主体、谓词、期间、单位、限定和有效区间的原始值。`decision` 的 `args` 列出全部候选 ID，首项为选中项，附 `actor`、`reason`；不删除其他候选。新候选会让已有裁决不再覆盖整组。
- `start` 含、`end` 不含，`disclosed` 为披露时间，录入时自动生成 `recorded`。日期按 UTC 零点，时间须带时区。`--as-of TIME query --valid DATE --known TIME` 分别限制录入、有效和已披露时间，未披露记录不通过 known。`query --id ID --history` 查版本；`diff SINCE UNTIL` 列出左开右闭期间追加的事件。

### 证据与口径

PDF 每个单元格生成独立证据，表规则可写 `scope: group` 或 `scope: parent`，存入 `q.scope`。`fact` 的每条证据必须有与陈述一致的 `binding`：复制陈述中的 `s p q period unit start end value target missing`，只取存在的键，币种用 `unit`。纯文本 `extract PHRASE` 只定位引文，可用于 claim；审阅后另写带 binding 的 evidence，沿用原 source、url、offset、quote 和页码。绑定校验不能判断标注本身是否忠于原文。

公式与核验要求主体、有效区间及除行名 `q.row` 以外的限定一致。冲突只比较 claim 和 fact；推断单独查 `query --kind inference`。首次裁决前可按指定候选 ID 试算，不代表已核实。裁决后落选输入不能继续计算；新增候选使该组暂停计算，直到重新裁决。用新公式版本改引选中项，下游公式重算，旧推断保留供查阅但 `calc` 拒绝已失效的输入。

## 计算

小数用字符串，缺失用 `value:null` 加 `missing` 原因。`currency` 三字母代码归入 `unit`；单位符号各自独立，先统一口径，不自动换汇或换算。`period` 必须相同。乘除组合单位指数，加减要求量纲一致。

```sh
factbase put '{"kind":"formula","id":"double","version":1,"args":["mass","mass"],"op":"+"}'
factbase calc double
factbase verify double mass 0.10
factbase trace mass --reverse
```

二元 `+ - * /` 在读取时重算，默认 64 位且拒绝不精确结果；显式 `precision` 指定有效位数并允许舍入。新公式版本须连续。`verify` 使用绝对容差。`trace ID` 查依赖；`--as-of TIME calc ID` 重建当时的计算。

跨期增长率使用 `op: "growth"`，`args` 依次引用本期、基期，`periods` 必须按相同顺序明确列出两个不同期间。两项量纲必须相同，基期值必须为正。结果为 `(本期值 - 基期值) × 100 / 基期值`，单位 `%`，归入本期。

## OKF

`ingest DIR` 摄入 [OKF 0.3](SPEC.md) 目录，按目录名标识。`catalog NAME` 展示元数据、链接、验证等级与时效；`export NAME NEW_DIR` 原字节导出。忽略隐藏路径，拒绝符号链接；外链、执行器与证明代码只作为数据，不要直接运行导出的资产。`publish NEW_DIR` 将当前账本作为带 `factbase` 扩展的 OKF 快照发布，包含资料全文；分享前检查敏感内容。摄入不会自动把外部概念变成事实。完整恢复请使用数据库备份。

[Agent 操作指南](skills/factbase/SKILL.md) · [许可](LICENSE.md)
