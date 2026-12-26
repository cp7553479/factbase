# Research project template

Initialize a project and its Chinese research pages together. Set `FB_ROOT`, `PYTHON` and `FB` as described in the Factbase installation guide. Use the `web` extra to run the pages. The database examples also work with the core installation.

```sh
DEMO=$(mktemp -d)
"$FB_ROOT/bin/factbase" --project "$DEMO" init --template research-project
cd "$DEMO"
```

The project owns `.factbase/web/app/` and `.factbase/web/site.json`. Keep both when copying the project, including hidden files. Customize the local copy directly.

## Browse the project

With the SDK and `web` extra installed, start the app from the project root and open [the research page](http://127.0.0.1:8000/).

```sh
(cd .factbase/web && "$PYTHON" -m uvicorn app.main:app --host 127.0.0.1 --port 8000)
```

To serve several projects together, add the project root to the Skill's `repositories.json` and run the Skill's `bin/factbase serve`. An entry `{"research":"/absolute/path/to/project"}` mounts the app at `/research/`. The project chooses its own routes and files. This app offers only reads. Project extensions and live metrics run with the server's permissions. Inspect the code before serving a project.

| View | How the page gets its content |
| --- | --- |
| `/` | Connect the company to its investment judgment with `assessed_by`, then the judgment to its chapters with `draws_on`. Without that first relation, the page looks for an `investment_conclusion` node. A structured judgment can supply `as_of` and `conclusion` with `status` and `text`. |
| `/graph` | Search by phrase or open `?center=ID`. Follow the arrow from subject to object. Select the edge for its endpoints and their references. Browse by date or compare two IDs. A fixed `rev` shows the stored revision without current edges. |
| `/period` | Choose a registered Python metric and a period, for example `?id=revenue&scope=2025Q4`. The page calls `read` only for that metric and its matching period codes. |
| `/sources` | Browse source records grouped by URL on each page. Follow a reference link to its pinned revision. |

The graph calls `find(q, where=selected)` on the cached project instance. For vector recall, pass the project’s provider to `Factbase(ROOT, embedding_provider=provider)` in `.factbase/web/app/main.py`. Use the same model and version for writes and run `kb.rebuild_index()` on a configured SDK instance to index existing data. With no provider the page searches stored text.

For a period metric, declare `"parameters": {"periods": ["2025Q3", "2025Q4"]}` in `FACTBASE_ENTITY`, in display order with the latest period last. `get(context, params)` receives the selected list in `params["periods"]`. Return a dictionary such as `{"rows":[{"period":"2025Q4","amount":"12.3400","unit":"USD million"}]}`. Rows can include `assurance`, `basis`, `table_or_formula`, `url`, `pdf_page`, `footer` and `line`. Register changed entity files with Factbase. Refresh the same URL to read new database values.

Edit `.factbase/web/site.json` to choose `kpis`, the total and signed steps of the two-period `bridge`, and the metadata fields in `facets`. The overview queries each displayed metric once for up to two recent periods. It runs bridge-only metrics when the total and every step declare the same two latest periods. Use `files` to publish individual project-relative paths, with a link label or `null` for files linked only from a source. Map source URLs to published paths in `documents` for PDF page links. The template publishes no project files by default.

## 正文引用与被引用

在 Markdown 正文中写 `[[cite:revenue]]`，其中 `revenue` 是本库的节点 ID。保存后在项目根目录运行 `"$FB" register notes.md`，将 `notes.md` 换成刚修改的文件。打开或刷新 `/graph?center=notes`，将 `notes` 换成该文件的节点 ID。

每处标记都显示目标名称，点击可打开详情。“本文引用”按首次出现顺序列出目标，每个目标只列一次。“被引用”按来源 ID 排序，点击“加载更多被引用”可继续浏览。目标未登记时显示 ID 和“未解析”。固定修订只展示当时的出向引用。

普通 Markdown 链接、代码、转义标记、图片、文件头、手工关系和整节点引用均不计入正文引用。正文引用独立于图谱关系。

用 `GET /api/nodes/notes/cite` 查询本文引用，追加 `?direction=in` 查询被引用。挂载到 `/research/` 时，请求 `/research/api/nodes/notes/cite`。每个 `items` 条目提供 `id`、`rdfs:label`、`rev` 和可打开的 `url`。未解析的目标没有网址。传 `rev` 可查询指定源修订的出向引用。

`offset` 默认为 0，`limit` 默认为 20。把 `next_offset` 作为下一次请求的 `offset`，直到它为 `null`。

## Query a database

From the project root, try the SQLite example with the `sqlite3` command.

```sh
export SQLITE_PATH=knowledge.sqlite
sqlite3 knowledge.sqlite 'CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)'
"$FB" register entities/sqlite_example.py
"$FB" read sqlite_example --params '{"limit": 5}'
```

Expect one row named `revenue`. The helper opens SQLite read-only. Create the database before the first read. For local settings, copy `.env.example` to `.env` and keep `.env` out of Git.

| Path | Role |
| --- | --- |
| `helpers/db.py` | `query(project, engine, sql, params)` returns rows as dictionaries using environment settings. |
| `entities/sqlite_example.py` | Lists tables in `knowledge.sqlite` or the file selected by `SQLITE_PATH`. Uses the standard library. |
| `entities/postgres_example.py` | Lists PostgreSQL tables. Install `psycopg` in the same Python environment. |
| `entities/mysql_example.py` | Lists MySQL tables. Install `pymysql` in the same Python environment. |
| `.env.example` | Names the connection settings. |

To write a knowledge query, copy an example, replace its SQL and describe the result in `FACTBASE_ENTITY`. See `$FB_ROOT/references/entities/database-examples.md` for the full workflow.
