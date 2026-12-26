"""Rank current node references, then project only the requested page."""

import json
import sqlite3
from fnmatch import fnmatchcase
from functools import lru_cache
from heapq import nsmallest

from ..integrations.okf import is_python
from ..persistence.index import create, revision, unavailable
from ..reasoning.ontology import is_implicit_type, names
from ..records import dump
from . import semantic
from .text import PDF_REQUIRED, fields, pages, sections
from .triples import backgrounds


def group(row):
    """The navigation root that lists the row."""
    return "types" if row["rdf:type"] in ("owl:Class", "owl:ObjectProperty", "owl:DatatypeProperty", "owl:AnnotationProperty") else "entities"


def identity(row, attrs=None):
    root = group(row)
    result = {
        **{k: row[k] for k in ("id", "rev", "rdfs:label", "rdf:type")},
        "ref": f"@{row['id']}#{row['rev']}",
        "resource_ref": f"factbase://{row['id']}#{row['rev']}",
        "path": row["path"] or f"{root}/{row['id']}",
        "virtual": "/files/" + row["path"] if row["path"] else f"/{root}/{row['id']}",
    }
    if attrs is None:
        attrs = attributes(row)
    for key in ("summary", "rdfs:comment", "keywords", "author", "aliases", "dcterms:references"):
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
    searchable = not row["deleted"] and not (
        row["data"].get("kind") == "okf" and row["data"].get("parsed", {}).get("searchable") is False
    )
    embed = searchable and store.embedding_provider is not None and not is_implicit_type(row["data"])
    prior = None
    if previous:
        seq = previous["seq"]
        cached = None
        if state == "ready":
            if embed and previous["path"] and previous["body"] is None and not is_python(previous):
                record = db.execute("select pages from catalog_fts where rowid=?", (seq,)).fetchone()
                cached = record and record[0]
            db.execute("delete from catalog_fts where rowid=?", (seq,))
        if store.has_chunks:
            if embed:
                prior = semantic.previous_vectors(store, previous, cached)
            db.execute("delete from catalog_chunks where seq=?", (seq,))
    if not searchable:
        store.to_embed.pop(row["id"], None)
        return
    if state != "ready" and not embed:
        return
    text, issue = pages(store, row)
    if embed:
        store.to_embed[row["id"]] = (row, text, prior)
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
    for field in ("rdfs:label", "rdf:type", "body", "text", "extracted", "parsed", "header"):
        data.pop(field, None)
    if row["value_type"] != "record":
        data.pop("value", None)
    attrs = row["meta"] | data
    if "aliases" in attrs and not names(attrs["aliases"]):
        del attrs["aliases"]
    return attrs


def node(row, edges):
    """One hit. Keep user properties separate from identity and query fields."""
    attrs = attributes(row)
    item = identity(row, attrs)
    custom = {k: v for k, v in attrs.items() if k not in item or item[k] != v}
    if custom:
        item["properties"] = custom
    item["edges"] = edges
    return item


def scope(row, where, source_kind, pattern, path, kind):
    if is_implicit_type(row["data"]) or kind is not None and row["rdf:type"] != kind:
        return False
    if path is not None and row["path"] != path:
        return False
    if source_kind and (source_kind == "python") != is_python(row):
        return False
    if pattern != "**" and not matches(row["path"] or f"{group(row)}/{row['id']}", pattern):
        return False
    if where:
        attrs = attributes(row)
        values = row["meta"] | row["data"] | identity(row, attrs) | {k: row[k] for k in ("path", "format", "value_type")}
        return all(k in values and dump(values[k]) == dump(v) for k, v in where.items())
    return True


def locate(row, text, needle, field):
    best = None
    for key, page, value in sections(row, text):
        if field and field != key:
            continue
        for line, part in enumerate(value.splitlines(), 1):
            folded = part.casefold()
            pos = folded.find(needle)
            if pos < 0:
                continue
            score = {"rdfs:label": 5, "aliases": 3, "id": 3, "path": 2}.get(key, 1) + int(folded == needle)
            if best is None or score > best["score"]:
                best = dict(score=score, field=key, line=line, snippet=snippet(part, pos))
                if page:
                    best["page"] = page
    return best


def browse_rows(store, kind, source_kind):
    """Sort head metadata first. Fetch complete revisions only for the page."""
    sql = """select n.id,n.name,r.path,n.seq,
                    case when n.type='owl:Class' then json_extract(r.payload,'$.data') end
             from nodes n join revisions r using(seq) where not n.deleted"""
    args = []
    if kind:
        sql += " and n.type=?"
        args.append(kind)
    if source_kind:
        sql += """ and (r.path is not null and json_type(r.payload,'$.body')='null'
                        and json_extract(r.payload,'$.data.provider') is 'python')=?"""
        args.append(source_kind == "python")
    for key, name, path, seq, definition in store.db.execute(sql, args):
        if definition and is_implicit_type(json.loads(definition)):
            continue
        yield {"id": key, "rdfs:label": name, "path": path, "seq": seq}, {"score": 1}


def text_rows(store, narrow, kind, needle, field, diagnostics, unindexed):
    vector = diagnostics["index"] == "vector"
    if narrow is not None:
        if not vector:
            yield narrow
        return
    if store.historical:
        yield from (row for row in store.rows.values() if not row["deleted"])
        return
    sql = "select n.seq,r.payload from nodes n join revisions r using(seq)"
    args = []
    if len(needle) >= 3 and "\x00" not in needle and index_state(store) == "ready":
        sql += " join catalog_fts f on f.rowid=n.seq and f.body match ?"
        args.append('"' + needle.replace('"', '""') + '"')
        if not vector:
            diagnostics["index"] = "fts5"
    sql += " where not n.deleted"
    if kind:
        sql += " and n.type=?"
        args.append(kind)
    if vector:
        sql += " and (n.seq in (select value from json_each(?)) or not exists (select 1 from catalog_chunks c where c.seq=n.seq and c.model=? and c.version=?"
        args.append(dump(unindexed))
        args.extend(semantic.model(store.embedding_provider))
        if field:
            sql += " and c.field=?"
            args.append(field)
        sql += "))"
    yield from map(revision, store.db.execute(sql, args))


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


def relevance(item):
    row, hit = item
    return -hit["score"], row["path"] or "", row["id"]


def vector_window(store, candidates, budget, diagnostics):
    """A missing resource consumes no slot. Stop checking files at the budget."""
    diagnostics["budget"] = budget
    candidates.sort(key=relevance)
    ranked = []
    for row, hit in candidates:
        if len(ranked) == budget:
            diagnostics["budget_reached"] = True
            break
        if "page" in hit and "match_start" in hit:
            if "data" not in row:
                row = store.rows[row["id"]]
            page = resource_pages(store, row, diagnostics).get(str(hit["page"]))
            if page is None:
                continue
            hit["snippet"] = page[hit["match_start"] : hit["match_end"]][:200]
        ranked.append((row, hit))
    return ranked


def query(
    store,
    *,
    phrase,
    pattern,
    offset,
    limit,
    path,
    field=None,
    rdf_type=None,
    where=None,
    source_kind=None,
    sort="relevance",
    edge_offset=0,
    edge_limit=20,
    budget=500,
):
    where = where or {}
    diagnostics = {"missing": [], "unindexed": [], "index": "structured"}
    phrase = phrase.strip()
    narrow = None
    if "id" in where or path is not None:
        narrow = store.rows.live(where["id"] if "id" in where else store.owner(path))
        if not narrow:
            return paginate([], offset, limit, **diagnostics)
    elif phrase and field in (None, "id"):
        narrow = store.rows.live(phrase)

    def eligible(row):
        return scope(row, where, source_kind, pattern, path, rdf_type)

    ranked, unindexed = [], []
    needle = phrase.casefold()
    if needle:
        diagnostics["index"] = "scan"
    if (
        needle
        and not store.historical
        and store.embedding_provider is not None
        and field not in ("id", "path")
        and not (field is None and narrow and narrow["id"] == phrase)
    ):
        index_state(store)
        if store.has_chunks:
            predicate = eligible if where or source_kind or pattern != "**" or path is not None else None
            hits = semantic.search(store, phrase, field, narrow and narrow["seq"], rdf_type, predicate, diagnostics, unindexed)
            # Only external pages can lose a slot during resource verification.
            ranked = list(hits) if field in (None, "body") else nsmallest(budget + 1, hits, key=relevance)

    vector = diagnostics["index"] == "vector"
    if not needle and not store.historical and not where and path is None and pattern == "**":
        ranked.extend(browse_rows(store, rdf_type, source_kind))
    else:
        for row in text_rows(store, narrow, rdf_type, needle, field, diagnostics, unindexed):
            if not eligible(row):
                continue
            if not needle:
                ranked.append((row, {"score": 1}))
                continue
            text = {}
            if field in (None, "body") and row["path"] and row["body"] is None and not is_python(row):
                text = resource_pages(store, row, diagnostics)
            hit = locate(row, text, needle, field)
            if hit:
                if vector:
                    diagnostics["warnings"] = ["Incomplete vector coverage. Included text matches for unindexed nodes."]
                ranked.append((row, hit))

    if vector:
        ranked = vector_window(store, ranked, budget, diagnostics)

    order = {
        "rdfs:label": lambda item: (item[0]["rdfs:label"].casefold(), item[0]["id"]),
        "ref": lambda item: item[0]["id"],
        "relevance": relevance,
    }
    if sort != "relevance" or not vector:
        ranked.sort(key=order[sort])
    result = paginate(ranked, offset, limit, **diagnostics)

    selected = result["items"]
    edges = backgrounds(store, [row["id"] for row, _ in selected], edge_offset, edge_limit)
    pending = [row["seq"] for row, _ in selected if "data" not in row]
    rows = {}
    if pending:
        records = store.db.execute("select seq,payload from revisions where seq in (select value from json_each(?))", (dump(pending),))
        rows = {row["seq"]: row for row in map(revision, records)}

    def project(row, hit):
        row = rows.get(row["seq"], row)
        if "match_start" in hit and "page" not in hit:
            value = next(value for key, value in fields(row) if key == hit["field"])
            hit["snippet"] = value[hit["match_start"] : hit["match_end"]][:200]
        return node(row, edges[row["id"]]) | hit

    result["items"] = [project(row, hit) for row, hit in result["items"]]
    return result
