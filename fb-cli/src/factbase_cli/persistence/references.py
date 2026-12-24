"""Revision indexes for path ownership and explicit Markdown mentions."""

from markdown_it import MarkdownIt

from ..integrations.okf import crite, markdown_body
from .index import revision


def create(db):
    db.execute("create table revision_paths(seq integer primary key, path_key text)")
    db.execute("create index paths_by_key on revision_paths(path_key) where path_key is not null")
    db.execute("""create table body_references(
        position integer primary key, seq integer not null, source text not null, target text not null
    )""")
    db.execute("create index references_from on body_references(seq)")
    db.execute("create index references_to on body_references(target,source,seq)")


def project(db, row, path_key):
    db.execute("insert into revision_paths values(?,?)", (row["seq"], path_key))
    if row["deleted"]:
        return
    body = markdown_body(row)
    if "[[crite:" not in body:
        return
    targets = dict.fromkeys(
        child.content
        for token in MarkdownIt().use(crite).parse(body)
        for child in token.children or ()
        if child.type == "crite"
    )
    db.executemany(
        "insert into body_references(seq,source,target) values(?,?,?)",
        ((row["seq"], row["id"], target) for target in targets),
    )


def backfill(store, db):
    """Catch up once after a writer without these indexes. Recheck under the lock."""
    probe = "select 1 from sqlite_master where type='table' and name='body_references'"
    pending = "select 1 from revisions where seq>(select coalesce(max(seq),0) from revision_paths) limit 1"
    if db.execute(probe).fetchone() and not db.execute(pending).fetchone():
        return
    db.execute("begin immediate")
    if not db.execute(probe).fetchone():
        create(db)
    store.case_sensitive = {}
    for record in db.execute("""select seq,payload from revisions
            where seq>(select coalesce(max(seq),0) from revision_paths) order by seq"""):
        row = revision(record)
        project(db, row, store._path_key(row["path"]) if row["path"] else None)
    db.commit()


def neighbors(store, row, direction, limit, offset):
    """Page ordered occurrences against the visible heads. Keep unresolved targets."""
    if direction == "out":
        key, condition, order, anchor = "target", "b.seq=?", "position", row["seq"]
    else:
        key, condition, order, anchor = "source", "b.target=?", "source", row["id"]
    if store.historical:
        join = f"""left join revisions r on r.seq=(
            select max(seq) from revisions where id=b.{key} and seq<=?
        ) and not json_extract(r.payload,'$.deleted')"""
        name = "json_extract(r.payload,'$.name')"
    else:
        join = f"""left join nodes n on n.id=b.{key} and not n.deleted
                   left join revisions r on r.seq=n.seq"""
        name = "n.name"
    if direction == "in":
        condition += " and b.seq=r.seq"
    return store.db.execute(
        f"""select b.{key},{name},r.rev from body_references b {join}
            where {condition} order by b.{order} limit ? offset ?""",
        ((store.cutoff,) if store.historical else ()) + (anchor, limit, offset),
    )
