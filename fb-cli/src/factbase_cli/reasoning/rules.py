"""Predicate and dependency constraints in the transaction's own graph."""

from collections import defaultdict
from graphlib import TopologicalSorter
from itertools import chain

from ..records import require
from . import entailment
from .graph import references


def _acyclic(start, successors, label, *, first=None):
    pending = [iter((first,)) if first is not None else iter(successors(start))]
    visited = set()
    while pending:
        node = next(pending[-1], None)
        if node is None:
            pending.pop()
            continue
        require(node != start, label + " cycle")
        if node not in visited:
            visited.add(node)
            pending.append(iter(successors(node)))


def added(store, subject, predicate, object):
    """Only a new triple can increase a degree or close a cycle."""
    store.get(subject)
    store.get(object)
    graph = store.graph
    s, p, o = store.terms.uri(subject), store.terms.uri(predicate), store.terms.uri(object)
    entailment.resource_property(store, entailment.declarations(store), p)
    if predicate in ("broader", "narrower"):
        start, end = (s, o) if predicate == "broader" else (o, s)
        _acyclic(
            start,
            lambda node: chain(graph.objects(node, store.terms.uri("broader")), graph.subjects(store.terms.uri("narrower"), node)),
            "topic",
            first=end,
        )



def changed(store):
    def dependencies(key):
        row = store.rows.get(key)
        if row and not row["deleted"]:
            for edge in references(store, row, []):
                if edge.relation == "depends" and not edge.pin:
                    yield edge.target

    def parents(key):
        row = store.rows.get(key)
        return row["parents"] if row and not row["deleted"] else ()

    schema = entailment.declarations(store) if store.written else None
    for key, (old, row) in store.written.items():
        if row["deleted"]:
            node = store.terms.uri(key)
            require((node, None, None) not in store.graph and (None, None, node) not in store.graph, f"remove triples referencing {key} before deleting it")
            continue
        for _ in entailment.values(store, row, schema):
            pass
        if row["parents"]:
            _acyclic(key, parents, "inheritance")
        if row["value_type"] in store.app.entries["codec"]:
            _acyclic(key, dependencies, "dependency")
        if row["rdf:type"] == "owl:DatatypeProperty":
            require((None, store.terms.uri(key), None) not in store.graph, f"{key} has resource edges")
    entailment.validate(store)


def audit_graph(store, links, errors):
    graphs = defaultdict(lambda: defaultdict(set))
    schema = entailment.declarations(store)
    for edge in links:
        s, p, o = edge.source, edge.relation, edge.target
        if edge.category == "semantic":
            try:
                store.get(s)
                entailment.resource_property(store, schema, store.terms.uri(p))
            except ValueError as exc:
                errors.append(str(exc))
        try:
            store.get(o, edge.pin or None)
        except ValueError as exc:
            errors.append(str(exc))
        if p == "rdfs:subClassOf" or p == "depends" and not edge.pin:
            graphs[p][s].add(o)
    for graph in graphs.values():
        try:
            TopologicalSorter(graph).prepare()
        except ValueError as exc:
            errors.append(str(exc))
