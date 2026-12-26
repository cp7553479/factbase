"""Revision indexes for path ownership, body mentions and whole-node references."""

from markdown_it import MarkdownIt

from ..integrations.okf import cite, markdown_body
from ..records import dump

SCHEMA = """
create table revision_paths(seq integer primary key, path_key text);
create index paths_by_key on revision_paths(path_key) where path_key is not null;
create table body_references(
    position integer primary key, seq integer not null, source text not null, target text not null
);
create index mentions_by_revision on body_references(seq);
create index mentions_to on body_references(target,source,seq);
create table node_references(
    position integer primary key, seq integer not null, source text not null, target text not null, rev integer
);
create index references_by_revision on node_references(seq);
create index references_to on node_references(target, source, seq);
"""


def project(db, row, path_key):
    db.execute("insert into revision_paths values(?,?)", (row["seq"], path_key))
    if row["deleted"]:
        return
    body = markdown_body(row)
    if "[[cite:" in body:
        targets = dict.fromkeys(
            child.content
            for token in MarkdownIt().use(cite).parse(body)
            for child in token.children or ()
            if child.type == "cite"
        )
        db.executemany(
            "insert into body_references(seq,source,target) values(?,?,?)",
            ((row["seq"], row["id"], target) for target in targets),
        )
    db.executemany(
        "insert into node_references(seq,source,target,rev) values(?,?,?,?)",
        ((row["seq"], row["id"], ref["id"], ref.get("rev")) for ref in row["data"].get("dcterms:references", [])),
    )


def _heads(store, table, column, condition, anchor, order, limit, offset):
    """Join an indexed endpoint to its visible head. Keep unresolved targets."""
    if store.historical:
        join = f"""left join revisions r on r.seq=(
            select max(seq) from revisions where id=b.{column} and seq<=?
        ) and not json_extract(r.payload,'$.deleted')"""
        name = "json_extract(r.payload,'$.rdfs:label')"
        args = (store.cutoff,)
    else:
        join = f"""left join nodes n on n.id=b.{column} and not n.deleted
                   left join revisions r on r.seq=n.seq"""
        name = "n.name"
        args = ()
    return store.db.execute(
        f"select b.{column},{name},r.rev from {table} b {join} where {condition} order by {order} limit ? offset ?",
        args + (*anchor, limit, offset),
    ).fetchall()


def cites(store, row, direction, limit, offset):
    """Page [[cite:ID]] occurrences against the visible heads."""
    if direction == "out":
        return _heads(store, "body_references", "target", "b.seq=?", (row["seq"],), "b.position", limit, offset)
    return _heads(store, "body_references", "source", "b.target=? and b.seq=r.seq", (row["id"],), "b.source", limit, offset)


def sources(store, target, limit, offset):
    """Page the visible heads that reference a target."""
    return _heads(store, "node_references", "source", "b.target=? and b.seq=r.seq", (target,), "b.source", limit, offset)


def targets(store, refs, limit, offset):
    """Page the stored references of one revision. Each names its target at the revision it reads."""
    window = refs[offset : offset + limit]
    ids = sorted({ref["id"] for ref in window if ref.get("rev") is None})
    pins = sorted({(ref["id"], ref["rev"]) for ref in window if ref.get("rev") is not None})
    if store.historical:
        rows = store.db.execute(
            """select id,rev,json_extract(payload,'$.rdfs:label') from revisions where seq in (
                   select max(seq) from revisions where id in (select value from json_each(?)) and seq<=? group by id)
               and not json_extract(payload,'$.deleted')""",
            (dump(ids), store.cutoff),
        )
        cutoff = " and r.seq<=?"
    else:
        rows = store.db.execute(
            """select n.id,r.rev,n.name from nodes n join revisions r on r.seq=n.seq
               where not n.deleted and n.id in (select value from json_each(?))""",
            (dump(ids),),
        )
        cutoff = ""
    heads = {key: (rev, name) for key, rev, name in rows}
    rows = store.db.execute(
        "select r.id,r.rev,json_extract(r.payload,'$.rdfs:label') from revisions r, json_each(?) p where r.id=p.value->>0 and r.rev=p.value->>1" + cutoff,
        (dump([list(pin) for pin in pins]), store.cutoff) if store.historical else (dump([list(pin) for pin in pins]),),
    )
    pinned = {(key, rev): name for key, rev, name in rows}
    items = []
    for ref in window:
        if ref.get("rev") is None:
            rev, name = heads.get(ref["id"], (None, None))
        else:
            rev, name = ref["rev"], pinned.get((ref["id"], ref["rev"]))
        item = {"id": ref["id"], "rev": rev, "rdfs:label": name}
        if ref.get("note") is not None:
            item["note"] = ref["note"]
        if ref.get("locator") is not None:
            item["locator"] = ref["locator"]
        items.append(item)
    return items
