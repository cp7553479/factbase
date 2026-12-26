# 编写知识目录的 README

查询者看目录摘要决定是否进入，再按清单选一个实体读。写入者看目录约定，判断要从来源提取什么、放在哪里。完整定义和推导留在实体里，原始数表留在来源端。

## 可复制的模板

在知识目录直属的 `README.md` 中使用下面的格式。已有文件就地补充，保留原有说明。按实体重复清单条目，按目录需要取舍写入约定。

```markdown
---
rdfs:comment: 收录<对象及范围>。要<解决的问题>时看这里。<相邻问题>去<其他目录>。
---
# <目录主题>

## 选读

- <相对路径或稳定 ID> — <实体摘要>。查<问题>时读它，查<相邻问题>时改读<另一条目>。

## 写入约定

- 每条都要记录<维度及存放位置>，依据见<来源位置>。
- 仅<适用对象>补充<维度及存放位置>。
```

路径相对这份 README。用 CLI 按路径读取时要从项目根目录写起，也可直接用稳定 ID。正文只保留帮助选择的差异，避免逐篇复述。

## 确定写入维度

从本目录要支持的问题出发，[列出材料中值得提取的维度](../../SKILL.md#列出一份材料值得提取的维度)，核对类型和谓词定义、同类样本及实际关系。用 `read ID --view types` 逐层看继承的字段和必填要求。样本 `properties` 中出现的值只能说明有人填过。

把每个候选维度与原文、表头或脚注对照，注明适用对象和依据。需要按值筛选的放在节点属性里，两个独立实体间可核实的联系用[有向关系](../../SKILL.md#建立关系与追踪路径)，口径和例外写正文，版本、页码、表行或记录键写入[来源定位](../../SKILL.md#管理来源事实与判断)。

区分目录约定和[类型约束](../modeling/knowledge-modeling.md#define-and-inspect-constraints)。README 里的“必填”供写入者遵循，只有写进类型定义的字段规则才由类型校验执行。来源没披露的值保持未知。缺少必填依据时先回查来源，不能用猜测或占位符补齐。

## 从口径目录选读一个实体

在已初始化的空库练习时，先用 `mkdir -p notes` 建目录并[登记来源](../../SKILL.md#管理来源事实与判断)。按 [Markdown 示例](../../SKILL.md#登记-markdown-文件)填写并登记 `notes/sales.md`。再把期间划分规则和对应章节写入 `notes/periods.md`，紧贴陈述[标注来源](../../SKILL.md#正文引用)，用 `"<SKILL_DIR>/bin/factbase" register notes/periods.md --expected 0` 登记。示例名称按项目替换。

将以下内容保存到 `notes/README.md`。

```markdown
---
rdfs:comment: 收录指标定义和期间规则。核对统计范围或跨期边界时看这里。不收录实时值。
---
# 统计口径

## 选读

- sales.md（ID 为 sales）— 销售额的统计范围和来源字段。判断某笔交易是否计入时读它，判断归属哪一期改读 periods.md。
- periods.md（ID 为 periods）— 期间的起止和归属规则。核对跨期边界时读它，查金额包含哪些项目改读 sales.md。

## 写入约定

- 每条都要在正文写清适用范围和例外，标明来源版本及章节。
- 仅从表中取数的指标填写属性 source_table，记录定位键和取值列。金额指标另按来源填写 unit。
- 若指标采用已登记的期间规则，依据来源确认后，用项目中表示“适用期间规则”的谓词连接两者。
```

首次登记为每个同名文件选不同 ID，例如 `notes/README.md` 用 `notes_index`，`entities/README.md` 用 `entities_index`。已有绑定沿用原 ID，直接走下方的更新步骤。

```sh
"<SKILL_DIR>/bin/factbase" register notes/README.md --id notes_index --expected 0
```

要判断交易是否计入销售额，先在[目录列表](../../SKILL.md#按目录浏览)的 `items` 中看 `notes` 的 `rdfs:comment`，再读 README 的 `entity.content.value`，按清单选中 `sales`。

```sh
"<SKILL_DIR>/bin/factbase" ls /files --json
"<SKILL_DIR>/bin/factbase" read notes/README.md --json
"<SKILL_DIR>/bin/factbase" read sales --json
```

新增、移走或改名实体时同步更新清单。范围、选读条件或字段要求变化时改对应说明。例如开始收录来源定位时，把摘要首句改为“收录指标定义、期间规则和来源定位。”按原路径重登，`1` 换成 README 当前的 `entity.rev`，再查看新摘要。

```sh
"<SKILL_DIR>/bin/factbase" register notes/README.md --expected 1
"<SKILL_DIR>/bin/factbase" ls /files --json
```
