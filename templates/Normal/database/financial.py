"""Read disclosure slices from the project's financial database."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DATABASE = Path("database/financial.sqlite")


def query(project, sql, bindings, limit=20, offset=0):
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError("Expected limit 1–1000 and non-negative offset")
    uri = (Path(project) / DATABASE).resolve().as_uri()
    with closing(sqlite3.connect(uri + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        rows = [dict(row) for row in db.execute(sql + " LIMIT ? OFFSET ?", (*bindings, limit + 1, offset))]
    return {"rows": rows[:limit], "next_offset": offset + limit if len(rows) > limit else None}


def cutoff(as_of):
    if as_of is None:
        instant = datetime.now(timezone.utc)
    else:
        if "T" not in as_of:
            as_of += "T23:59:59Z"
        instant = datetime.strptime(as_of, "%Y-%m-%dT%H:%M:%SZ")
    return instant.strftime("%Y-%m-%dT%H:%M:%SZ")


def visible(as_of, filters, history=False, comparability_basis_id=None):
    at = cutoff(as_of)
    conditions = ["effective_at <= ?", "(report_id IS NULL OR disclosed_at <= ?)"]
    args = [at, at]
    for key, value in filters.items():
        if key not in {"statement", "company_id", "financial_statement_item_id", "field", "observation_id",
                       "period_start", "period_end", "period_kind", "scope", "segment", "basis", "currency",
                       "normalized_unit", "revision"}:
            raise ValueError(f"Unknown filter: {key}")
        if key == "financial_statement_item_id" and "__period_" not in str(value):
            key = "field"
        conditions.append(f"{key} = ?")
        args.append(value)
    sql = f"SELECT * FROM disclosure_evidence WHERE {' AND '.join(conditions)}"
    if not history:
        sql = f"""
            WITH eligible AS ({sql})
            SELECT e.* FROM eligible e JOIN (
                SELECT company_id, observation_id, max(revision) AS revision FROM eligible GROUP BY company_id, observation_id
            ) USING (company_id, observation_id, revision)
        """
    if comparability_basis_id is not None:
        sql = f"SELECT * FROM ({sql}) WHERE comparability_basis_id = ?"
        args.append(comparability_basis_id)
    return at, sql, args


def read(project, *, as_of=None, history=False, comparability_basis_id=None, limit=20, offset=0, **filters):
    at, sql, args = visible(as_of, filters, history, comparability_basis_id)
    sql += " ORDER BY period_end DESC, company_id, observation_id, revision DESC"
    return {"as_of": at, **query(project, sql, args, limit, offset)}


def trace(project, *, company_id, calculation_id, revision, limit=20, offset=0):
    """Read a stored result and its direct input keys at their recorded revisions."""
    key = (company_id, calculation_id, revision)
    where = " WHERE company_id = ? AND calculation_id = ? AND revision = ?"
    results = query(project, "SELECT * FROM financial_calculation" + where, key)
    if not results["rows"]:
        raise KeyError(key)
    inputs = query(project, "SELECT * FROM financial_calculation_input" + where + " ORDER BY role", key, limit, offset)
    return {"result": results["rows"][0], "inputs": inputs["rows"], "next_offset": inputs["next_offset"]}
