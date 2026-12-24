# 研究备忘录里的毛利为什么少了 50 万美元？

[English](financial-research-case-study.md) · [文档目录](README_CN.md)

周一，分析师发出的备忘录里写着毛利 1,750 万美元。周五，同事打开同一个文件夹，算出来却是 1,700 万美元。文件夹里还有一份新闻稿，提到一笔金额大得多的融资承诺。周一到底用了哪些数字？这几天又改了什么？

先按[安装指南](../README_CN.md#安装)准备环境，在同一终端依次运行下列命令。公司和金额均为虚构。用本地摘录就能离线复现两次计算。

## 先看金额的单位

摘录以百万美元为单位。查看模板复制的[计量类型定义](../templates/basic-project/types/README.md)，先登记数值类型，再登记继承它的金额类型。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init --template basic-project
cat types/Observation.md types/MoneyObservation.md
"$FB" register types/Observation.md --expected 0
"$FB" register types/MoneyObservation.md --expected 0
"$FB" put 'Example issuer' company '{"value":{"scope":"exercise"}}' \
  --id demo_issuer
```

现在库里有两个计量类型和一家公司 `demo_issuer`。这条公司记录可以不附证据。接下来记录每笔金额时，我们会保留对应的原句。

## 暂时把新闻稿放在一边

第一份摘录讲的是某一天作出的承诺。先把原话记下来，再判断这笔钱该不该算进去。

```sh
printf '%s\n' 'demo_issuer 2023-09-25 commitment USD 123.45 million' > pledge.md
"$FB" register pledge.md
"$FB" cite '@pledge#1' --id pledge_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer 2023-09-25 commitment USD 123.45 million"}'
"$FB" put 'Sample commitment' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"commitment","period":"2023-09-25","value":"123.45","currency":"USD","unit":"million"}}' \
  --id demo_commitment --evidence '[{"id":"pledge_line","rev":1}]'
```

指标是 `commitment`，引用指向 `pledge` 第 1 版的第 1 行。原文没有说这笔钱来自销售，因此不计入收入。

读公开资料也会遇到同样的问题。一份[产品公告](https://www.anthropic.com/news/claude-3-family)可以用来确认产品发布。要据此估算销售额，还得另列假设。引用网址时，Factbase 只记录地址，不会下载或核验网页。

## 还原周一的计算

分析师用了两份 FY2024 摘录。给两项输入分别加上引用，方便同事逐项核对。

```sh
printf '%s\n' 'demo_issuer FY2024 revenue USD 45.00 million' > revenue.md
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 27.50 million' > cost.md
"$FB" register revenue.md
"$FB" register cost.md
"$FB" cite '@revenue#1' --id revenue_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 revenue USD 45.00 million"}'
"$FB" cite '@cost#1' --id cost_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 27.50 million"}'
"$FB" put 'Sample revenue' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"revenue","period":"FY2024","value":"45.00","currency":"USD","unit":"million"}}' \
  --id demo_revenue --evidence '[{"id":"revenue_line","rev":1}]'
"$FB" put 'Sample cost of sales' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"27.50","currency":"USD","unit":"million"}}' \
  --id demo_cost --evidence '[{"id":"cost_line","rev":1}]'
```

金额用十进制字符串保存，币种和计量单位分开记录。相减之前要核对这两项，Factbase 不会自动换算。

```sh
"$FB" find --type money_observation --where '{"subject":"demo_issuer","period":"FY2024"}' --json
"$FB" read '@demo_revenue#1' --trace --json
"$FB" read '@demo_cost#1' --trace --json
```

筛选结果是 `demo_revenue` 和 `demo_cost`。在 `provenance.citations` 中可以看到原句和来源版本。周一算出的毛利是 **45.00 − 27.50 = 17.50**，单位为百万美元。在备忘录的算式旁记下 `@demo_revenue#1` 和 `@demo_cost#1`。

## 找出周五的更正

假设公司换了一份销售成本摘录。更新文件，和周一分析师看到的版本对照。

```sh
printf '%s\n' 'demo_issuer FY2024 cost of sales USD 28.00 million' > cost.md
"$FB" register cost.md
"$FB" read cost --json
"$FB" read '@cost#1' --json
```

最新成本为 2,800 万美元，原文仍能读到 2,750 万美元。更新来源后，已记录的金额不会跟着变。核实更正内容后，引用新原文，再更新金额记录。

```sh
"$FB" cite '@cost#2' --id corrected_line \
  --locator '{"field":"body","line":1,"offset":0,"quote":"demo_issuer FY2024 cost of sales USD 28.00 million"}'
"$FB" put 'Sample cost of sales' money_observation \
  '{"value":{"subject":"demo_issuer","metric":"cost_of_sales","period":"FY2024","value":"28.00","currency":"USD","unit":"million"}}' \
  --id demo_cost --evidence '[{"id":"corrected_line","rev":1}]' --expected 1
"$FB" read demo_cost --trace --json
"$FB" check
```

`demo_cost` 第 2 版经由 `corrected_line` 指向来源的第 2 版。完整性检查返回 `ok: true`。两项金额的口径是否一致，仍需分析师判断。

周五的备忘录可以这样写：“公司将销售成本调高了 50 万美元，收入未变，因此我们算出的 FY2024 毛利从 1,750 万美元降至 1,700 万美元。” 在旁边标明 `@demo_revenue#1` 和 `@demo_cost#2`，同事就能复算。想用公开财报练习，可以接着看[财报操作示例](../references/modeling/research-workflow.md)。
