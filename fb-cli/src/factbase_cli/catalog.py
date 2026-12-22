"""Revision-local text locators and disposable FTS candidate index."""

import json
import re
import sqlite3
from difflib import SequenceMatcher
from fnmatch import fnmatchcase
from functools import lru_cache
from time import monotonic

from .contracts import SearchHit
from .graph import active, edges
from .ontology import properties
from .records import dump, require


def make_hit(info, **extras):
    """Convert the established result mapping into the shared serializable hit."""
    base = {
        key: info.get(key, extras.pop(key, None))
        for key in SearchHit.__dataclass_fields__
        if key != "extras"
    }
    base["source_kind"] = base["source_kind"] or "database"
    return SearchHit(**base, extras=extras).to_dict()


def identity(row):
    group = "relations" if "_ends" in row["data"] else "entities"
    result = {
        **{k: row[k] for k in ("id", "rev", "name", "type")},
        "ref": f"@{row['id']}#{row['rev']}",
        "resource_ref": f"factbase://{row['id']}#{row['rev']}",
        "path": row["path"] or f"{group}/{row['id']}",
        "virtual": "/files/" + row["path"] if row["path"] else f"/{group}/{row['id']}",
    }
    summary = properties(row).get("summary")
    if summary:
        result["summary"] = summary
    return result


def fields(row):
    yield "id", row["id"]
    yield "name", row["name"]
    summary = properties(row).get("summary")
    if summary:
        yield "summary", summary
    yield "type", row["type"]
    if row["path"]:
        yield "path", row["path"]
    if row["body"] is not None:
        yield "body", row["body"]
    for key, value in properties(row).items():
        if key == "_ends":
            for side, ref in zip(("source", "target"), value):
                yield side, ref["id"]
        elif key not in ("id", "name", "title", "type", "path", "_fields", "body"):
            yield key, value if isinstance(value, str) else dump(value)


def pages(store, row):
    if not row["path"] or row["body"] is not None:
        return {}, None
    try:
        raw = store.resource(row)
    except (OSError, ValueError) as exc:
        return {}, str(exc)
    if row["format"] != "pdf" and not row["path"].lower().endswith(".pdf"):
        return {}, "unsupported format"
    try:
        import pymupdf

        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            text = {str(i): page.get_text() for i, page in enumerate(doc, 1)}
    except ImportError:
        return {}, "install factbase[pdf]"
    except Exception as exc:  # noqa: BLE001 - optional extractor must not block registration
        return {}, f"PDF: {exc}"
    blank = [k for k, v in text.items() if not v.strip()]
    return text, ("no text layer: " + ",".join(blank)) if blank else None


def unavailable(exc):
    return (
        str(exc)
        .lower()
        .startswith(("no such module:", "no such tokenizer:", "unknown tokenizer:"))
    )


def index_state(store):
    """Probe the virtual table once per connection, not just its schema entry."""
    if store.catalog_state is None:
        db = store.db
        names = {
            r[0]
            for r in db.execute(
                "select name from sqlite_master where name in ('catalog_fts','catalog_dirty')"
            )
        }
        state = "absent"
        if "catalog_fts" in names:
            try:
                # FTS5 can defer opening the tokenizer until the first MATCH.
                db.execute(
                    "select rowid from catalog_fts where body match ? limit 1",
                    ('"fts-probe"',),
                ).fetchone()
            except sqlite3.OperationalError as exc:
                if not unavailable(exc):
                    raise
                state = "unavailable"
            else:
                state = "dirty" if "catalog_dirty" in names else "ready"
        store.catalog_state = state
    return store.catalog_state


def create(db):
    try:
        db.execute(
            "create virtual table catalog_fts using fts5(key unindexed, revision unindexed, body, pages unindexed, issue unindexed, tokenize='trigram')"
        )
    except sqlite3.OperationalError as exc:
        if not unavailable(exc) and "already exists" not in str(exc):
            raise


def refresh(store, row, *, rebuilding=False):
    db = store.db
    state = index_state(store)
    if state == "unavailable":
        # Committed atomically with the first revision missed by this index.
        db.execute("create table if not exists catalog_dirty (marker integer)")
    if state != "ready":
        return
    history = store.log[row["id"]]
    if not rebuilding and len(history) > 1:
        db.execute("delete from catalog_fts where rowid=?", (history[-2]["seq"],))
    if row["deleted"]:
        return
    parsed = row["data"].get("parsed", {})
    if row["data"].get("kind") == "okf" and parsed.get("searchable") is False:
        return
    text, issue = pages(store, row)
    body = "\n".join([v for _, v in fields(row)] + list(text.values())).casefold()
    db.execute(
        "insert into catalog_fts(rowid,key,revision,body,pages,issue) values(?,?,?,?,?,?)",
        (row["seq"], row["id"], row["rev"], body, dump(text), issue),
    )


def rebuild(store):
    if index_state(store) == "unavailable":
        return "scan"
    store.db.execute("drop table if exists catalog_fts")
    create(store.db)
    store.db.execute("drop table if exists catalog_dirty")
    store.catalog_state = None
    if index_state(store) != "ready":
        return "scan"
    for row in active(store):
        refresh(store, row, rebuilding=True)
    return "fts5"


def matches(path, pattern):
    parts = path.split("/")
    mask = pattern.split("/")

    @lru_cache(None)
    def visit(i, j):
        if j == len(mask):
            return i == len(parts)
        if mask[j] == "**":
            return visit(i, j + 1) or (i < len(parts) and visit(i + 1, j))
        return i < len(parts) and fnmatchcase(parts[i], mask[j]) and visit(i + 1, j + 1)

    return visit(0, 0)


def paginate(items, offset, limit, *, total=None, **info):
    require(offset >= 0 and 1 <= limit <= 1000, "invalid pagination")
    if total is None:
        total = len(items)
        items = items[offset : offset + limit]
    more = total > offset + limit
    return dict(
        items=items,
        offset=offset,
        total=total,
        truncated=more,
        next_offset=offset + limit if more else None,
        **info,
    )


def snippet(line, pos):
    start = max(0, pos - 60)
    return line[start : start + 200]


def resource_cache(db, ids, candidates):
    """Fetch resource status in batches; materialize only candidate pages."""
    cached = {}
    for start in range(0, len(ids), 400):
        batch = ids[start : start + 400]
        placeholders = ",".join("?" for _ in batch)
        cached.update(
            (seq, (None, issue))
            for seq, issue in db.execute(
                f"select rowid,issue from catalog_fts where rowid in ({placeholders})",
                batch,
            )
        )
        wanted = [
            seq
            for seq in batch
            if seq in cached
            and not cached[seq][1]
            and (candidates is None or seq in candidates)
        ]
        if wanted:
            placeholders = ",".join("?" for _ in wanted)
            for seq, data in db.execute(
                f"select rowid,pages from catalog_fts where rowid in ({placeholders})",
                wanted,
            ):
                cached[seq] = (data, cached[seq][1])
    return cached


def query(
    store,
    mode,
    *,
    phrase="",
    pattern="**",
    regex=False,
    fuzzy=False,
    context=0,
    kind=None,
    where=None,
    relation=None,
    target=None,
    offset=0,
    limit=50,
    type=None,
    source_kind=None,
    path=None,
    sort="relevance",
):
    require(0 <= context <= 20, "invalid context")
    require(not target or relation, "target needs relation")
    require(where is None or isinstance(where, dict), "expected field mapping")
    require(
        isinstance(pattern, str)
        and pattern
        and len(pattern) <= 1024
        and pattern.count("/") < 128,
        "invalid path pattern",
    )
    needle = phrase.casefold()
    if mode in ("grep", "search"):
        require(phrase and len(phrase) <= 1024, "invalid phrase")
    require(not fuzzy or mode == "search", "fuzzy matching is only supported by search")
    if regex:
        import regex as engine

        require(
            len(phrase) <= 256 and not re.search(r"\{|\(\?", phrase),
            "unsupported regex",
        )
        try:
            matcher = engine.compile(phrase)
        except engine.error as exc:
            raise ValueError("invalid regex") from exc
        deadline = monotonic() + 2
    missing = []
    linked = (
        {
            e.source
            for e in edges(store, missing)
            if e.relation == relation and (not target or e.target == target)
        }
        if relation
        else None
    )
    use = (
        mode in ("grep", "search")
        and not store.historical
        and index_state(store) == "ready"
    )
    candidates = None
    if use and not regex and not fuzzy and len(needle) >= 3 and "\x00" not in needle:
        candidates = {
            seq
            for (seq,) in store.db.execute(
                "select rowid from catalog_fts where body match ?",
                ('"' + needle.replace('"', '""') + '"',),
            )
        }
    hits = []
    issues = []
    total = 0
    selected = []
    ranked = {}
    for row in active(store):
        info = identity(row)
        if mode == "glob" and not row["path"]:
            continue
        if not matches(info["path"], pattern) or kind and row["type"] != kind:
            continue
        if type is not None and row["type"] != type:
            continue
        if source_kind is not None and source_kind != "database":
            continue
        if path is not None and row["path"] != path:
            continue
        if linked is not None and row["id"] not in linked:
            continue
        if where:
            attrs = properties(row) | info
            if any(
                k not in attrs or dump(attrs[k]) != dump(v) for k, v in where.items()
            ):
                continue
        selected.append((info, row))
    selected.sort(key=lambda pair: (pair[0]["path"], pair[0]["id"]))
    binaries = [
        row["seq"] for _, row in selected if row["path"] and row["body"] is None
    ]
    cache = resource_cache(store.db, binaries, candidates) if use else {}
    for info, row in selected:
        if mode in ("glob", "find"):
            if offset <= total < offset + limit:
                hits.append(info)
            total += 1
            continue
        candidate = candidates is None or row["seq"] in candidates
        text = {}
        if row["path"] and row["body"] is None:
            cached = cache.get(row["seq"])
            if not cached or cached[1]:
                # A missing file or adapter may have returned since indexing.
                text, issue = pages(store, row)
                candidate = True
            else:
                issue = None
                try:
                    store.resource(row)
                    import pymupdf  # noqa: F401 - same capability required for readback
                except ImportError:
                    issue = "install factbase[pdf]"
                except (ValueError, OSError) as exc:
                    issue = str(exc)
                else:
                    if candidate:
                        text = json.loads(cached[0])
            if issue:
                issues.append({"ref": info["ref"], "reason": issue})
        if not candidate:
            continue
        best = None
        sections = [(field, None, value) for field, value in fields(row)]
        sections.extend(("page", int(page), value) for page, value in text.items())
        for field, page, value in sections:
            lines = value.splitlines()
            for n, line in enumerate(lines):
                if regex:
                    require(monotonic() < deadline, "regex budget exceeded")
                    try:
                        match = matcher.search(line, timeout=0.02)
                    except TimeoutError as exc:
                        raise ValueError("regex budget exceeded") from exc
                    if not match:
                        continue
                    pos = match.start()
                else:
                    pos = (
                        line.find(phrase)
                        if mode == "grep"
                        else line.casefold().find(needle)
                    )
                    if pos < 0 and fuzzy:
                        for word in re.finditer(r"\S+", line):
                            if (
                                SequenceMatcher(
                                    None, needle, word.group().casefold()
                                ).ratio()
                                >= 0.8
                            ):
                                pos = word.start()
                                break
                    if pos < 0:
                        continue
                if mode == "search":
                    score = {"name": 5, "id": 4, "path": 3}.get(field, 1) + int(
                        line.casefold() == needle
                    )
                    if best is None or score > best[0]:
                        best = (score, field, page, n, line, pos)
                    continue
                total += 1
                if not offset < total <= offset + limit:
                    continue
                hit = make_hit(
                    info,
                    field=field,
                    page=page,
                    line=n + 1,
                    snippet=snippet(line, pos),
                )
                if context:
                    hit.update(
                        before=[x[:200] for x in lines[max(0, n - context) : n]],
                        after=[x[:200] for x in lines[n + 1 : n + 1 + context]],
                    )
                hits.append(hit)
        if best:
            total += 1
            bucket = ranked.setdefault(best[0], [])
            if len(bucket) < offset + limit:
                bucket.append((info, best))
    if ranked:
        # Each score bucket already follows path/ID order.
        from itertools import islice

        ordered = (
            entry for score in sorted(ranked, reverse=True) for entry in ranked[score]
        )
        for info, (score, field, page, n, line, pos) in islice(
            ordered, offset, offset + limit
        ):
            hits.append(
                make_hit(
                    info,
                    score=score,
                    field=field,
                    page=page,
                    line=n + 1,
                    snippet=snippet(line, pos),
                )
            )
    return paginate(
        hits,
        offset,
        limit,
        total=total,
        unindexed=issues,
        missing=missing,
        index="fts5" if candidates is not None else "scan",
    )
