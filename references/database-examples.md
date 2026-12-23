# Database helper and examples

The reference template in [`references/templates/research-project/`](templates/research-project/) shows a Python entity that imports one shared project helper and returns query results as knowledge. Factbase has no part in it beyond `register` and `read`: the helper is ordinary project code and holds no Factbase-specific logic.

| File | Role |
| --- | --- |
| `helpers/db.py` | Shared helper. Reads connection settings from the environment and turns a query into dictionaries. |
| `entities/sqlite_example.py` | Lists the tables of the project SQLite database. Runs with the standard library. |
| `entities/postgres_example.py` | Lists the tables of a PostgreSQL database. Needs `psycopg`. |
| `entities/mysql_example.py` | Lists the tables of a MySQL server. Needs `pymysql`. |
| `.env.example` | Variable names for every connection setting. |

## Use the template

```sh
cp -R /path/to/factbase/references/templates/research-project/. DIR/
cd DIR
$FB init
$FB register entities/sqlite_example.py --json
$FB read sqlite_example --params '{"limit": 5}' --json
```

Each example accepts one parameter, `limit`, and returns `{"sql": "...", "rows": [...]}`. The SQLite example reads `knowledge.sqlite` in the project root, or the file named by `SQLITE_PATH`, and opens it read-only, so create that database before the first read. Copy the files into a new project, or copy `helpers/db.py` next to your own entities. The helper must stay importable from the project root, because that is the import root of a Python entity.

## Connection settings

| Engine | Variables | Defaults |
| --- | --- | --- |
| `sqlite` | `SQLITE_PATH` | `knowledge.sqlite`, opened read-only |
| `postgres` | `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` | `localhost`, `5432` |
| `mysql` | `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` | `localhost`, `3306` |

Set the variables in the shell or in a `.env` file at the project root, which the helper loads when an entity runs; a variable already set wins. Add `.env` to `.gitignore`. A missing setting fails the read with `missing environment variable NAME` instead of falling back to a stored credential.

Install the drivers into the interpreter that runs Factbase, because a Python entity runs in a child of that interpreter:

```sh
.venv/bin/python -m pip install psycopg pymysql
```

## Helper interface

```python
from helpers import db

rows = db.query(project, "postgres", "SELECT ... LIMIT %s", (50,))
```

`query(project, engine, sql, params)` loads `PROJECT/.env`, opens one connection, runs the statement with its parameters, and returns the rows as dictionaries keyed by column name. PostgreSQL and MySQL use `%s` placeholders and SQLite uses `?`. Each call imports its driver, so the helper itself needs none.

## Write a knowledge query

Replace the example SQL with a query of your own and describe the result in the declaration. This entity returns Apple's revenue in China for one fiscal year from a PostgreSQL table:

```python
from helpers import db

FACTBASE_ENTITY = {
    "name": "Apple China Revenue",
    "description": "Apple 在中国市场按财年统计的收入",
    "url": "entities/apple_china_revenue.py",
    "keywords": ["Apple", "China", "revenue"],
    "parameters": {"year": "fiscal year to return, for example FY2024"},
    "source": {"name": "financial_db", "description": "内部财报数据库"},
}


def get(context, params):
    sql = "SELECT fiscal_year, revenue FROM apple_china_revenue WHERE fiscal_year = %s"
    return {"sql": sql, "rows": db.query(context["project"], "postgres", sql, (params["year"],))}
```

```sh
$FB register entities/apple_china_revenue.py
$FB read apple_china_revenue --params '{"year": "FY2024"}'
```

Keep queries read-only and return decimal columns as they come: `read` encodes `Decimal` as an exact decimal string. Pass values as parameters, never by formatting them into SQL. A result is limited to `--max-rows` rows (1000 by default), so filter in SQL and expose the filter as a parameter. Databases and networks stay in the project's own code: do not add them to Factbase as connectors.
