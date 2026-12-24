"""Rank current node references, then project only the requested page."""

import json
import re
import sqlite3
from difflib import SequenceMatcher
from fnmatch import fnmatchcase
from functools import lru_cache

from ..contracts import SearchHit
from ..integrations.okf import is_python
from ..persistence.index import create, unavailable
from ..reasoning.graph import active
from ..reasoning.ontology import names
from ..records import dump, require
from .semantic import EmbeddingUnavailable
from .text import fields, pages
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


def refresh(store, row, *, previous=None):
    db = store.db
    state = index_state(store)
    if state == "unavailable":
        # Committed atomically with the first revision missed by this index.
        db.execute("create table if not exists catalog_dirty (marker integer)")
    if state != "ready":
        return
    if previous is not None:
        db.execute("delete from catalog_fts where rowid=?", (previous,))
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
        refresh(store, row)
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


def attributes(row):
    """Public properties, excluding stored bodies and parser output."""
    data = row["data"].copy()
    for field in ("title", "type", "body", "text", "expression", "extracted", "parsed", "header"):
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


def match(item, attrs, needle, fuzzy):
    """Rank a metadata phrase and name the field where it matched."""
    if not needle:
        return 1, None
    name = item["name"].casefold()
    if needle == name:
        return 5, "name"
    if needle in name:
        return 4, "name"
    if any(needle == alias.casefold() for alias in item.get("aliases", ())):
        return 3, "aliases"
    fields = attrs | {k: item[k] for k in ("id", "name", "type", "url") if k in item}
    for key, value in fields.items():
        values = value if isinstance(value, list) else (value,)
        for part in values:
            if part is not None and match_position(str(part), needle, fuzzy) >= 0:
                return 1, key
    return 0, None


def vector_hits(store, phrase, budget):
    if store.historical:
        raise EmbeddingUnavailable("semantic search unavailable for historical snapshots")
    if store.embedding_provider is None or store.semantic_index is None:
        raise EmbeddingUnavailable("semantic search unavailable: configure an embedding provider and vector index")
    try:
        vector = store.embedding_provider.embed([phrase])[0]
        return store.semantic_index.search(vector, limit=budget, budget=budget)
    except (
        OSError,
        RuntimeError,
        ValueError,
        TypeError,
        IndexError,
        sqlite3.Error,
    ) as exc:
        raise EmbeddingUnavailable(f"semantic search unavailable: {exc}") from exc


def merge_vectors(store, phrase, mode, budget, selected, hits, diagnostics):
    """Intersect optional vector scores with the filtered revision set."""
    try:
        vectors = vector_hits(store, phrase, budget)
    except EmbeddingUnavailable as exc:
        if mode == "semantic":
            raise
        diagnostics["warnings"] = [str(exc)]
    else:
        diagnostics.update(index=mode, budget=budget)
        for vector in vectors:
            ref = vector["ref"]
            if ref not in selected:
                continue
            hit = hits.setdefault(ref, {"score": 0, "source_kind": "semantic"})
            hit["score"] += vector["score"]
            hit["semantic_score"] = vector["score"]
            hit.update({k: vector[k] for k in ("model", "version") if vector.get(k)})
        if len(vectors) == budget:
            diagnostics["budget_reached"] = True


def candidates(store, where, type, path):
    """Use the narrowest indexed selector available in this view."""
    if "id" in where or path is not None:
        key = where["id"] if "id" in where else store.owner(path)
        row = store.rows.get(key) if isinstance(key, str) else None
        if row and not row["deleted"] and (type is None or row["type"] == type):
            yield row
    elif type is not None and not store.historical:
        yield from store.rows.of_type(type)
    else:
        yield from (row for row in active(store) if type is None or row["type"] == type)


def query(
    store,
    mode,
    *,
    phrase,
    pattern,
    fuzzy,
    offset,
    limit,
    path,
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
    require(
        isinstance(pattern, str)
        and pattern
        and len(pattern) <= 1024
        and pattern.count("/") < 128,
        "invalid path pattern",
    )
    require(
        isinstance(phrase, str) and len(phrase) <= 1024 and (mode == "metadata" or phrase.strip()),
        "invalid phrase",
    )
    bounds(offset, limit)
    bounds(edge_offset, edge_limit)
    where = where or {}
    diagnostics = {"missing": [], "unindexed": [], "index": "structured"}
    needle = phrase.casefold()
    selected = {}
    documents = []
    hits = {}
    for row in candidates(store, where, type, path):
        if row["data"].get("implicit") or path is not None and row["path"] != path:
            continue
        attrs = attributes(row)
        info = identity(row, attrs)
        if source_kind and source_kind != info["source_kind"]:
            continue
        if pattern != "**" and not matches(info["path"], pattern):
            continue
        if where:
            values = attrs | info | {k: row[k] for k in ("path", "format", "value_type")}
            if any(k not in values or dump(values[k]) != dump(v) for k, v in where.items()):
                continue
        ref = info["resource_ref"]
        selected[ref] = row
        if mode in ("metadata", "hybrid"):
            score, field = match(info, attrs, needle, fuzzy)
            if score:
                hits[ref] = {"score": score}
                if field:
                    hits[ref]["field"] = field
        if mode in ("document", "fulltext", "hybrid") and info["source_kind"] != "python":
            documents.append((ref, row))

    if mode in ("document", "fulltext", "hybrid"):
        for ref, hit in text_hits(store, documents, phrase, fuzzy, diagnostics, mode == "document"):
            if ref in hits:
                hit["score"] = max(hits[ref]["score"], hit["score"])
            hits[ref] = hit

    if mode in ("semantic", "hybrid"):
        merge_vectors(store, phrase, mode, budget, selected, hits, diagnostics)

    def order(ref):
        row = selected[ref]
        if sort == "name":
            return row["name"].casefold(), ref
        if sort == "ref":
            return ref
        return -hits[ref]["score"], row["path"] or "", ref

    result = paginate(sorted(hits, key=order), offset, limit, **diagnostics)
    items = []
    for ref in result["items"]:
        row = selected[ref]
        if mode == "document":
            items.append(make_hit(identity(row) | {"source_kind": "document_chunk"}, **hits[ref]))
        else:
            items.append(node(store, row, edge_offset, edge_limit) | hits[ref])
    result["items"] = items
    return result


def text_hits(store, selected, phrase, fuzzy, diagnostics, snippets):
    needle = phrase.casefold()
    use = not store.historical and index_state(store) == "ready"
    candidates = None
    if use and not fuzzy and len(needle) >= 3 and "\x00" not in needle:
        candidates = {
            seq
            for (seq,) in store.db.execute(
                "select rowid from catalog_fts where body match ?",
                ('"' + needle.replace('"', '""') + '"',),
            )
        }
    diagnostics["index"] = "fts5" if candidates is not None else "scan"
    issues = diagnostics["unindexed"]
    binaries = [
        row["seq"] for _, row in selected if row["path"] and row["body"] is None
    ]
    cache = resource_cache(store.db, binaries, candidates) if use else {}
    for ref, row in selected:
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
                    if row["format"] == "pdf" or row["path"].lower().endswith(".pdf"):
                        import pymupdf  # noqa: F401 - same capability required for readback
                except ImportError:
                    issue = "install factbase[pdf]"
                except (ValueError, OSError) as exc:
                    issue = str(exc)
                else:
                    if candidate:
                        text = json.loads(cached[0])
            if issue:
                issues.append({"ref": ref, "reason": issue})
        if not candidate:
            continue
        best = None
        sections = [(field, None, value) for field, value in fields(row)]
        sections.extend(("page", int(page), value) for page, value in text.items())
        for field, page, value in sections:
            for n, line in enumerate(value.splitlines()):
                pos = match_position(line, needle, fuzzy)
                if pos < 0:
                    continue
                score = {"name": 5, "id": 4, "path": 3}.get(field, 1) + int(line.casefold() == needle)
                if best is None or score > best[0]:
                    best = (score, field, page, n, line, pos)
        if best:
            score, field, page, n, line, pos = best
            hit = dict(score=score, field=field, line=n + 1)
            if page is not None:
                hit["page"] = page
            if snippets:
                hit["snippet"] = snippet(line, pos)
            yield ref, hit
