"""Small, explicit financial observation profile built on ordinary entities."""

from decimal import Decimal, InvalidOperation

from .records import instant, require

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
    # Dynamic metadata is deliberately descriptive: it never changes the
    # observation value or silently selects a newer revision.
    for field in ("observed", "collected", "fetched"):
        if field in data:
            require(isinstance(data[field], str) and data[field], f"invalid {field}")
            try:
                data[field] = instant(data[field])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"invalid {field}") from exc
    if "valid_time" in data:
        require(
            isinstance(data["valid_time"], dict)
            and data["valid_time"].get("type") in ("instant", "interval"),
            "invalid valid_time",
        )
        valid = data["valid_time"]
        key = "at" if valid["type"] == "instant" else "start"
        require(isinstance(valid.get(key), str), "invalid valid_time boundary")
        try:
            valid[key] = instant(valid[key])
        except (TypeError, ValueError) as exc:
            raise ValueError("invalid valid_time boundary") from exc
        if valid["type"] == "interval":
            require(isinstance(valid.get("end"), str), "invalid valid_time boundary")
            try:
                valid["end"] = instant(valid["end"])
            except (TypeError, ValueError) as exc:
                raise ValueError("invalid valid_time boundary") from exc
    if "state" in data:
        require(
            data["state"] in ("dynamic", "cached", "stale", "failed"), "invalid state"
        )
    if "superseded_by" in data:
        require(isinstance(data["superseded_by"], (str, dict)), "invalid superseded_by")
    if "dependencies" in data:
        require(isinstance(data["dependencies"], list), "dependencies must be a list")
    return data
