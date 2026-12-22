# 来源、证据、修订与质量检查指南

[English version](source-evidence-guide.md)

本指南说明当前 Factbase CLI 中如何记录有来源支持的知识，以及如何检查其来源链。范围严格限定在当前实现：Factbase 保存有依据的事实、关系、证据和前提明确的派生结论；不保存研究缺口、开放问题、占位符、覆盖率结果或“未找到”状态。

## 写入前

不要依赖记忆中的命令清单，先发现已安装的契约：

```sh
$FB schema --json
$FB <command> --help
```

只有在主张具有受支持的主体（关系还需要受支持的客体）、适用的时间/版本（如相关）以及可检查的证据时，才应写入。登记来源不等于证明来源中的主张为真。多个来源冲突时，不要静默选择一个作为胜者。

## 来源表示（source representation）

来源表示是事实可以回查的载体：已登记的 Markdown/文件资源、记录、PDF、图片、URL citation 或其他受支持的表示。它不同于从来源抽取的实体或主张。实体内容 hash 与文件字节的 `sha256` 是两种不同的值。

登记项目中的已有文件：

```sh
$FB resource sources/report.md
$FB resource sources/report.pdf --media-type application/pdf --representation-kind pdf
```

`resource` 接收路径，也支持 `--id`、`--expected`、`--media-type`、`--representation-kind`、`--derived-from` 和 `--locator`。已登记文件由 Store 做 hash 校验；不要绕过 Factbase 直接修改来源字节，应使用受管理的 write/sync 路径。文件可以移动并重新识别，但 alias 或路径不是新的身份。

独立 URL 或固定对象使用 `cite`：

```sh
$FB cite 'https://example.test/report' --locator 'page=3' \\
    --metadata '{"publisher":"Example","accessed":"2026-12-22"}'
```

`cite` 保存 citation、locator 和收集元数据。它只登记 URL，**不会**抓取或验证 URL 的外部内容。因此 citation 记录的是主张所指向的位置，不是外部真实性证明。

## Citation 与 locator

Citation 是独立的证据记录。应按事实或关系逐条引用，而不是用一个 citation 覆盖无界的一整段文字。Locator 把证据缩小到来源中的位置，例如页码、行号、quote、offset 或其他受支持的定位值。来源内容可用时，内部 quote/offset 会被检查；`cite` 不抓取 URL，所以 URL locator 无法进行内容检查。

来源身份、citation 身份和主张的 Factbase revision 必须分开保存。来源表示变化后，旧 revision 仍是历史证据上下文；不要改写历史，把旧 citation 指向新的字节。

## 写入与读回

使用应用层写入操作，并保留返回的 revision：

```sh
$FB write COMPANY --data '{"name":"Example Co"}' --expected 0
$FB write COMPANY --body '...' --path notes/company.md --expected 2
$FB update COMPANY 2 '{"data":{"name":"Example Co"}}'
```

`write` 替换所提供的字段；`--expected 0` 要求对象必须是新建。`update` 只替换指定的 `data`、`body` 或 `path` 字段，并验证存储的 revision。两者都经过事务边界并返回读回数据。`expected` 不匹配表示乐观并发冲突：先读回当前对象，检查竞争 revision，再提交有意的更新；不要盲目覆盖。

显式读取对象、字段或 revision：

```sh
$FB read COMPANY --rev 2 --json
$FB read 'factbase://COMPANY#2' --json
$FB describe COMPANY --rev 2 --json
```

`read` 接受 ID、路径或 `@ID#REV`；`--line`/`--page` 是从 1 开始的摘录选择器，`--count` 限制摘录长度。`--as-of` 选择固定的历史边界，不会刷新资源，也不会重新解释动态元数据。只有确实需要深层字段或依赖遍历时，才使用 `--expand` 或 `--trace`。

## Revision、history 与冲突

Revision 是追加式、不可变的变更封套。当前对象只是其中一个 revision，不是完整历史。删除会追加 tombstone；恢复会产生新的 revision。实时 provider 结果只有在显式 capture 后才成为持久数据：

```sh
$FB capture PROVIDER_ID --name captured-name
```

查看全部 revision，包括 tombstone：

```sh
$FB history COMPANY --json
$FB history COMPANY --as-of SNAPSHOT_NAME --json
```

比较同一对象的两个 revision：

```sh
$FB diff COMPANY 1 2 --json
```

`diff` 比较内容和元数据，不是语义冲突裁决器。来源之间不一致时，应保留带有各自来源、范围和日期的两条有来源主张。只有当前提和规则明确时，才能把协调结果作为独立结论保存。

为最近一次已提交序列命名，以建立稳定的读取边界：

```sh
$FB snapshot before-import --json
```

Snapshot 为已提交序列命名。它是可重复检查的选择器，不是所有对象的副本，也不是新的真相来源。需要把主张固定在某一时点时，应使用明确的 revision 或 `--as-of`。

## Trace 与依赖检查

`trace` 遍历依赖或消费者，不会臆造 provenance，也不会写入事实：

```sh
$FB trace COMPANY --direction upstream --depth 3 --limit 50 --budget 1000 --json
$FB trace COMPANY --relation supports --kind evidence --json
```

可用边界参数包括 `--direction`、`--relation`、`--kind`、`--depth`、`--limit`、`--budget` 和 `--as-of`。读操作和 trace 都是有界的；若输出包含 `truncated`、`missing` 或 `next_offset`，必须保留这些诊断。公式、来源和 revision 依赖也可通过 `read --trace` 暴露；派生结果仍不同于人工写入的 observation。

## 质量检查（check）

每批写入后、把记录视为可用前，运行完整性审计：

```sh
$FB check --json
$FB check --as-of before-import --json
```

`check` 审计完整性、引用、citation、公式和文档漂移。它的审计结果不是应该写回 Factbase 的事实，也不能替代对外部来源权威性的判断。检查报告中的断裂引用、无效内部 locator、公式错误、hash/文档漂移和有界诊断；然后通过新的明确 revision 或关系变更修复，并读回确认。

## 当前实现不做什么

- 不抓取或验证独立 URL 的内容。
- 不证明已登记来源或 citation 在外部世界中为真。
- 不自动裁决冲突来源，不自动重算依赖，也不重新解释历史 revision。
- 不把搜索命中、connector 行、向量候选、公式输出或逻辑蕴含写成 authored fact。
- 不提供完整 SHACL/PROV runtime、无限制推理或第二套持久化系统。
- 不应把 `unavailable`、`not_applicable`、缺失字段标记、gap 列表、开放问题、来源计划、占位符、暂定线索或“未找到”声明写入 Factbase。若来源明确写出某项受范围限定的缺失，只能按来源原文、范围、日期/版本和 provenance 保存这条来源主张。

精确参数和输出字段以已安装的 `$FB schema --json` 及各命令的 `--help` 为准；本页只记录已由该命令面验证的行为。
