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


def blocks(records):
    for row, pages in records:
        for field, page, text in sections(row, pages):
            for line, start, part in chunks(text):
                yield row["seq"], field, page, line, start, part


def index(store):
    """Embed after commit. A concurrent replacement cannot publish an obsolete block."""
    provider = store.embedding_provider
    identity = model(provider)
    pending = blocks(store.to_embed.values())
    vectors = []
    while batch := list(islice(pending, 64)):
        texts = list(dict.fromkeys(item[-1] for item in batch))
        encoded = {text: unit(vector) for text, vector in zip(texts, provider.embed(texts), strict=True)}
        for seq, field, page, line, start, text in batch:
            if encoded[text]:
                vectors.append((*identity, field, seq, page, line, start, start + len(text), dump(encoded[text]), seq))
    if not vectors:
        return
    with store.session(True):
        store.db.execute("""create table if not exists catalog_chunks (
            model text, version text, field text, seq integer, page integer, line integer,
            start integer, end integer, vector text, primary key(model,version,field,seq,page,start)
        ) without rowid""")
        store.db.execute("create index if not exists chunks_revision on catalog_chunks(seq)")
        store.db.execute("create index if not exists chunks_model on catalog_chunks(model,version,seq)")
        store.db.executemany(
            """insert or replace into catalog_chunks
               select ?,?,?,?,?,?,?,?,? where exists (select 1 from nodes where seq=? and not deleted)""",
            vectors,
        )


def candidates(store, field, seq, kind, filtered):
    """Stream only current blocks. Load a revision for property filters, once per node."""
    sql = """select n.id,n.name,n.path,c.seq,
                    json_group_array(json_array(c.field,c.page,c.line,c.start,c.end,json(c.vector))) as blocks
             from catalog_chunks c join nodes n on n.seq=c.seq
             where c.model=? and c.version=? and not n.deleted"""
    params = list(model(store.embedding_provider))
    for column, value in (("c.field", field), ("c.seq", seq), ("n.type", kind)):
        if value is not None:
            sql += f" and {column}=?"
            params.append(value)
    sql += " group by c.seq"
    if filtered:
        sql = f"select seq,payload,blocks from ({sql}) join revisions using(seq)"
        for seq, payload, blocks in store.db.execute(sql, params):
            yield revision((seq, payload)), blocks
    else:
        for key, name, path, seq, blocks in store.db.execute(sql, params):
            yield dict(id=key, name=name, path=path, seq=seq), blocks


def unit(vector):
    norm = math.hypot(*vector)
    if not norm:
        return None
    if not math.isfinite(norm):
        raise ValueError("invalid embedding norm")
    return [v / norm for v in vector]


def search(store, phrase, field, seq, kind, eligible, diagnostics):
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
            diagnostics["index"] = "vector"
        hits = (score(query, block) for block in json.loads(blocks))
        best = max(filter(None, hits), key=lambda h: h["score"], default=None)
        if best:
            yield row, best


def score(query, block):
    field, page, line, start, end, vector = block
    if len(query) != len(vector):
        return None
    cosine = sum(a * b for a, b in zip(query, vector))
    if cosine <= 0:
        return None
    hit = dict(score=cosine, field=field, line=line, match_start=start, match_end=end)
    if page:
        hit["page"] = page
    return hit
