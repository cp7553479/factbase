"""List the tables of the project SQLite database."""

from helpers import db

FACTBASE_ENTITY = {
    "rdfs:label": "SQLite tables",
    "rdfs:comment": "Tables of the project SQLite database",
    "url": "entities/sqlite_example.py",
    "keywords": ["sqlite", "tables", "schema"],
    "parameters": {"limit": "maximum number of tables to return, default 50"},
    "template": True,
}


def get(context, params):
    sql = "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name LIMIT ?"
    rows = db.query(context["project"], "sqlite", sql, (int(params.get("limit", 50)),))
    return {"sql": sql, "rows": rows}
