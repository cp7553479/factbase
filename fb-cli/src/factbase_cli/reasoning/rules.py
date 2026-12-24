"""Predicate and dependency constraints in the transaction's own graph."""

from collections import Counter, defaultdict
from dataclasses import dataclass
from graphlib import TopologicalSorter
from itertools import chain, islice

from ..persistence.triples import key as term_id
from ..persistence.triples import uri
from ..records import require
from . import ontology
from .graph import references


@dataclass(frozen=True)
class Predicate:
    domain: str | None = None
    range: str | None = None
    max_out: int | None = None
    max_in: int | None = None
    acyclic: bool = False


def _rule(store, predicate):
    policy = store.app.entries["predicate"].get(predicate)
    rule = policy.fn if policy else Predicate()
    declaration = ontology.predicate(store.rows.get(predicate))
    return rule, {
        "domain": (rule.domain, declaration.get("domain")),
        "range": (rule.range, declaration.get("range")),
    }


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
    rule, constraints = _rule(store, predicate)
    ontology.endpoint(store, subject, constraints["domain"], predicate, "domain")
    ontology.endpoint(store, object, constraints["range"], predicate, "range")
    graph = store.graph
    s, p, o = uri(subject), uri(predicate), uri(object)
    for limit, neighbors in ((rule.max_out, graph.objects(s, p)), (rule.max_in, graph.subjects(p, o))):
        if limit is not None:
            require(next(islice(neighbors, limit, None), None) is None, predicate + ": cardinality exceeded")
    if predicate in ("broader", "narrower"):
        start, end = (s, o) if predicate == "broader" else (o, s)
        _acyclic(
            start,
            lambda node: chain(graph.objects(node, uri("broader")), graph.subjects(uri("narrower"), node)),
            "topic",
            first=end,
        )
    elif rule.acyclic:
        _acyclic(s, lambda node: graph.objects(node, p), predicate, first=o)


def changed(store):
    """Follow the affected index ranges lazily. The first violation aborts the write."""

    def facts(column, key):
        for (owner,) in store.db.execute(f"select id from nodes where {column}=?", (key,)):
            if owner in store.written:
                continue
            fields = ontology.properties(store.rows[owner])
            if column == "fact_subject" and fields["p"] in changed_predicates:
                continue
            ontology.scalar(store, owner, fields)

    def dependencies(key):
        row = store.rows.get(key)
        if row and not row["deleted"]:
            for edge in references(store, row, []):
                if edge.relation == "depends" and not edge.pin:
                    yield edge.target

    def parents(key):
        row = store.rows.get(key)
        return row["parents"] if row and not row["deleted"] else ()

    changed_predicates = {}
    for key, (old, row) in store.written.items():
        before, after = ontology.predicate(old), ontology.predicate(row)
        if before or after:
            fields = {k for k in ("domain", "range", "min", "max", "unit") if before.get(k) != after.get(k)}
            if fields:
                changed_predicates[key] = fields
    for key, (old, row) in store.written.items():
        if not row["deleted"]:
            ontology.scalar(store, key, ontology.properties(row))
            if row["parents"]:
                _acyclic(key, parents, "inheritance")
            if row["data"].get("expression") or row["body"] or row["format"] == "markdown" or row["value_type"] in store.app.entries["codec"]:
                _acyclic(key, dependencies, "dependency")
        if changes := changed_predicates.get(key):
            _, constraints = _rule(store, key)
            for side, select in (("domain", store.graph.subjects), ("range", store.graph.objects)):
                if side in changes and any(kind is not None for kind in constraints[side]):
                    for term in select(predicate=uri(key), unique=True):
                        ontology.endpoint(store, term_id(term), constraints[side], key, side)
            facts("fact_predicate", key)
        if old and (row["deleted"] or (old["type"], old["type_rev"]) != (row["type"], row["type_rev"])):
            # Check each incident predicate once per side, regardless of degree.
            node = uri(key)
            if row["deleted"]:
                require(
                    (node, None, None) not in store.graph and (None, None, node) not in store.graph,
                    f"remove triples referencing {key} before deleting it",
                )
                facts("fact_subject", key)
                continue
            for side, terms in (
                ("domain", store.graph.predicates(subject=node, unique=True)),
                ("range", store.graph.predicates(object=node, unique=True)),
            ):
                for term in terms:
                    predicate = term_id(term)
                    if side in changed_predicates.get(predicate, ()):
                        continue
                    _, constraints = _rule(store, predicate)
                    ontology.endpoint(store, key, constraints[side], predicate, side)
            facts("fact_subject", key)


def audit_graph(store, links, errors):
    """Check every edge once, collecting independent errors for the explicit audit."""
    degrees = Counter()
    graphs = defaultdict(lambda: defaultdict(set))
    policies = {}
    for edge in links:
        s, p, o = edge.source, edge.relation, edge.target
        if edge.category == "semantic":
            if p not in policies:
                policies[p] = _rule(store, p)
            rule, constraints = policies[p]
            for node, side, limit in ((s, "domain", rule.max_out), (o, "range", rule.max_in)):
                degrees[p, side, node] += 1
                degree = degrees[p, side, node]
                if degree == 1:
                    try:
                        ontology.endpoint(store, node, constraints[side], p, side, errors=errors)
                    except (ValueError, TypeError, KeyError) as exc:
                        errors.append(str(exc))
                if limit is not None and degree == limit + 1:
                    errors.append(p + ": cardinality exceeded")
            if rule.acyclic:
                graphs["predicate", p][s].add(o)
        else:
            try:
                store.get(o, edge.pin or None)
            except ValueError as exc:
                errors.append(str(exc))
            if p == "extends" or p == "depends" and not edge.pin:
                graphs["reference", p][s].add(o)
    for graph in graphs.values():
        try:
            TopologicalSorter(graph).prepare()
        except ValueError as exc:
            errors.append(str(exc))
