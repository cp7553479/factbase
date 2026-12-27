# Database helpers and examples

A Python entity declares what it can answer. Its `get(context, params)` function imports a normal project module and runs a parameterized query. Factbase stores the declaration and file revision. Each live read obtains fresh rows from the selected database.

## List database tables

Follow [Install](../../README.md#install) to set `FB_ROOT`, `FB` and `PYTHON`. Copy the shared helper and three independent table queries into a temporary project. This example uses the `sqlite3` command and the standard Python SQLite driver.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
export SQLITE_PATH=knowledge.sqlite
"$FB" init
mkdir helpers entities
EXAMPLES="$FB_ROOT/references/entities"
cp "$EXAMPLES/db.py" helpers/
cp "$EXAMPLES/sqlite_example.py" "$EXAMPLES/postgres_example.py" "$EXAMPLES/mysql_example.py" entities/
sqlite3 knowledge.sqlite 'CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)'
"$FB" register entities --recursive
"$FB" find tables --source-kind python --limit 1 --json
"$FB" read sqlite_example --params '{"limit":5}' --json
```

A reminder about a missing `entities/README.md` does not affect registration. For a directory summary, [write and register one](directory-readme.md).

The search returns three matches in total and one on this page. Only the last command runs an entity. Its `data.rows` contains `[{"name":"revenue"}]`. The helper opens SQLite read-only, so create the database before the first read. The file `knowledge.sqlite` holds example business data. Factbase stores revisions and the graph separately in `.factbase/facts.sqlite`.

## One entity per metric

Use a separate file for each metric so that a model can retrieve total and regional sales independently. Keep the SQL in one shared helper. Continue in the temporary directory and use the synthetic values below. The names illustrate scope. The amounts are fictional.

```sh
sqlite3 knowledge.sqlite "CREATE TABLE net_sales(period TEXT PRIMARY KEY, amount TEXT);
INSERT INTO net_sales VALUES ('FY2024Q1','120000.00'),('FY2024Q2','90000.00');
CREATE TABLE greater_china_sales(period TEXT PRIMARY KEY, amount TEXT);
INSERT INTO greater_china_sales VALUES ('FY2024Q1','18000.00'),('FY2024Q2','13500.00');"
```

Save this as `helpers/metrics.py`. The entity chooses the table from its own code. Never take the table name from request parameters. Bind each period as a value.

```python
from helpers import db


def by_period(project, engine, table, periods):
    if not periods:
        return []
    mark = "?" if engine == "sqlite" else "%s"
    marks = ", ".join([mark] * len(periods))
    sql = f"SELECT period, amount FROM {table} WHERE period IN ({marks}) ORDER BY period"
    return db.query(project, engine, sql, tuple(periods))
```

Save the total as `entities/net_sales.py`.

```python
from helpers import metrics

FACTBASE_ENTITY = {
    "rdfs:label": "Apple Net Sales",
    "rdfs:comment": "Total net sales by fiscal quarter",
    "url": "entities/net_sales.py",
    "keywords": ["Apple", "net sales"],
    "parameters": {"periods": "Fiscal quarters such as FY2024Q1 and FY2024Q2"},
    "source": {"name": "financial_db"},
}


def get(context, params):
    return {"rows": metrics.by_period(context["project"], "sqlite", "net_sales", params["periods"])}
```

Save the regional metric as `entities/greater_china_sales.py`.

```python
from helpers import metrics

FACTBASE_ENTITY = {
    "rdfs:label": "Apple Greater China Net Sales",
    "rdfs:comment": "Greater China net sales by fiscal quarter",
    "url": "entities/greater_china_sales.py",
    "keywords": ["Apple", "Greater China", "net sales"],
    "parameters": {"periods": "Fiscal quarters such as FY2024Q1 and FY2024Q2"},
    "source": {"name": "financial_db"},
}


def get(context, params):
    return {"rows": metrics.by_period(context["project"], "sqlite", "greater_china_sales", params["periods"])}
```

Register both entities. An empty list selects no rows. A change to the database alone updates the next live result without changing the entity revision.

```sh
"$FB" register entities/net_sales.py
"$FB" register entities/greater_china_sales.py
"$FB" find "net sales" --source-kind python --json
"$FB" read net_sales --params '{"periods":["FY2024Q2","FY2024Q1"]}' --json
"$FB" read greater_china_sales --params '{"periods":["FY2024Q1","FY2024Q2"]}' --json
"$FB" read net_sales --params '{"periods":[]}' --json
sqlite3 knowledge.sqlite "UPDATE net_sales SET amount='90500.00' WHERE period='FY2024Q2'"
"$FB" read net_sales --params '{"periods":["FY2024Q2"]}' --json
```

The first read returns `120000.00` and `90000.00` in period order. The regional read returns `18000.00` and `13500.00`. The last result contains `90500.00` at `factbase://net_sales#1`. Use `--max-rows` to cap returned rows. Apply filters in SQL to limit work in the database.

## Connection settings

[db.py](db.py) reads the environment first and fills missing settings from `.env` at the project root. For local values, write one `KEY=VALUE` per line and exclude `.env` from Git. Use read-only database credentials. The helper imports a driver only when its engine runs.

| Engine | Entity | Settings | Defaults |
| --- | --- | --- | --- |
| `sqlite` | [sqlite_example.py](sqlite_example.py) | `SQLITE_PATH` | `knowledge.sqlite`, opened read-only |
| `postgres` | [postgres_example.py](postgres_example.py) | `PGHOST`, `PGPORT`, `PGUSER`, `PGPASSWORD`, `PGDATABASE` | `localhost`, `5432` |
| `mysql` | [mysql_example.py](mysql_example.py) | `MYSQL_HOST`, `MYSQL_PORT`, `MYSQL_USER`, `MYSQL_PASSWORD`, `MYSQL_DATABASE` | `localhost`, `3306` |

For an external database, install its driver into the same interpreter as Factbase with `"$PYTHON" -m pip install psycopg` or `"$PYTHON" -m pip install pymysql`. Set the connection variables and read `postgres_example` or `mysql_example` with `--params '{"limit":5}'`. Each lists non-system tables. Missing required settings fail with `missing environment variable NAME`.

`db.query(project, engine, sql, params)` executes one parameterized statement and returns dictionaries keyed by column name. Bind values with `?` for SQLite and `%s` for PostgreSQL and MySQL. Return database `Decimal` values directly so the [Python reader](python-entities.md) can serialize them as exact decimal strings.
