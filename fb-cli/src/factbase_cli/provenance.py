"""Evidence and locator validation over Store revisions and project files."""

import re
from urllib.parse import urlsplit

from .records import instant, require


def locate_file(store, locator):
    """Verify the project-file position bound to a node or relation."""
    require(
        isinstance(locator, dict)
        and isinstance(locator.get("path"), str)
        and locator["path"]
        and set(locator) <= {"path", "line", "count", "quote"},
        "invalid file locator",
    )
    line, count, quote = (locator.get(key) for key in ("line", "count", "quote"))
    require(
        all(type(n) is int and n > 0 for n in (line, count) if n is not None)
        and (quote is None or isinstance(quote, str) and quote),
        "invalid file locator",
    )
    file = store.local(locator["path"])
    require(file.is_file(), "missing locator file: " + locator["path"])
    if line is None and count is None and quote is None:
        return
    try:
        text = file.read_text(encoding="utf8")
    except UnicodeDecodeError as exc:
        raise ValueError("locator requires a text file: " + locator["path"]) from exc
    starts = [0] + [match.end() for match in re.finditer("\n", text)]
    first = line or 1
    last = first + count - 1 if count is not None else len(starts)
    require(
        first <= last <= len(starts), "file locator out of range: " + locator["path"]
    )
    window = text[starts[first - 1] : starts[last] if last < len(starts) else len(text)]
    require(
        quote is None or quote in window, "locator quote mismatch: " + locator["path"]
    )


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
            from .projections.text import select_text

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
