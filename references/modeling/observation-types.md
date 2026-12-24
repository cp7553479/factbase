# 选用观测类型模板

要保存降水量、时长或金额等可独立举证的数值，先查看[类型目录](../../templates/basic-project/types/README.md)。这些普通 Markdown 文件随 Skill 提供。项目自行选择字段和类型 ID，核心没有内置观测模型。

按[安装指南](../../README_CN.md#安装)设置 `FB_ROOT` 和 `FB`。下面在同一个临时项目练习，所有数值均为示例。

## 复制所需文件

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir -p types
cp -n "$FB_ROOT/templates/basic-project/types/Observation.md" types/
```

普通 `init` 只初始化存储。上例单独复制了[数值观测](../../templates/basic-project/types/Observation.md)，只记普通测量时可直接跳到[登记父类型](#登记父类型)。

要一并取得[金额观测](../../templates/basic-project/types/MoneyObservation.md)和目录说明，也可以直接在新库或已有库执行以下命令。

```sh
"$FB" init --template basic-project --json
"$FB" find --type type --json
```

`added` 只列出补齐的文件。接着上例执行，已有的 `Observation.md` 保持原样，新增另外两个文件。此时临时库中仍没有登记的类型。这个模板不包含配置、脚本或数据，重复执行也不会注册文件。

## 登记父类型

先查看并按项目需要修改文件。用 `ls /types` 核对已有类型，若 ID 已另有用途，为新定义选空闲 ID，并同步修改子类型的 `extends` 和后续命令。先登记定义，再写记录。直接向未知类型 ID 写记录可能创建没有这些约束的隐式类型。

```sh
cat types/Observation.md
"$FB" register types/Observation.md --expected 0
```

用一行原文演示如何保留小数位和证据。新库中来源和引文的首个修订都是 1。实际写入时按返回的 `entity.id` 和 `entity.rev` 填写。

```sh
printf '%s\n' '甲站 2025-04 累计降水量 15.20 毫米' > rain.md
"$FB" register rain.md --id rain_sheet
"$FB" cite '@rain_sheet#1' --id rain_line --locator '{"field":"body","line":1,"offset":0,"quote":"甲站 2025-04 累计降水量 15.20 毫米"}'
"$FB" put 四月降水 numeric_observation '{"value":{"subject":"甲站","metric":"累计降水量","period":"2025-04","value":"15.20","unit":"毫米"}}' --id rain --evidence '[{"id":"rain_line","rev":1}]'
"$FB" read '@rain#1' --field value --json
"$FB" read '@rain#1' --trace --json
```

外层 `value` 是 `put` 的记录内容，内层 `value` 是数值字段。摘录的 `items` 为 `["15.20"]`。整条记录的 `provenance.citations` 指向原文修订，`verified=true` 只表示引文与指定位置匹配。

## 登记金额子类型

```sh
cat types/MoneyObservation.md
"$FB" register types/MoneyObservation.md --expected 0
printf '%s\n' '乙厂 2025 年合并营业收入 12.50 万元人民币' > income.md
"$FB" register income.md --id income_sheet
"$FB" cite '@income_sheet#1' --id income_line --locator '{"field":"body","line":1,"offset":0,"quote":"乙厂 2025 年合并营业收入 12.50 万元人民币"}'
"$FB" put 营业收入 money_observation '{"value":{"subject":"乙厂","metric":"营业收入","period":"2025","value":"12.50","currency":"CNY","unit":"万元","accounting_basis":"合并"}}' --id income --evidence '[{"id":"income_line","rev":1}]'
"$FB" read income --view types --json
"$FB" find --type money_observation --where '{"currency":"CNY"}' --json
"$FB" read '@income#1' --field unit --json
```

类型链从 `money_observation` 到 `numeric_observation`。父类型要求主体、指标、期间、数值和单位。子类型另要求文本币种，允许补充会计口径。人民币可按原文用 `CNY` 搭配“元”或“万元”，美元以百万计时用 `USD` 搭配“百万美元”。必填文本字段不能省略或设为 `null`，但空串和纯空格仍算文本，因此项目应在写入前核实币种和单位是否有效且匹配，核对期间格式和会计口径，缺失时不得用空白占位。系统不自动换算。按类型检索时单独查每个类型。

需要在 `ls /files` 中显示目录摘要时，审阅并登记 `types/README.md`。已有目录说明时，按[目录约定](../entities/directory-readme.md)并入选读条目，保留原 ID。

## 更正一条记录

来源更正时先更新来源、固定新引文，再用原记录 ID 和当前修订号写回完整内容。新期间的记录另选 ID。

```sh
"$FB" edit rain_sheet 15.20 15.25 1 --field body --reason '修正原表'
"$FB" cite '@rain_sheet#2' --id corrected_line --locator '{"field":"body","line":1,"offset":0,"quote":"甲站 2025-04 累计降水量 15.25 毫米"}'
"$FB" put 四月降水 numeric_observation '{"value":{"subject":"甲站","metric":"累计降水量","period":"2025-04","value":"15.25","unit":"毫米"}}' --id rain --expected 1 --evidence '[{"id":"corrected_line","rev":1}]'
"$FB" log rain --json
"$FB" read '@rain#1' --trace --json
"$FB" read '@rain#2' --trace --json
"$FB" check --json
```

两次读回分别指向 `rain_sheet#1` 和 `rain_sheet#2`。修改类型定义时，先重新登记有改动的父类型，再逐级修订子类型和记录。未变的文件沿用原修订，详见[类型继承](knowledge-modeling.md#define-and-inspect-constraints)。另见 [Python SDK 示例](../sdk/evidence.md)和[财报取数示例](research-workflow.md)。
