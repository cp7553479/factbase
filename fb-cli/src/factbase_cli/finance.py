"""Small, explicit financial observation profile built on ordinary entities."""

from decimal import Decimal, InvalidOperation

from .records import require

REQUIRED = ("subject", "metric", "value", "period", "currency", "unit")


def observation(data):
    require(isinstance(data, dict), "observation must be an object")
    for field in REQUIRED:
        require(field in data and data[field] not in (None, ""), f"missing {field}")
    require(type(data["value"]) is str, "value must be a decimal string")
    try:
        value = Decimal(data["value"])
    except InvalidOperation as exc:
        raise ValueError("value must be a decimal string") from exc
    require(value.is_finite(), "value must be finite")
    require(isinstance(data["period"], dict), "period must be an object")
    require(data["period"].get("type") in ("instant", "interval"), "invalid period")
    require(
        isinstance(data["currency"], str) and len(data["currency"]) == 3,
        "invalid currency",
    )
    require(isinstance(data["unit"], str) and data["unit"].strip(), "invalid unit")
    if "precision_policy" in data:
        policy = data["precision_policy"]
        require(isinstance(policy, dict), "precision_policy must be an object")
        require(
            type(policy.get("places")) is int and policy["places"] >= 0,
            "invalid precision",
        )
        require(
            policy.get("rounding", "ROUND_HALF_UP") == "ROUND_HALF_UP",
            "unsupported rounding",
        )
    if "quality_status" in data:
        require(
            data["quality_status"]
            in ("unverified", "verified", "estimated", "conflicted"),
            "invalid quality_status",
        )
    return data
