# 结账功能可以恢复发布了吗？

[English](release-decision.md) · [文档目录](README_CN.md)

发布暂停了。叫停发布的工程师已经下班，接班人只记得一个词，叫“重复”（duplicates）。测试结果还在变，怎样交接才能让下一班人查清原因，判断能否继续发布？

先按[安装指南](../README_CN.md#安装)准备环境，再在同一终端依次运行下列命令。这个虚构的故障案例只需要一个临时项目、一份 CSV 和 Python 标准库。

## 给接班人留下线索

分别记下发生了什么、满足什么条件才能恢复发布，再把决策和引发它的故障关联起来。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
printf '%s\n' 'Retrying checkout created duplicate orders.' > incident.md
printf '%s\n' 'Hold release until the retry suite has zero duplicates.' > decision.md
"$FB" register incident.md
"$FB" register decision.md
"$FB" add decision responds-to incident
```

现在有两份笔记和一条从 `decision` 指向 `incident` 的关系。接班人只记得一个词，就从这个词开始找。

```sh
"$FB" find duplicates --field body --json
"$FB" triples --subject decision --predicate responds-to --distinct object --json
"$FB" read incident --json
```

搜索先找到决策。顺着 `responds-to` 查到 `incident`，读完才知道，结账时重试可能导致重复下单。

## 看最新一次测试

两个测试分别模拟超时和断线。测试程序把每种情况下的重复订单数写进 CSV。下面模拟生成这份文件，再登记一个求和的 [Python 实体](../references/entities/python-entities.md)。实时读取会以当前用户权限执行代码，只运行你信任的代码。

```sh
printf '%s\n' \
  'case,duplicates' \
  'timeout,2' \
  'disconnect,1' > retries.csv
printf '%s\n' \
  'import csv' \
  'FACTBASE_ENTITY = {"rdfs:label": "Duplicate orders"}' \
  'def get(context, params):' \
  '    with open("retries.csv") as rows:' \
  '        return {"duplicates": sum(int(row["duplicates"]) for row in csv.DictReader(rows))}' > duplicates.py
"$FB" register duplicates.py
"$FB" add decision monitors duplicates
"$FB" read duplicates --json
```

结果里 `data.duplicates` 的值为 3。登记时只读取声明，实时读取时才调用 `get`，打开项目目录里的 CSV。

## 修复后再做决定

用下一次测试结果替换 CSV，再看一眼恢复发布的条件。

```sh
printf '%s\n' 'case,duplicates' 'timeout,0' 'disconnect,0' > retries.csv
"$FB" read duplicates --json
"$FB" read decision --json
```

重复订单数已经降到 0。决策记录里写的条件是重复订单清零。现在团队可以记下恢复发布的决定了。

```sh
printf '%s\n' 'Retry suite passed with zero duplicates. Resume release.' > decision.md
"$FB" register decision.md
"$FB" read '@decision#1' --json
"$FB" read decision --json
```

指定第 1 版，读到的是当初暂停发布的决定。读当前笔记，能看到恢复发布的决定，指向故障和指标的关系也都还在。两次实时读取用的是同一版 Python 代码。要复现某一次测试，请保留那次的 CSV，并[记录结果和来源](source-evidence-guide_CN.md)。只看代码历史无法还原昨天的数据。
