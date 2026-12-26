"""Text and page windows shared by search, the semantic index and excerpts."""

from ..integrations.okf import is_python, markdown_body
from ..reasoning.ontology import names, properties
from ..records import dump, integer_in, require

PDF_REQUIRED = "install factbase-cli[pdf]"


def leaves(key, value):
    if isinstance(value, dict):
        for name, part in value.items():
            yield from leaves(f"{key}.{name}", part)
    elif isinstance(value, list) and any(isinstance(item, (dict, list)) for item in value):
        for i, part in enumerate(value):
            yield from leaves(f"{key}.{i}", part)
    elif isinstance(value, list):
        yield key, "\n\n".join(item if isinstance(item, str) else dump(item) for item in value)
    elif value is not None:
        yield key, value if isinstance(value, str) else dump(value)


def fields(row):
    for key in ("id", "rdfs:label", "rdf:type"):
        yield key, row[key]
    if row["path"]:
        yield "path", row["path"]
    inline = row["format"] == "markdown" and not row["path"]
    if row["body"] is not None or inline:
        yield "body", markdown_body(row)
    for key, value in properties(row).items():
        if key in ("id", "rdfs:label", "rdf:type", "path", "url", "parsed", "header"):
            continue
        if (inline and key == "value") or (key == "body" and (row["path"] or inline)):
            continue
        if key == "aliases" and not names(value):
            continue
        yield from leaves(key, value)


def sections(row, pages):
    for field, value in fields(row):
        yield field, 0, value
    for page, value in pages.items():
        yield "body", int(page), value


def pages(store, row):
    if not row["path"] or row["body"] is not None or is_python(row):
        return {}, None
    try:
        raw = store.resource(row)
    except (OSError, ValueError) as exc:
        return {}, str(exc)
    if row["format"] != "pdf" and not row["path"].lower().endswith(".pdf"):
        if (row["data"].get("media_type") or "").startswith("text/") or row["format"] in (
            "py",
            "js",
            "ts",
            "json",
            "sql",
        ):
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
        require(field in (None, "page", "body"), "page conflicts with field")
        text, issue = pages(store, row)
        require(str(page) in text and text[str(page)].strip(), issue or "missing page")
        value = text[str(page)]
        field = "page"
    else:
        values = dict(fields(row))
        field = field or ("body" if "body" in values else "text" if "text" in values else "value")
        props = properties(row)
        if field in props and isinstance(props[field], dict):
            value = dump(props[field])
        else:
            require(field in values, "unknown field: " + field)
            value = values[field]
    return field, value
