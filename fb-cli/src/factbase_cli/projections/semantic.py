"""Optional semantic retrieval primitives; never part of the factbase truth store."""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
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
        sql = "select ref,name,summary,text,vector,content_hash,model,version,kind from vectors"
        if type:
            sql += " where kind=?"
        rows = self.db.execute(sql + " order by ref limit ?", (type, budget) if type else (budget,))
        q = list(vector)

        def score(row):
            v = json.loads(row[4])
            dot = sum(a * b for a, b in zip(q, v))
            denom = math.sqrt(sum(a * a for a in q)) * math.sqrt(sum(a * a for a in v))
            return dot / denom if denom else 0.0

        out = []
        for row in rows:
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
