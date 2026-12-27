"""Append source disclosures and save calculations outside live reads."""

from decimal import Decimal


def _insert(db, table, fields):
    columns = ", ".join('"' + key.replace('"', '""') + '"' for key in fields)
    params = ", ".join("?" for _ in fields)
    db.execute(f"INSERT INTO {table} ({columns}) VALUES ({params})", tuple(fields.values()))


def _exact(value):
    if value is not None:
        if isinstance(value, float):
            raise TypeError("Pass the exact decimal text")
        amount = Decimal(value)
        if not amount.is_finite():
            raise ValueError("Expected a finite amount")
        value = format(amount, "f")
    return value


def disclose(db, *, value=None, **fields):
    if "bound_value" in fields:
        fields["bound_value"] = _exact(fields["bound_value"])
    _insert(db, "financial_disclosure", dict(fields, value=_exact(value)))


def record_calculation(db, *, company_id, calculation_id, revision, inputs, value=None, **fields):
    key = dict(company_id=company_id, calculation_id=calculation_id, revision=revision)
    _insert(db, "financial_calculation", dict(fields, **key, value=_exact(value)))
    for item in inputs:
        _insert(db, "financial_calculation_input", dict(**key, **item))
