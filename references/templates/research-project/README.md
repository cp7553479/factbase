# Research project template

Reference scaffold for a Factbase project whose Python knowledge entities read from a database. It is an example to copy, not a Factbase component.

| Path | Role |
| --- | --- |
| `helpers/db.py` | Shared helper. Connection settings come from the environment; `query(project, engine, sql, params)` returns rows as dictionaries. |
| `entities/sqlite_example.py` | Lists the tables of the project SQLite database. Runs with the standard library. |
| `entities/postgres_example.py` | Lists the tables of a PostgreSQL database. Needs `psycopg`. |
| `entities/mysql_example.py` | Lists the tables of a MySQL server. Needs `pymysql`. |
| `.env.example` | Variable names for every connection setting. |

```sh
cp -R /path/to/factbase/references/templates/research-project/. PROJECT/
cd PROJECT
$FB init
sqlite3 knowledge.sqlite 'CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)'
$FB register entities/sqlite_example.py
$FB read sqlite_example --params '{"limit": 5}'
```

Copy `.env.example` to `.env` for local settings and keep `.env` out of Git. Install the PostgreSQL and MySQL drivers into the interpreter that runs Factbase: `.venv/bin/python -m pip install psycopg pymysql`. The SQLite example reads `knowledge.sqlite` in the project root, or the file named by `SQLITE_PATH`, and opens it read-only. Create that database, with at least one table, before the first read: a missing file fails with `unable to open database file`.

Each entity declares `FACTBASE_ENTITY` and defines `get(context, params)`. To write a knowledge query, copy an example, replace its SQL, and describe the result in the declaration. The Factbase reference `references/database-examples.md` shows the full workflow.
