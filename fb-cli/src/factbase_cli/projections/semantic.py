"""Optional field vectors keyed by the immutable revision sequence."""

import json
import math
from collections.abc import Sequence
from itertools import islice
from typing import Protocol

from ..persistence.index import revision
from ..records import dump
from .text import sections


class EmbeddingProvider(Protocol):
    model: str
    version: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


def model(provider):
    return getattr(provider, "model", type(provider).__qualname__), getattr(provider, "version", "")


def chunks(value):
    """Keep paragraph positions in the original field or page, even on long lines."""
    start = pos = 0
    first = 1
    for line, part in enumerate(value.splitlines(keepends=True), 1):
        if not part.strip() or pos - start + len(part) > 1024:
            if value[start:pos].strip():
                yield first, start, value[start:pos].rstrip()
            start, first = pos, line
        pos += len(part)
        if not part.strip():
            start, first = pos, line + 1
        while pos - start > 1024:
            yield first, start, value[start : start + 1024]
            start += 1024
    if value[start:].strip():
        yield first, start, value[start:].rstrip()


def previous_vectors(store, row, cached_pages):
    """Capture indexed blocks before the obsolete sequence is removed."""
    identity = model(store.embedding_provider)
    records = store.db.execute(
        "select field,page,start,end,vector from catalog_chunks where model=? and version=? and seq=?",
        (*identity, row["seq"]),
    ).fetchall()
    return identity, row, cached_pages, records


def index(store):
    """Embed changed text after commit, then publish new positions for current revisions."""
    provider = store.embedding_provider
    identity = model(provider)
    encoded = {}
    pending = []
    for row, pages, previous in store.to_embed.values():
        if previous and previous[0] == identity:
            _, old, cached, records = previous
            old_pages = json.loads(cached) if cached else {}
            if not cached and old["sha256"] == row["sha256"]:
                old_pages = pages
            values = {(field, page): text for field, page, text in sections(old, old_pages)}
            for field, page, start, end, vector in records:
                if (field, page) in values:
                    encoded[values[field, page][start:end]] = vector
        for field, page, value in sections(row, pages):
            for line, start, text in chunks(value):
                pending.append((row["seq"], field, page, line, start, text))

    missing = iter(dict.fromkeys(item[-1] for item in pending if item[-1] not in encoded))
    while texts := list(islice(missing, 64)):
        for text, vector in zip(texts, provider.embed(texts), strict=True):
            if normalized := unit(vector):
                encoded[text] = dump(normalized)

    vectors = {}
    for seq, field, page, line, start, text in pending:
        if text in encoded:
            vectors.setdefault(seq, []).append((field, page, line, start, start + len(text), encoded[text]))
    if not vectors:
        return
    batches = [(*identity, dump(blocks), seq) for seq, blocks in vectors.items()]
    with store.session(True):
        store.db.execute("""create table if not exists catalog_chunks (
            model text, version text, field text, seq integer, page integer, line integer,
            start integer, end integer, vector text, primary key(model,version,field,seq,page,start)
        ) without rowid""")
        store.db.execute("create index if not exists chunks_revision on catalog_chunks(seq)")
        store.db.execute("create index if not exists chunks_model on catalog_chunks(model,version,seq)")
        store.db.executemany(
            """insert or replace into catalog_chunks
               select ?,?,value->>0,n.seq,value->>1,value->>2,value->>3,value->>4,value->>5
               from nodes n, json_each(?) where n.seq=? and not n.deleted""",
            batches,
        )


def candidates(store, field, seq, kind, filtered):
    """Stream only current blocks. Load a revision for property filters, once per node."""
    sql = """select n.id,n.name,c.seq,
                    json_group_array(json_array(c.field,c.page,c.line,c.start,c.end,json(c.vector))) as blocks
             from catalog_chunks c join nodes n on n.seq=c.seq
             where c.model=? and c.version=? and not n.deleted"""
    params = list(model(store.embedding_provider))
    for column, value in (("c.field", field), ("c.seq", seq), ("n.type", kind)):
        if value is not None:
            sql += f" and {column}=?"
            params.append(value)
    sql = f"from ({sql} group by c.seq) hits join revisions r using(seq)"
    if filtered:
        for seq, payload, blocks in store.db.execute("select seq,r.payload,blocks " + sql, params):
            yield revision((seq, payload)), blocks
    else:
        for key, name, path, seq, blocks in store.db.execute("select hits.id,name,r.path,seq,blocks " + sql, params):
            yield {"id": key, "rdfs:label": name, "path": path, "seq": seq}, blocks


def unit(vector):
    norm = math.hypot(*vector)
    if not norm:
        return None
    if not math.isfinite(norm):
        raise ValueError("invalid embedding norm")
    return [v / norm for v in vector]


def search(store, phrase, field, seq, kind, eligible, diagnostics, unindexed):
    """Rank current blocks by cosine. Blocks of another dimension than the query rank nothing, so their rows are left to the text scan."""
    query = None
    for row, blocks in candidates(store, field, seq, kind, eligible is not None):
        if eligible and not eligible(row):
            continue
        if query is None:
            try:
                query = unit(store.embedding_provider.embed([phrase])[0])
            except Exception as exc:
                diagnostics["warnings"] = [f"embedding unavailable: {exc}"]
                return
            if query is None:
                return
        blocks = [block for block in json.loads(blocks) if len(block[5]) == len(query)]
        if not blocks:
            unindexed.append(row["seq"])
            continue
        diagnostics["index"] = "vector"
        best = None
        for key, page, line, start, end, vector in blocks:
            cosine = sum(a * b for a, b in zip(query, vector))
            if cosine <= 0 or best and cosine <= best["score"]:
                continue
            best = dict(score=cosine, field=key, line=line, match_start=start, match_end=end)
            if page:
                best["page"] = page
        if best:
            yield row, best
