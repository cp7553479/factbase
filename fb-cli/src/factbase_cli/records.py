import hashlib
import json
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit


def dump(x):
    return json.dumps(
        x, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def uid(x):
    return hashlib.sha256(dump(x).encode()).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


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


def locate(store, citation):
    """Validate the locator against the exact cited source revision."""
    require(isinstance(citation.get("binding", {}), dict), "invalid binding")
    if "locator" in citation and "collected" in citation:
        locator = citation["locator"]
        require(
            isinstance(locator, dict) and isinstance(citation.get("metadata"), dict),
            "invalid collection",
        )
        instant(citation["collected"])
        for field in ("page", "line", "column"):
            if field in locator:
                require(
                    type(locator[field]) is int and locator[field] > 0,
                    "invalid " + field,
                )
        result = {k: citation[k] for k in ("locator", "metadata", "collected")}
        require("binding" not in citation, "use verified evidence for binding")
        if "source" not in citation:
            url = urlsplit(citation.get("url", ""))
            require(
                url.scheme in ("http", "https") and url.hostname and not url.username,
                "expected HTTP(S) URL",
            )
            return dict(result, url=citation["url"], verified=False)
        doc = store.get(citation["source"], citation["source_rev"])
        result.update(source=doc["id"], source_rev=doc["rev"], verified=False)
        quoted = "quote" in locator or "offset" in locator
        page = locator.get("page")
        if doc["path"] and doc["body"] is None and page is None:
            store.resource(doc)
        if quoted or page is not None or "field" in locator:
            from .navigation import select_text

            field = locator.get("field")
            require(
                field is None
                or isinstance(field, str)
                and field
                and not field.startswith("_"),
                "invalid field",
            )
            _, text = select_text(store, doc, field, page)
        if quoted:
            quote = locator.get("quote")
            offset = locator.get("offset")
            require(
                isinstance(text, str)
                and isinstance(quote, str)
                and quote
                and type(offset) is int
                and offset >= 0
                and text.startswith(quote, offset),
                "citation mismatch",
            )
            require(
                "line" not in locator
                or text.count("\n", 0, offset) + 1 == locator["line"],
                "line mismatch",
            )
            result["verified"] = True
            require(
                "column" not in locator
                or offset - text.rfind("\n", 0, offset) == locator["column"],
                "column mismatch",
            )
        return result
    require(
        "source" in citation and "source_rev" in citation, "missing citation source"
    )
    doc = store.get(citation["source"], citation["source_rev"])
    src = doc["data"]
    if doc["path"] and doc["body"] is None:
        store.resource(doc)
        boxes = citation.get("boxes")
        require(
            isinstance(boxes, list)
            and boxes
            and all(
                isinstance(box, list)
                and len(box) == 4
                and all(type(x) in (float, int) for x in box)
                and 0 <= box[0] < box[2]
                and 0 <= box[1] < box[3]
                for box in boxes
            ),
            "invalid resource boxes",
        )
        if doc["format"] == "pdf":
            require(
                type(citation.get("page")) is int and citation["page"] > 0,
                "missing page",
            )
    else:
        field = citation.get("field")
        if field:
            require(field in src.get("_fields", ("value",)), "unknown evidence field")
            text = src.get(field)
            if type(text) is int:
                text = str(text)
        else:
            text = src.get(
                "text", doc["body"] if doc["body"] is not None else src.get("value")
            )
        require(isinstance(text, str), "expected text source")
        require(
            text
            and isinstance(citation.get("quote"), str)
            and citation["quote"]
            and type(citation.get("offset")) is int
            and citation["offset"] >= 0
            and text.startswith(citation["quote"], citation["offset"])
            and all(citation.get(k) == src.get(k) for k in ("url", "page")),
            "citation mismatch",
        )
    return {
        "source": doc["id"],
        "source_rev": doc["rev"],
        "sha256": doc["sha256"] or src.get("sha256"),
        **{
            k: citation[k]
            for k in ("quote", "offset", "url", "page", "boxes", "field")
            if k in citation
        },
        **(
            {"resource": src["source"], "resource_rev": src["source_rev"]}
            if "source_rev" in src
            else {}
        ),
    }
