"""Markdown occurrences belong to immutable revisions. Resolve paths in the reader's view."""

from sys import maxsize

from markdown_it import MarkdownIt

from ..integrations.okf import embedded_view, markdown_body, resolve, resources
from .index import revision


def create(db):
    db.execute("""create table document_links(
        position integer primary key, seq integer not null, kind text not null,
        destination text not null, path text, href text
    )""")
    db.execute("create index links_from on document_links(seq)")
    db.execute("create index links_to on document_links(kind,destination,seq)")


def occurrences(row):
    """Only text links carry a body href. Keep other link and embed projections."""
    try:
        body = markdown_body(row)
        tokens = MarkdownIt().parse(body) if body else ()
    except ValueError as exc:
        yield "error", str(exc), None
        return
    for token in tokens:
        try:
            if block := embedded_view(token):
                yield "embed", block[1], None
        except ValueError as exc:
            yield "error", str(exc), None
        children = iter(token.children or ())
        for child in children:
            if child.type == "image":
                yield "link", child.attrGet("src"), None
            elif child.type == "link_open":
                href = child.attrGet("href")
                text = False
                for label in children:
                    if label.type == "link_close":
                        break
                    if label.type == "image":
                        yield "link", label.attrGet("src"), None
                    elif label.type in ("text", "code_inline") and label.content.strip():
                        text = True
                yield "link", href, href if text else None
    data = row["data"]
    if data.get("kind") == "okf":
        for item in data.get("parsed", {}).get("links", []):
            yield "link", item["href"], None
    for href in resources(row["meta"]):
        yield "link", href, None


def entries(store, row):
    for kind, value, href in occurrences(row):
        name = None
        if kind == "link":
            if value.startswith("fb:"):
                kind, value = "id", value[3:]
            else:
                try:
                    name = resolve(row["path"] or "index.md", value)
                    if not name or "\x00" in name:
                        continue
                    if (row["path"] or "").startswith("/"):
                        name = "/" + name
                    value = store._path_key(name)
                    kind = "path"
                except (ValueError, OSError) as exc:
                    kind, value, href = "error", str(exc), None
        yield row["seq"], kind, value, name, href


def project(store, row):
    if not row["deleted"]:
        store.db.executemany(
            "insert into document_links(seq,kind,destination,path,href) values(?,?,?,?,?)",
            dict.fromkeys(entries(store, row)),
        )


def backfill(store, db):
    """Only the first opener of a pre-index project needs the write lock."""
    probe = "select 1 from sqlite_master where type='table' and name='document_links'"
    if db.execute(probe).fetchone():
        return
    db.execute("begin immediate")
    if db.execute(probe).fetchone():
        return
    create(db)
    store.db = db
    store.case_sensitive = {}
    for record in db.execute("select seq,payload from revisions"):
        project(store, revision(record))
    db.commit()


def owner(store, name):
    target = store.owner(name)
    if target:
        return target
    previous = list(store.db.execute(
        "select distinct id from revisions where path=? and seq<=? limit 2",
        (name, store.cutoff if store.historical else maxsize),
    ))
    if len(previous) == 1:
        return previous[0][0]
    if previous or name.endswith(".md"):
        raise ValueError("missing or ambiguous link: " + name)


def incoming(store, key):
    """Seek the ID and its current and former paths, then keep only visible sources."""
    paths = store.db.execute(
        "select distinct path from revisions where id=? and path is not null and seq<=?",
        (key, store.cutoff if store.historical else maxsize),
    )
    destinations = {("path", store._path_key(path)) for (path,) in paths}
    destinations.add(("id", key))
    matches = []
    for kind, value in destinations:
        if store.historical:
            matches.extend(store.db.execute(
                """select l.position,r.id,l.path,l.href from document_links l join revisions r using(seq)
                   where l.kind=? and l.destination=? and r.seq=(
                       select max(seq) from revisions where id=r.id and seq<=?)""",
                (kind, value, store.cutoff),
            ))
        else:
            matches.extend(store.db.execute(
                """select l.position,n.id,l.path,l.href from document_links l join nodes n using(seq)
                   where l.kind=? and l.destination=?""",
                (kind, value),
            ))
    owners = {}
    for _, source, path, href in sorted(matches):
        if path and path not in owners:
            try:
                owners[path] = owner(store, path)
            except ValueError:
                owners[path] = None
        if not path or owners[path] == key:
            yield source, href


def outgoing(store, seq):
    for kind, value, path, href in store.db.execute(
        "select kind,destination,path,href from document_links where seq=? order by position", (seq,)
    ):
        if kind == "path":
            try:
                value = owner(store, path)
            except ValueError as exc:
                kind, value = "error", str(exc)
        yield kind, value, href
