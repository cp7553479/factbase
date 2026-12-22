"""Optional local PDF reader. Layout rules are project data, never document instructions."""

import hashlib
from collections import defaultdict

from ..records import number, require, uid


def layout(page, region=None):
    """Cluster text runs sharing a baseline, keeping page-local row coordinates."""
    runs = []
    for block in page.get_text("dict", flags=0)["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"]).strip()
            if text:
                rect = line["bbox"]
                if region:
                    x, y = rect[0] / page.cropbox.width, rect[1] / page.cropbox.height
                    if not (region[0] <= x < region[2] and region[1] <= y < region[3]):
                        continue
                runs.append((line["spans"][0]["origin"][1], rect[0], text, rect))
    groups = []
    for y, x, text, rect in sorted(runs):
        if not groups or y - groups[-1][0] > 2:
            groups.append((y, []))
        groups[-1][1].append((x, text, rect))
    result = []
    for _, group in groups:
        coords = list(zip(*(item[2] for item in group)))
        bbox = [round(f(axis), 2) for f, axis in zip((min, min, max, max), coords)]
        result.append((" ".join(t for _, t, _ in sorted(group)), bbox))
    return result


def identified(**data):
    return {"id": uid(data), **data}


def fields(obj, allowed):
    require(isinstance(obj, dict) and obj, "expected nonempty mapping")
    extra = set(obj) - set(allowed.split())
    require(not extra, f"unknown mapping fields: {extra}")


def value_of(raw, column, regex):
    if raw in column.get("missing", []):
        return {
            "value": None,
            "missing": raw,
            **({"unit": column["unit"]} if "unit" in column else {}),
        }
    kind = column.get("type", "decimal")
    if kind == "text":
        return {"value": raw}
    if kind == "entity":
        return {"target": column.get("prefix", "") + raw}
    require(kind == "decimal", "unsupported column type")
    require(
        regex.fullmatch(r"[+-]?(?:\d+|\d{1,3}(?:,\d{3})+)(?:\.\d+)?", raw),
        f"invalid decimal: {raw}",
    )
    return {"value": str(number(raw.replace(",", ""))), "unit": column["unit"]}


def prepare(args, folder):
    try:
        import pymupdf
        import regex
        from ruamel.yaml import YAML
    except ImportError as e:
        raise ValueError("PDF support requires factbase[pdf]") from e
    source = args.source or args.pdf.resolve().as_uri()
    mapping = {}
    if not args.pages:
        path = args.mapping or folder / "mapping.yaml"
        require(path.is_file(), f"missing mapping: {path}")
        mapping = YAML(typ="safe", pure=True).load(path.read_text(encoding="utf8"))
        fields(mapping, "subject tables checks header region")
    region = mapping.get("region")
    if region is not None:
        require(
            len(region) == 4
            and 0 <= region[0] < region[2] <= 1
            and 0 <= region[1] < region[3] <= 1,
            "invalid region",
        )
    raw = args.pdf.read_bytes()
    fingerprint = hashlib.sha256(raw).hexdigest()
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        require(doc.is_pdf and not doc.needs_pass, "expected an unlocked PDF")
        pages = [layout(page, region) for page in doc]
        if "header" in mapping:
            header = doc[0].get_text()
            require(
                regex.search(mapping["header"], header, timeout=0.2),
                "unexpected document header",
            )
    require(any(pages), "no text layer; OCR required")
    texts = ["\n".join(row for row, _ in lines) for lines in pages]
    preview = {
        "source": source,
        "sha256": fingerprint,
        "page_count": len(pages),
        "empty_pages": [n for n, p in enumerate(pages, 1) if not p],
    }
    if args.pages:
        return {**preview, "pages": texts}, []
    subject = mapping["subject"]
    require(isinstance(subject, str) and subject, "subject must be a string")
    records = {subject: {"kind": "entity", "id": subject}}
    candidates = []
    refs = defaultdict(list)
    counts = {}
    for table, rule in mapping["tables"].items():
        fields(rule, "start stop pattern columns predicate optional once scope")
        if "scope" in rule:
            require(isinstance(rule["scope"], str) and rule["scope"], "invalid scope")
        start = regex.compile(rule["start"]) if "start" in rule else None
        stop = regex.compile(rule["stop"]) if "stop" in rule else None
        pattern = regex.compile(rule["pattern"], regex.MULTILINE)
        require(
            "predicate" in rule or "label" in pattern.groupindex,
            "missing label capture or predicate",
        )
        columns = rule["columns"]
        for name, col in columns.items():
            fields(col, "period type unit missing prefix predicate many")
            if "many" in col:
                require(
                    col.get("type") == "entity" and isinstance(col["many"], bool),
                    "many requires an entity column and a boolean",
                )
            require(name in pattern.groupindex, f"missing capture {name}")
            require(
                isinstance(col["period"], str) and col["period"], "quote period strings"
            )
        active = start is None
        finished = False
        counts[table] = 0
        for n, lines in enumerate(pages, 1):
            if finished:
                break
            text = texts[n - 1]
            document = identified(
                kind="document",
                url=source,
                sha256=fingerprint,
                page=n,
                text=text,
                region=region,
            )
            offset = 0
            selected = []
            boxes = []
            for line, bbox in lines:
                if active and stop and stop.fullmatch(line, timeout=0.1):
                    active = False
                    finished = rule.get("once", False)
                if not finished and start and start.fullmatch(line, timeout=0.1):
                    active = True
                if active:
                    selected.append(line)
                else:
                    selected.append(" " * len(line))
                boxes.append((offset, offset + len(line), bbox))
                offset += len(line) + 1
            try:
                matches = list(pattern.finditer("\n".join(selected), timeout=0.5))
            except TimeoutError as e:
                raise ValueError(f"pattern timeout: {table} page {n}") from e
            for match in matches:
                begin, end = match.span()
                quote = text[begin:end]
                require(
                    quote.strip() and quote == match[0],
                    "match crosses an inactive region",
                )
                label = (
                    rule.get("predicate") or "".join(match.captures("label")).strip()
                )
                require(label, "empty predicate")
                location = {
                    "source": document["id"],
                    "url": source,
                    "page": n,
                    "quote": quote,
                    "offset": begin,
                    "boxes": [b for lo, hi, b in boxes if lo < end and hi > begin],
                }
                records[document["id"]] = document
                for name, col in columns.items():
                    raw_value = match[name]
                    if raw_value is None:
                        continue
                    payload = value_of(raw_value.strip(), col, regex)
                    qualifiers = {"table": table, "row": label}
                    if "scope" in rule:
                        qualifiers["scope"] = rule["scope"]
                    if "target" in payload:
                        target = payload["target"]
                        if col.get("many"):
                            qualifiers["member"] = target
                        records.setdefault(target, {"kind": "entity", "id": target})
                    binding = dict(
                        s=subject,
                        p=col.get("predicate", label),
                        period=col["period"],
                        q=qualifiers,
                        **payload,
                    )
                    evidence = identified(kind="evidence", binding=binding, **location)
                    records[evidence["id"]] = evidence
                    claim = identified(
                        kind="claim", evidence=[evidence["id"]], **binding
                    )
                    require(
                        claim["id"] not in records,
                        "duplicate candidate; distinguish column periods or predicates",
                    )
                    records[claim["id"]] = claim
                    refs[table, name, label].append(claim["id"])
                    candidates.append(
                        {"claim": claim, "citation": evidence, "column": name}
                    )
                    counts[table] += 1
        require(
            counts[table] or rule.get("optional") is True,
            f"no candidates in table {table}",
        )
    require(candidates, "no candidates")
    checks = []
    for check in mapping.get("checks", []):
        fields(check, "table column left op right expected tolerance")
        ids = []
        for key in ("left", "right", "expected"):
            found = refs[check["table"], check["column"], check[key]]
            require(
                len(found) == 1, f"expected one row for {check[key]}, got {len(found)}"
            )
            ids.append(found[0])
        require(check["op"] in ("+", "-", "*", "/"), "unsupported check operator")
        formula = identified(
            kind="formula", expression=f"@{ids[0]}.value {check['op']} @{ids[1]}.value"
        )
        records[formula["id"]] = formula
        tolerance = number(check.get("tolerance", "0"))
        require(tolerance >= 0, "negative tolerance")
        checks.append(
            {
                "formula": formula,
                "verify": [formula["id"], ids[2], str(tolerance)],
            }
        )
    preview.update(candidates=candidates, counts=counts, checks=checks)
    preview["digest"] = uid([mapping, preview])
    return preview, list(records.values())
