# 从一段笔记查回专利

[English](patent-lookup.md) · [文档目录](README_CN.md)

按[安装](../README_CN.md#安装)准备环境，在同一个终端继续。

同事只记得有一件关于镜头组件的专利，找不到编号了。怎么查到这件专利，再确认它属于哪个专利组合？

### 登记笔记

在源码目录外新建一个临时项目。下面三份虚构的笔记分别介绍公司、专利组合和一件专利。

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
"$FB" init
mkdir notes
printf '%s\n' '---' 'rdfs:label: Alder Optics' 'rdf:type: company' 'region: West' '---' 'Alder Optics owns the portfolio.' > notes/alder.md
printf '%s\n' '---' 'rdfs:label: Patents' 'rdf:type: collection' '---' 'Portfolio includes P001.' > notes/patents.md
printf '%s\n' '---' 'rdfs:label: Lens' 'rdf:type: patent' 'serial: P001' '---' 'Lens assembly.' > notes/lens.md
"$FB" register notes --recursive
```

每份笔记登记后都有一个 ID。这里的 `alder`、`patents` 和 `lens` 来自文件名。命令会提示缺少 `notes/README.md`，建议你补一份目录简介。这个示例可以直接继续。

### 查找编号

```sh
"$FB" find assembly --field body --json
"$FB" read lens --json
```

`find` 找到 `lens`，命中片段是 `Lens assembly.`，编号在 `properties.serial` 里，值为 `P001`。`read` 读出这份笔记的全文。

## 继续读取

按笔记内容记下两条关系，再查公司和这件专利之间的路径。

```sh
"$FB" add alder owns patents
"$FB" add patents contains lens
"$FB" path alder lens --direction out --json
"$FB" read patents --json
```

路径从 `alder` 经过 `patents` 到达 `lens`。专利组合的笔记里写着 `Portfolio includes P001.`，同事可以据此核对你添加的关系。

在同一个项目里继续尝试[检索和关系查询](../references/retrieval/retrieval.md)。
