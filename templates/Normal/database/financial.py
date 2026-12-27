"""Read disclosure slices from the project's financial database."""

import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

DATABASE = Path("database/financial.sqlite")
FORMULA = "net_profit / revenue * 100"
FORMULA_VERSION = 1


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
        if key not in {"statement", "company_id", "financial_statement_item_id", "observation_id", "period_start", "period_end",
                       "scope", "segment", "basis", "currency", "normalized_unit"}:
            raise ValueError(f"Unknown filter: {key}")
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


def margin(project, *, as_of=None, comparability_basis_id=None, limit=20, offset=0, **filters):
    at, inputs, args = visible(as_of, dict(filters, statement="income"), comparability_basis_id=comparability_basis_id)
    sql = f"""
        WITH current_inputs AS ({inputs})
        SELECT company_id, period_start, period_end, scope, segment, basis, comparability_basis_id, currency, normalized_unit,
               p.observation_id AS profit_id, p.revision AS profit_revision, p.value AS profit,
               p.report_id AS profit_report, p.source_ref AS profit_source, p.status AS profit_status,
               r.observation_id AS revenue_id, r.revision AS revenue_revision, r.value AS revenue,
               r.report_id AS revenue_report, r.source_ref AS revenue_source, r.status AS revenue_status
        FROM current_inputs p JOIN current_inputs r
        USING (company_id, period_start, period_end, scope, segment, basis, comparability_basis_id, currency, normalized_unit)
        WHERE p.financial_statement_item_id = 'net_profit' AND r.financial_statement_item_id = 'revenue'
          AND p.report_id IS NOT NULL AND r.report_id IS NOT NULL
        ORDER BY period_end DESC, company_id, profit_id
    """
    result = query(project, sql, args, limit, offset)
    for row in result["rows"]:
        row["sources"] = [{"account": key, "source_ref": row.pop(key + "_source")} for key in ("profit", "revenue")]
        profit, revenue = row["profit"], row["revenue"]
        row["percent"] = None
        if profit is not None and revenue is not None and (denominator := Fraction(revenue)):
            percent = Fraction(profit) * 100 / denominator
            row["percent"] = format(Decimal(f"{round(percent * 10_000)}e-4"), "f")
    return {"formula": FORMULA, "formula_version": FORMULA_VERSION, "as_of": at, **result}


def trace(project, calculation_id):
    sql = """
        SELECT m.*, e.* FROM net_profit_margin m JOIN disclosure_evidence e
          ON e.company_id = m.company_id AND (observation_id, revision) IN ((profit_id, profit_revision), (revenue_id, revenue_revision))
        WHERE calculation_id = ? ORDER BY financial_statement_item_id
    """
    return query(project, sql, (calculation_id,))
