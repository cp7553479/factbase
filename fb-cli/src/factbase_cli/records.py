import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation

ID = r"[\w:-]+"


def dump(x):
    return json.dumps(
        x, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def uid(x):
    return hashlib.sha256(dump(x).encode()).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def integer_in(value, minimum, maximum=None):
    """Test an integer range without treating booleans as counts."""
    return type(value) is int and value >= minimum and (maximum is None or value <= maximum)


def instant(s):
    d = datetime.fromisoformat(s)
    require(d.tzinfo or len(s) == 10, "timezone required")
    return (
        (d if d.tzinfo else d.replace(tzinfo=UTC))
        .astimezone(UTC)
        .isoformat(timespec="microseconds")
    )


def number(v):
    require(type(v) in (str, int), "use decimal strings or integers")
    try:
        d = Decimal(v)
    except InvalidOperation as exc:
        raise ValueError("expected a decimal string or integer") from exc
    require(d.is_finite(), "nonfinite")
    return d


def verify_binding(x, expected):
    keys = (
        "s",
        "p",
        "q",
        "period",
        "dimensions",
        "unit",
        "start",
        "end",
        "value",
        "target",
        "missing",
    )
    actual = {key: x[key] for key in set(keys).union(expected) if key in x}
    require(dump(actual) == dump(expected), "evidence mismatch")
