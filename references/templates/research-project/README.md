# Research project template

Copy this example into a new directory to run a live database query. Set `FB_ROOT`, `PYTHON` and `FB` using the installation section of the Factbase repository README before copying. The SQLite example also uses the `sqlite3` command.

| Path | Role |
| --- | --- |
| `helpers/db.py` | Shared helper. Connection settings come from the environment; `query(project, engine, sql, params)` returns rows as dictionaries. |
| `entities/sqlite_example.py` | Lists the tables of the project SQLite database. Runs with the standard library. |
| `entities/postgres_example.py` | Lists the tables of a PostgreSQL database. Needs `psycopg`. |
| `entities/mysql_example.py` | Lists the tables of a MySQL server. Needs `pymysql`. |
| `.env.example` | Variable names for every connection setting. |

```sh
DEMO=$(mktemp -d)
cp -R "$FB_ROOT/references/templates/research-project/." "$DEMO/"
cd "$DEMO"
export SQLITE_PATH=knowledge.sqlite
"$FB" init
sqlite3 knowledge.sqlite 'CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)'
"$FB" register entities/sqlite_example.py
"$FB" read sqlite_example --params '{"limit": 5}'
```

Expect one row named `revenue`. To supply local settings, copy `.env.example` to `.env` and keep `.env` out of Git. For PostgreSQL or MySQL, install the relevant driver with `"$PYTHON" -m pip install psycopg` or `"$PYTHON" -m pip install pymysql`. The SQLite example reads `knowledge.sqlite` in the project root, or the file named by `SQLITE_PATH`, and opens it read-only. Create that database, with at least one table, before the first read: a missing file fails with `unable to open database file`.

Each entity declares `FACTBASE_ENTITY` and defines `get(context, params)`. To write a knowledge query, copy an example, replace its SQL, and describe the result in the declaration. The Factbase reference `references/database-examples.md` shows the full workflow.
