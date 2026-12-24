"""Indexed node heads, immutable revisions and optional full-text search."""

import json
import sqlite3
from collections.abc import Mapping

from ..reasoning.ontology import aliases, properties


def unavailable(exc):
    return str(exc).lower().startswith(("no such module:", "no such tokenizer:", "unknown tokenizer:"))


def create(db):
    try:
        db.execute("create virtual table catalog_fts using fts5(key unindexed, revision unindexed, body, pages unindexed, issue unindexed, tokenize='trigram')")
    except sqlite3.OperationalError as exc:
        if not unavailable(exc) and "already exists" not in str(exc):
            raise


SCHEMA = """
create table nodes(
    id text primary key, seq integer not null unique, path text unique,
    name text not null, type text not null, deleted integer not null,
    fact_subject text, fact_predicate text
);
create index nodes_type on nodes(type,id);
create index facts_by_subject on nodes(fact_subject,id) where fact_subject is not null;
create index facts_by_predicate on nodes(fact_predicate,id) where fact_predicate is not null;
create table aliases(name text not null, id text not null, primary key(name,id)) without rowid;
create index aliases_id on aliases(id);
"""


def revision(record):
    seq, payload = record
    return json.loads(payload) | {"seq": seq}


class Heads(Mapping):
    """Look up current or historical heads by ID. Only iteration visits other nodes."""

    def __init__(self, db, cutoff=None):
        self.db = db
        self.cutoff = cutoff
        self.cache = {}
        self.pins = {}

    def __getitem__(self, key):
        if key not in self.cache:
            sql = "select seq,payload from revisions where id=?"
            args = (key,)
            if self.cutoff is not None:
                sql += " and seq<=?"
                args += (self.cutoff,)
            record = self.db.execute(sql + " order by rev desc limit 1", args).fetchone()
            self.cache[key] = revision(record) if record else None
        if self.cache[key] is None:
            raise KeyError(key)
        return self.cache[key]

    def live(self, key):
        """Return the active revision of an exact ID in this view, or None."""
        row = self.get(key) if isinstance(key, str) else None
        return row if row and not row["deleted"] else None

    def project(self, row, path_key):
        db = self.db
        fields = properties(row)
        fact = not row["deleted"] and "s" in fields and "p" in fields
        db.execute(
            """insert into nodes values(?,?,?,?,?,?,?,?) on conflict(id) do update set
                seq=excluded.seq, path=excluded.path, name=excluded.name,
                type=excluded.type, deleted=excluded.deleted,
                fact_subject=excluded.fact_subject, fact_predicate=excluded.fact_predicate""",
            (
                row["id"],
                row["seq"],
                None if row["deleted"] else path_key,
                row["name"],
                row["type"],
                row["deleted"],
                fields["s"] if fact else None,
                fields["p"] if fact else None,
            ),
        )
        if row["rev"] > 1:
            db.execute("delete from aliases where id=?", (row["id"],))
        if not row["deleted"]:
            db.executemany("insert into aliases values(?,?)", ((name, row["id"]) for name in set(aliases(row))))
        self.cache[row["id"]] = row

    def of_type(self, kind):
        rows = self.db.execute("select seq,payload from nodes join revisions using(seq) where type=? and not deleted", (kind,))
        for record in rows:
            row = revision(record)
            yield self.cache.setdefault(row["id"], row)

    def values(self):
        if self.cutoff is None:
            rows = self.db.execute("select seq,payload from nodes join revisions using(seq) order by seq")
        else:
            rows = self.db.execute(
                "select seq,payload from revisions where seq in (select max(seq) from revisions where seq<=? group by id) order by seq",
                (self.cutoff,),
            )
        for record in rows:
            row = revision(record)
            yield self.cache.setdefault(row["id"], row)

    def items(self):
        return ((row["id"], row) for row in self.values())

    def __iter__(self):
        return (row["id"] for row in self.values())

    def __len__(self):
        if self.cutoff is None:
            return self.db.execute("select count(*) from nodes").fetchone()[0]
        return self.db.execute("select count(distinct id) from revisions where seq<=?", (self.cutoff,)).fetchone()[0]
