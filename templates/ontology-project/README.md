# 本体浏览器

浏览当前知识库中的实体和有向关系，按需查看类型定义、正文和来源。空库可以直接打开。页面只读，不附带示例数据。

## 启动

用安装了 Factbase `web` 依赖的 Python，设置 `FB_ROOT` 为 Skill 根目录，`PYTHON` 为该解释器路径。`KB` 是知识库目录。以下命令也可用于已有库，只补缺失文件，不覆盖现有页面、配置和数据。

```sh
"$FB_ROOT/bin/factbase" --project "$KB" init --template ontology-project
```

在 `$FB_ROOT/repositories.json` 中为本库添加一项，键为单段网址名，值为库目录的绝对路径或相对注册表的路径。例如 `{"library": "../library"}`。保留已登记的其他库。确认所有实例代码可信后执行：

```sh
"$FB_ROOT/bin/factbase" serve
```

打开 `http://127.0.0.1:8000/library/`，把 `library` 换成登记名。在地址后加 `?node=ID` 可直达节点。单独运行时，在本库 `.factbase/web/` 下执行 `"$PYTHON" -m uvicorn app.main:app`，访问 `/`。

通过 SDK 或 CLI 写入后刷新页面。修改 Markdown 或 Python 文件后，先用 `"$FB_ROOT/bin/factbase" --project "$KB" register PATH` 重新登记，`PATH` 为库内相对路径。

## 实例设置

无需配置。需要指定起点时，在库内创建 `.factbase/web/site.json`，按需填写以下字段，重启服务生效。

| 字段 | 用途 |
| --- | --- |
| `name` | 展示名，默认取目录名。 |
| `root_type` | 类型 ID。将图谱和搜索限定在该类型及其子类型内。按 ID 打开域外来源和正文目标仍可用，这不是访问权限。 |
| `focus` | 初始实体 ID。未指定或不可用时，从前 1000 条关系中选取范围内的中心；没有合适连线时可搜索节点。 |
| `live_types` | 允许主动读取的 Python 实体类型 ID 数组，默认 `[]`。只匹配列出的类型，不自动包含子类型。 |

默认只展示 Python 实体的登记信息。启用 `live_types` 前，确认这些类型下的所有脚本和导入的辅助代码可信、只读，且返回内容适合展示。主动读取会以服务进程权限运行已登记的 `get(context, params)`，输入为声明中的 `parameters` 对象，缺省为 `{}`。浏览器不能传入参数，历史修订不执行。不要把密钥或私有路径写入公开元数据或结果。

## 只读接口

以下为相对本库首页的 `GET` 地址。列表使用 `offset`、`limit`（1–1000），后续请求原样沿用 `next_offset`，直到它为 `null`。限定范围后即使当页为空也可能有下一页。

| 地址 | 返回 |
| --- | --- |
| `api/types` | `types` 和 `predicates`。继承、字段、定义域和值域只取声明。 |
| `api/nodes` | `phrase` 检索；`type` 按直接类型筛选。默认 50 条。 |
| `api/nodes/{id}` | `entity`、`provenance`、`context`，Markdown 另含 `html`。用 `rev=N` 读固定来源，不带当前关系；用 `live=true` 单独请求获准的实时 `data`。 |
| `api/nodes/{id}/neighbors` | 当前三元组 `items` 和对端 `nodes`，默认 50 条。 |
| `api/nodes/{id}/references` | 正文 `[[crite:ID]]` 的目标或提及该节点的文档，默认 20 条。与邻居查询均可指定 `direction=out`（默认）或 `in`。 |
| `api/relations/evidence` | 按 `subject`、`predicate`、`object` 三项精确匹配 `relation_evidence` 记录及其 `citations`，默认 20 条。没有记录时不借用节点证据。 |
