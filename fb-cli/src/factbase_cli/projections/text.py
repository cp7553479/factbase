"""Text and page windows shared by search, navigation, and evidence."""

from ..integrations.okf import is_python
from ..reasoning.ontology import properties
from ..records import dump, integer_in, require

PDF_REQUIRED = "install factbase-cli[pdf]"


def fields(row):
    yield "id", row["id"]
    yield "name", row["name"]
    yield "type", row["type"]
    if row["path"]:
        yield "path", row["path"]
    if row["body"] is not None:
        yield "body", row["body"]
    for key, value in properties(row).items():
        if key not in ("id", "name", "title", "type", "path", "body"):
            yield key, value if isinstance(value, str) else dump(value)


def pages(store, row):
    if not row["path"] or row["body"] is not None or is_python(row):
        return {}, None
    try:
        raw = store.resource(row)
    except (OSError, ValueError) as exc:
        return {}, str(exc)
    if row["format"] != "pdf" and not row["path"].lower().endswith(".pdf"):
        if (row["data"].get("media_type") or "").startswith("text/") or row["format"] in ("py", "js", "ts", "json", "sql"):
            try:
                return {"1": raw.decode("utf8")}, None
            except UnicodeDecodeError:
                return {}, "unsupported text encoding"
        return {}, "unsupported format"
    try:
        import pymupdf

        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            text = {str(i): page.get_text() for i, page in enumerate(doc, 1)}
    except ImportError:
        return {}, PDF_REQUIRED
    except Exception as exc:  # noqa: BLE001 - optional extractor must not block registration
        return {}, f"PDF: {exc}"
    blank = [k for k, v in text.items() if not v.strip()]
    return text, ("no text layer: " + ",".join(blank)) if blank else None


def select_text(store, row, field, page):
    if page is not None:
        require(integer_in(page, 1), "invalid page")
        require(field in (None, "page"), "page conflicts with field")
        text, issue = pages(store, row)
        require(str(page) in text and text[str(page)].strip(), issue or "missing page")
        value = text[str(page)]
        field = "page"
    else:
        values = dict(fields(row))
        field = field or (
            "body" if "body" in values else "text" if "text" in values else "value"
        )
        require(field in values, "unknown field: " + field)
        value = values[field]
    return field, value
