"""List the tables of the PostgreSQL database."""

from helpers import db

FACTBASE_ENTITY = {
    "rdfs:label": "PostgreSQL tables",
    "rdfs:comment": "Tables of the PostgreSQL database in every non-system schema",
    "url": "entities/postgres_example.py",
    "keywords": ["postgres", "postgresql", "tables", "schema"],
    "parameters": {"limit": "maximum number of tables to return, default 50"},
    "template": True,
}


def get(context, params):
    sql = "SELECT table_schema, table_name FROM information_schema.tables WHERE table_schema NOT IN ('information_schema', 'pg_catalog') ORDER BY 1, 2 LIMIT %s"
    rows = db.query(context["project"], "postgres", sql, (int(params.get("limit", 50)),))
    return {"sql": sql, "rows": rows}
