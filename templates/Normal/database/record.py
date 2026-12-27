"""Append source disclosures and save calculations outside live reads."""

import sqlite3
from contextlib import closing
from decimal import Decimal
from pathlib import Path

from database.financial import DATABASE, margin


def disclose(db, *, value=None, **fields):
    if value is not None:
        if isinstance(value, float):
            raise TypeError("Pass the exact decimal text")
        amount = Decimal(value)
        if not amount.is_finite():
            raise ValueError("Expected a finite amount")
        value = format(amount, "f")
    fields["value"] = value
    columns = ", ".join('"' + key.replace('"', '""') + '"' for key in fields)
    params = ", ".join("?" for _ in fields)
    db.execute(f"INSERT INTO financial_disclosure ({columns}) VALUES ({params})", tuple(fields.values()))


def record_margin(project, **selection):
    result = margin(project, **selection)
    sql = """
        INSERT INTO net_profit_margin (company_id, as_of, formula, formula_version, percent,
                                profit_id, profit_revision, revenue_id, revenue_revision)
        VALUES (:company_id, :as_of, :formula, :formula_version, :percent,
                :profit_id, :profit_revision, :revenue_id, :revenue_revision)
    """
    with closing(sqlite3.connect(Path(project) / DATABASE)) as db, db:
        db.execute("PRAGMA foreign_keys = ON")
        return [db.execute(sql, result | row).lastrowid for row in result["rows"] if row["percent"] is not None]
