"""Rank current node references, then project only the requested page."""

import json
import re
import sqlite3
from difflib import SequenceMatcher
from fnmatch import fnmatchcase
from functools import lru_cache
from heapq import nsmallest

from ..contracts import SearchHit
from ..integrations.okf import is_python
from ..persistence.index import create, revision, unavailable
from ..reasoning.ontology import names
from ..records import dump, require
from . import semantic
from .text import PDF_REQUIRED, fields, pages, sections
from .triples import background, bounds


def make_hit(info, **extras):
    """Convert the established result mapping into the shared serializable hit."""
    fields = SearchHit.__dataclass_fields__
    base = {key: info.get(key, extras.pop(key, None)) for key in fields if key != "extras"}
    declared = {key: value for key, value in info.items() if key not in fields}
    return {k: v for k, v in SearchHit(**base, extras=declared | extras).to_dict().items() if v is not None}


def group(row):
    """The navigation root that lists the row."""
    return "types" if row["type"] in ("type", "predicate") else "entities"


def identity(row, attrs=None):
    root = group(row)
    result = {
        **{k: row[k] for k in ("id", "rev", "name", "type")},
        "ref": f"@{row['id']}#{row['rev']}",
        "resource_ref": f"factbase://{row['id']}#{row['rev']}",
        "path": row["path"] or f"{root}/{row['id']}",
        "virtual": "/files/" + row["path"] if row["path"] else f"/{root}/{row['id']}",
    }
    if attrs is None:
        attrs = attributes(row)
    for key in ("summary", "description", "keywords", "author", "aliases"):
        if attrs.get(key):
            result[key] = attrs[key]
    if row["path"]:
        result["url"] = row["path"]
    result["source_kind"] = "python" if is_python(row) else "entity"
    return result


def index_state(store):
    """Probe the virtual table once per connection, not just its schema entry."""
    if store.catalog_state is None:
        db = store.db
        names = {
            r[0]
            for r in db.execute(
                "select name from sqlite_master where name in ('catalog_fts','catalog_dirty','catalog_chunks')"
            )
        }
        store.has_chunks = "catalog_chunks" in names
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


def refresh(store, row, *, previous=None):
    db = store.db
    state = index_state(store)
    if state == "unavailable":
        # Committed atomically with the first revision missed by this index.
        db.execute("create table if not exists catalog_dirty (marker integer)")
    if previous is not None:
        if state == "ready":
            db.execute("delete from catalog_fts where rowid=?", (previous,))
        if store.has_chunks:
            db.execute("delete from catalog_chunks where seq=?", (previous,))
    if row["deleted"] or (
        row["data"].get("kind") == "okf" and row["data"].get("parsed", {}).get("searchable") is False
    ):
        store.to_embed.pop(row["id"], None)
        return
    if state != "ready" and store.embedding_provider is None:
        return
    text, issue = pages(store, row)
    if store.embedding_provider is not None and not row["data"].get("implicit"):
        store.to_embed[row["id"]] = (row, text)
    if state != "ready":
        return
    body = "\n".join([v for _, v in fields(row)] + list(text.values())).casefold()
    db.execute(
        "insert into catalog_fts(rowid,key,revision,body,pages,issue) values(?,?,?,?,?,?)",
        (row["seq"], row["id"], row["rev"], body, dump(text), issue),
    )


def rebuild(store):
    if index_state(store) != "unavailable":
        store.db.execute("drop table if exists catalog_fts")
        create(store.db)
        store.db.execute("drop table if exists catalog_dirty")
        store.catalog_state = None
    state = index_state(store)
    if store.has_chunks and store.embedding_provider is not None:
        store.db.execute(
            "delete from catalog_chunks where model=? and version=?", semantic.model(store.embedding_provider)
        )
    for row in store.rows.values():
        refresh(store, row)
    return "fts5" if state == "ready" else "scan"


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
    if total is None:
        total = len(items)
        items = items[offset : offset + limit]
    more = total > offset + limit
    return dict(
        items=items,
        offset=offset,
        limit=limit,
        total=total,
        truncated=more,
        next_offset=offset + limit if more else None,
        **info,
    )


def snippet(line, pos):
    start = max(0, pos - 60)
    return line[start : start + 200]


def attributes(row):
    """Public properties, excluding stored bodies and parser output."""
    data = row["data"].copy()
    for field in ("title", "type", "body", "text", "extracted", "parsed", "header"):
        data.pop(field, None)
    if row["value_type"] != "record":
        data.pop("value", None)
    attrs = row["meta"] | data
    if "aliases" in attrs and not names(attrs["aliases"]):
        del attrs["aliases"]
    return attrs


def node(store, row, edge_offset, edge_limit):
    """One hit. Keep user properties separate from identity and query fields."""
    attrs = attributes(row)
    item = identity(row, attrs)
    custom = {k: v for k, v in attrs.items() if k not in item or item[k] != v}
    if custom:
        item["properties"] = custom
    item["edges"] = background(store, row["id"], edge_offset, edge_limit)
    return item


def match_position(text, needle, fuzzy):
    text = text.casefold()
    pos = text.find(needle)
    if pos < 0 and fuzzy:
        for word in re.finditer(r"\S+", text):
            if SequenceMatcher(None, needle, word.group()).ratio() >= 0.8:
                return word.start()
    return pos


def scope(row, where, source_kind, pattern, path, kind):
    if row["data"].get("implicit") or kind is not None and row["type"] != kind:
        return False
    if path is not None and row["path"] != path:
        return False
    if source_kind and (source_kind == "python") != is_python(row):
        return False
    if pattern != "**" and not matches(row["path"] or f"{group(row)}/{row['id']}", pattern):
        return False
    if where:
        attrs = attributes(row)
        values = attrs | identity(row, attrs) | {k: row[k] for k in ("path", "format", "value_type")}
        return all(k in values and dump(values[k]) == dump(v) for k, v in where.items())
    return True


def locate(row, text, needle, field, fuzzy, snippets):
    best = None
    for key, page, value in sections(row, text):
        if field and field != key:
            continue
        for line, part in enumerate(value.splitlines(), 1):
            pos = match_position(part, needle, fuzzy)
            if pos < 0:
                continue
            score = {"name": 5, "aliases": 3, "id": 3, "path": 2}.get(key, 1) + int(part.casefold() == needle)
            if best is None or score > best["score"]:
                best = dict(score=score, field=key, line=line)
                if page:
                    best["page"] = page
                    if snippets:
                        best["field"] = "page"
                if snippets:
                    best["snippet"] = snippet(part, pos)
    return best


def text_rows(store, narrow, kind, needle, fuzzy, diagnostics):
    if narrow is not None:
        yield narrow
    elif (
        not store.historical
        and not fuzzy
        and len(needle) >= 3
        and "\x00" not in needle
        and index_state(store) == "ready"
    ):
        diagnostics["index"] = "fts5"
        rows = store.db.execute(
            """select n.seq,r.payload from catalog_fts f join nodes n on n.seq=f.rowid
               join revisions r on r.seq=n.seq where f.body match ? and not n.deleted""",
            ('"' + needle.replace('"', '""') + '"',),
        )
        yield from map(revision, rows)
    elif kind and not store.historical:
        yield from store.rows.of_type(kind)
    else:
        yield from (row for row in store.rows.values() if not row["deleted"])


def resource_pages(store, row, diagnostics):
    if not store.historical and index_state(store) == "ready":
        cached = store.db.execute("select pages,issue from catalog_fts where rowid=?", (row["seq"],)).fetchone()
        if cached and not cached[1]:
            try:
                store.resource(row)
                if row["format"] == "pdf" or row["path"].lower().endswith(".pdf"):
                    import pymupdf  # noqa: F401
            except ImportError:
                issue = PDF_REQUIRED
            except (ValueError, OSError) as exc:
                issue = str(exc)
            else:
                return json.loads(cached[0])
            text = {}
        else:
            text, issue = pages(store, row)
    else:
        text, issue = pages(store, row)
    if issue:
        diagnostics["unindexed"].append({"ref": f"factbase://{row['id']}#{row['rev']}", "reason": issue})
    return text


def query(
    store,
    *,
    phrase,
    pattern,
    offset,
    limit,
    path,
    field=None,
    snippets=False,
    fuzzy=False,
    type=None,
    where=None,
    source_kind=None,
    sort="relevance",
    edge_offset=0,
    edge_limit=20,
    budget=500,
):
    require(isinstance(fuzzy, bool), "fuzzy must be a boolean")
    require(path is None or isinstance(path, str), "invalid path")
    require(where is None or isinstance(where, dict), "expected field mapping")
    require(field is None or isinstance(field, str) and field.strip() and field == field.strip(), "invalid field")
    require(
        isinstance(pattern, str) and pattern and len(pattern) <= 1024 and pattern.count("/") < 128,
        "invalid path pattern",
    )
    require(isinstance(phrase, str) and len(phrase) <= 1024 and (not snippets or phrase.strip()), "invalid phrase")
    bounds(offset, limit)
    bounds(edge_offset, edge_limit)
    where = where or {}
    diagnostics = {"missing": [], "unindexed": [], "index": "structured"}
    phrase = phrase.strip()
    narrow = None
    if "id" in where or path is not None:
        narrow = store.rows.live(where["id"] if "id" in where else store.owner(path))
        if not narrow:
            return paginate([], offset, limit, **diagnostics)
    elif phrase and not snippets and field in (None, "id"):
        narrow = store.rows.live(phrase)

    def eligible(row):
        return scope(row, where, source_kind, pattern, path, type)

    ranked = []
    vector_search = (
        phrase
        and not snippets
        and not store.historical
        and store.embedding_provider is not None
        and field not in ("id", "path")
        and "id" not in where
        and not (narrow and narrow["id"] == phrase)
    )
    if vector_search:
        index_state(store)
        if store.has_chunks:
            predicate = eligible if where or source_kind or pattern != "**" or path is not None else None
            for row, hit in semantic.search(
                store, phrase, field, narrow and narrow["seq"], type, predicate, diagnostics
            ):
                if "page" in hit:
                    if "data" not in row:
                        row = store.rows[row["id"]]
                    if str(hit["page"]) not in resource_pages(store, row, diagnostics):
                        continue
                ranked.append((row, hit))

    def relevance(item):
        row, hit = item
        return -hit["score"], row["path"] or "", row["id"]

    if diagnostics["index"] == "vector":
        diagnostics["budget"] = budget
        if len(ranked) > budget:
            ranked = nsmallest(budget, ranked, key=relevance)
            diagnostics["budget_reached"] = True
    else:
        needle = phrase.casefold()
        if needle:
            diagnostics["index"] = "scan"
        for row in text_rows(store, narrow, type, needle, fuzzy, diagnostics):
            if not eligible(row) or snippets and is_python(row):
                continue
            if not needle:
                ranked.append((row, {"score": 1}))
                continue
            text = {}
            if field in (None, "body") and row["path"] and row["body"] is None and not is_python(row):
                text = resource_pages(store, row, diagnostics)
            hit = locate(row, text, needle, field, fuzzy, snippets)
            if hit:
                ranked.append((row, hit))

    order = {
        "name": lambda item: (item[0]["name"].casefold(), item[0]["id"]),
        "ref": lambda item: item[0]["id"],
        "relevance": relevance,
    }
    if sort != "relevance" or not diagnostics.get("budget_reached"):
        ranked.sort(key=order[sort])
    result = paginate(ranked, offset, limit, **diagnostics)

    def project(row, hit):
        if snippets:
            return make_hit(identity(row) | {"source_kind": "document_chunk"}, **hit)
        if "data" not in row:
            row = store.rows[row["id"]]
        return node(store, row, edge_offset, edge_limit) | hit

    result["items"] = [project(row, hit) for row, hit in result["items"]]
    return result
