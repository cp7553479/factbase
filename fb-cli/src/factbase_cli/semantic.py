"""Optional semantic retrieval primitives; never part of the factbase truth store."""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


class EmbeddingUnavailable(RuntimeError):
    """Raised when semantic retrieval has no configured embedding provider."""


class EmbeddingProvider(Protocol):
    model: str
    version: str

    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


class VectorIndex(Protocol):
    def upsert(
        self,
        ref: str,
        text: str,
        vector: Sequence[float],
        *,
        name: str = "",
        summary: str = "",
        content_hash: str | None = None,
        model: str = "",
        version: str = "",
    ) -> None: ...
    def search(
        self,
        vector: Sequence[float],
        *,
        limit: int = 10,
        budget: int = 100,
        type: str | None = None,
    ) -> list[dict]: ...


@dataclass(frozen=True)
class SemanticDocument:
    ref: str
    text: str
    name: str = ""
    summary: str = ""
    content_hash: str | None = None
    kind: str = "entity"


def relation_text(
    subject: str, predicate: str, object_: str, *, enriched: str | None = None
) -> str:
    """Canonical relation text, optionally followed by human-readable enrichment."""
    base = f"{subject} {predicate} {object_}"
    return base if not enriched else f"{base}\n{enriched}"


class SQLiteVectorIndex:
    """Small cosine index using only sqlite3; vectors are an optional cache."""

    def __init__(self, path: str | object = ":memory:"):
        database = str(path)
        if database != ":memory:":
            Path(database).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(database)
        self.db.execute(
            "create table if not exists vectors (ref text primary key, name text, summary text, text text, vector text not null, content_hash text, model text, version text, kind text)"
        )
        self.db.commit()

    def upsert(
        self,
        ref,
        text,
        vector,
        *,
        name="",
        summary="",
        content_hash=None,
        model="",
        version="",
        kind="entity",
    ):
        if not ref.startswith("factbase://"):
            raise ValueError("semantic refs must use factbase://")
        self.db.execute(
            "insert or replace into vectors values (?,?,?,?,?,?,?,?,?)",
            (
                ref,
                name,
                summary,
                text,
                json.dumps(list(vector)),
                content_hash,
                model,
                version,
                kind,
            ),
        )
        self.db.commit()

    def search(self, vector, *, limit=10, budget=100, type=None):
        if limit < 0 or budget < 0:
            raise ValueError("limit and budget must be non-negative")
        rows = self.db.execute(
            "select ref,name,summary,text,vector,content_hash,model,version,kind from vectors"
        ).fetchall()
        q = list(vector)

        def score(row):
            v = json.loads(row[4])
            dot = sum(a * b for a, b in zip(q, v))
            denom = math.sqrt(sum(a * a for a in q)) * math.sqrt(sum(a * a for a in v))
            return dot / denom if denom else 0.0

        out = []
        scanned = 0
        for row in rows:
            if type and row[8] != type:
                continue
            if scanned >= budget:
                break
            scanned += 1
            out.append(
                {
                    "ref": row[0],
                    "name": row[1],
                    "summary": row[2],
                    "score": score(row),
                    "match": row[3],
                    "content_hash": row[5],
                    "model": row[6],
                    "version": row[7],
                }
            )
        return sorted(out, key=lambda x: x["score"], reverse=True)[:limit]


def require_provider(provider: EmbeddingProvider | None) -> EmbeddingProvider:
    if provider is None:
        raise EmbeddingUnavailable(
            "semantic search unavailable: configure an EmbeddingProvider"
        )
    return provider
