"""One RDFLib graph on the SQLite connection owned by the current Store session."""

import json

from rdflib import URIRef
from rdflib.store import Store

NAMESPACE = "https://factbase.local/id/"
COLUMNS = ("subject", "predicate", "object")
SCHEMA = """
create table triples(
    subject text not null, predicate text not null, object text not null,
    primary key(subject, predicate, object)
) without rowid;
create index triples_pos on triples(predicate, object, subject);
create index triples_osp on triples(object, subject, predicate);
"""


def uri(value):
    """An unbound position stays a wildcard, including in Graph.remove."""
    return None if value is None else URIRef(NAMESPACE + value)


def key(term):
    return str(term).removeprefix(NAMESPACE)


def _match(pattern):
    bound = [(column, str(term)) for column, term in zip(COLUMNS, pattern) if term is not None]
    clause = " and ".join(column + "=?" for column, _ in bound)
    return " where " + clause if bound else "", [value for _, value in bound]


class SQLite(Store):
    """One default graph of Factbase IRIs. Only the session controls transactions."""

    def __init__(self, db, *, historical=False):
        super().__init__()
        self.db = db
        self.historical = historical

    def add(self, triple, context, quoted=False):
        self.db.execute("insert into triples values(?,?,?) on conflict do nothing", tuple(map(str, triple)))
        super().add(triple, context, quoted)

    def remove(self, triple, context=None):
        clause, values = _match(triple)
        self.db.execute("delete from triples" + clause, values)
        super().remove(triple, context)

    def triples(self, triple_pattern, context=None):
        # Authored triples have no revision history. Every RDFLib projection
        # reads this iterator, so a historical view never consults live edges.
        if self.historical:
            return
        clause, values = _match(triple_pattern)
        # Keep pages deterministic without sorting a predicate-only index range.
        order = "object,subject" if triple_pattern[1] is not None else "subject,predicate,object"
        for row in self.db.execute("select subject,predicate,object from triples" + clause + " order by " + order, values):
            yield tuple(map(URIRef, row)), iter(())

    def neighborhoods(self, ids, offset, limit):
        """Seek both index ranges per anchor and read one lookahead edge per page."""
        if self.historical:
            for id in ids:
                yield id, []
            return
        rows = self.db.execute(
            """select a.value, (
                 select json_group_array(json_array(subject,predicate,object)) from (
                   select * from (select * from triples where subject=a.value order by predicate,object)
                   union all
                   select * from (select * from triples where object=a.value and subject<>a.value order by subject,predicate)
                   limit ? offset ?
                 )
               ) from json_each(?) a""",
            (limit + 1, offset, json.dumps([uri(id) for id in ids])),
        )
        for anchor, edges in rows:
            yield key(anchor), json.loads(edges)

    def positions(self, position, pattern):
        """Distinct IDs at one position of the indexed matches, in index order."""
        if self.historical:
            return iter(())
        clause, values = _match(pattern)
        return (key(row[0]) for row in self.db.execute(f"select distinct {position} from triples" + clause + f" order by {position}", values))

    def counts(self, subject, predicate, object):
        """Count the distinct endpoints of one predicate within its index range."""
        if subject is not None and object is not None:
            return {"subjects": 1, "objects": 1}
        clause, values = _match((subject, predicate, object))
        if subject is not None or object is not None:
            count = self.db.execute("select count(*) from triples" + clause, values).fetchone()[0]
            return {
                "subjects": 1 if subject is not None else count,
                "objects": 1 if object is not None else count,
            }
        subjects, objects = self.db.execute("select count(distinct subject),count(distinct object) from triples" + clause, values).fetchone()
        return {"subjects": subjects, "objects": objects}

    def __len__(self, context=None):
        if self.historical:
            return 0
        return self.db.execute("select count(*) from triples").fetchone()[0]
