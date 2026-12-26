"""Save calculated results explicitly, outside live entity reads."""

import sqlite3
from contextlib import closing

from database.financial import DATABASE, margin


def record(project, **selection):
    result = margin(project, **selection)
    sql = """
        INSERT INTO net_margin (as_of, formula, formula_version, percent,
                                profit_id, profit_revision, revenue_id, revenue_revision)
        VALUES (:as_of, :formula, :formula_version, :percent,
                :profit_id, :profit_revision, :revenue_id, :revenue_revision)
    """
    with closing(sqlite3.connect(project / DATABASE)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        return [db.execute(sql, result | row).lastrowid for row in result["rows"] if row["percent"] is not None]
