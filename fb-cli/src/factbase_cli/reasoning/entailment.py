"""Compute consequences per subject from the session view, without graph writes."""

from ..vocabulary import PROVENANCE
from .graph import active, authored


def statements(store, row):
    subject = row["id"]
    direct = {(edge.relation, edge.target) for edge in authored(store, subject=subject)}
    implied = set()
    for predicate, target in direct:
        if predicate in PROVENANCE:
            parents, domain, _ = PROVENANCE[predicate]
            implied.update((parent, target) for parent in parents)
            implied.add(("rdf:type", domain))
    for edge in authored(store, object=subject):
        if edge.relation in PROVENANCE:
            implied.add(("rdf:type", PROVENANCE[edge.relation][2]))
    for inferred, pairs in ((False, direct), (True, implied - direct)):
        for predicate, target in sorted(pairs):
            yield dict(subject=subject, predicate=predicate, object=target, inferred=inferred)


def query(store, subject, predicate, object):
    rows = (store.get(subject),) if subject else active(store)
    for row in rows:
        for item in statements(store, row):
            if (predicate is None or predicate == item["predicate"]) and (object is None or object == item["object"]):
                yield item
