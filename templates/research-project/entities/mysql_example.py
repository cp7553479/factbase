"""List the tables of the MySQL server."""

from helpers import db

FACTBASE_ENTITY = {
    "rdfs:label": "MySQL tables",
    "rdfs:comment": "Tables of the MySQL server in every non-system schema",
    "url": "entities/mysql_example.py",
    "keywords": ["mysql", "mariadb", "tables", "schema"],
    "parameters": {"limit": "maximum number of tables to return, default 50"},
    "template": True,
}


def get(context, params):
    sql = "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema NOT IN ('information_schema', 'mysql', 'performance_schema', 'sys') ORDER BY 1, 2 LIMIT %s"
    rows = db.query(context["project"], "mysql", sql, (int(params.get("limit", 50)),))
    return {"sql": sql, "rows": rows}
