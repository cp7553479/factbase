"""Shared database access for the Python entities of this project.

Connection settings come from environment variables, optionally loaded from a
`.env` file in the project root. A driver is imported only when its engine is
used. Each query runs one statement and never commits: knowledge is written
through Factbase, not through this helper.
"""

import os
from contextlib import closing
from pathlib import Path


def load_env(project):
    """Load `KEY=VALUE` lines from `PROJECT/.env`; set variables win."""
    env = Path(project) / ".env"
    if not env.is_file():
        return
    for line in env.read_text(encoding="utf8").splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.strip().startswith("#"):
            key = key.strip().removeprefix("export ")
            os.environ.setdefault(key, value.strip().strip("\"'"))


def setting(name, default=None):
    value = os.environ.get(name, default)
    if value in (None, ""):
        raise ValueError("missing environment variable " + name)
    return value


def connect(engine):
    """Open one connection; settings are read when the entity runs."""
    if engine == "postgres":
        import psycopg

        return psycopg.connect(
            host=setting("PGHOST", "localhost"),
            port=int(setting("PGPORT", "5432")),
            user=setting("PGUSER"),
            password=setting("PGPASSWORD"),
            dbname=setting("PGDATABASE"),
        )
    if engine == "mysql":
        import pymysql

        return pymysql.connect(
            host=setting("MYSQL_HOST", "localhost"),
            port=int(setting("MYSQL_PORT", "3306")),
            user=setting("MYSQL_USER"),
            password=setting("MYSQL_PASSWORD"),
            database=setting("MYSQL_DATABASE"),
        )
    if engine == "sqlite":
        import sqlite3

        path = Path(setting("SQLITE_PATH", "knowledge.sqlite")).resolve()
        return sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
    raise ValueError("unknown engine: " + engine)


def query(project, engine, sql, params=()):
    """Run one query and return its rows as dictionaries."""
    load_env(project)
    with closing(connect(engine)) as conn, closing(conn.cursor()) as cursor:
        if params:
            cursor.execute(sql, params)
        else:
            cursor.execute(sql)
        names = [column[0] for column in cursor.description]
        return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
