"""SQLite structures used by rebuildable search indexes."""

import sqlite3


def unavailable(exc):
    return (
        str(exc)
        .lower()
        .startswith(("no such module:", "no such tokenizer:", "unknown tokenizer:"))
    )


def create(db):
    try:
        db.execute(
            "create virtual table catalog_fts using fts5(key unindexed, revision unindexed, body, pages unindexed, issue unindexed, tokenize='trigram')"
        )
    except sqlite3.OperationalError as exc:
        if not unavailable(exc) and "already exists" not in str(exc):
            raise
