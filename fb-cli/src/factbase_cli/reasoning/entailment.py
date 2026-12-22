"""Bounded explainable graph entailment."""

from ..records import require
from .ontology import semantic_property


def reason(store, *, budget=500, depth=3, explain=False):
    """Return bounded RDFLib/OWL-RL closure, not full OWL-DL reasoning."""
    require(type(budget) is int and budget >= 1, "budget must be positive")
    require(type(depth) is int and depth >= 0, "depth must be non-negative")
    from owlrl import DeductiveClosure, OWLRL_Semantics
    from rdflib import Graph, URIRef

    from .graph import edges

    triples = []
    for edge in edges(store, []):
        predicate = semantic_property(edge.relation)
        predicate = {
            "http://www.w3.org/2000/01/rdf-schema#subClassOf": "rdfs:subClassOf",
            "http://www.w3.org/2000/01/rdf-schema#subPropertyOf": "rdfs:subPropertyOf",
        }.get(predicate, edge.relation)
        triples.append((edge.source, predicate, edge.target))
    # Keep Factbase identifiers as URI fragments while accepting both the
    # compact vocabulary used by the graph and standard RDF/RDFS/OWL terms.
    base = "https://factbase.local/id/"
    vocab = {
        "rdfs:subClassOf": "http://www.w3.org/2000/01/rdf-schema#subClassOf",
        "rdfs:subPropertyOf": "http://www.w3.org/2000/01/rdf-schema#subPropertyOf",
        "rdfs:domain": "http://www.w3.org/2000/01/rdf-schema#domain",
        "rdfs:range": "http://www.w3.org/2000/01/rdf-schema#range",
        "owl:inverseOf": "http://www.w3.org/2002/07/owl#inverseOf",
        "owl:SymmetricProperty": "http://www.w3.org/2002/07/owl#SymmetricProperty",
        "owl:TransitiveProperty": "http://www.w3.org/2002/07/owl#TransitiveProperty",
        "rdf:type": "http://www.w3.org/1999/02/22-rdf-syntax-ns#type",
    }
    graph = Graph()
    for subject, predicate, obj in triples:
        p = vocab.get(predicate, predicate)
        predicate_uri = vocab.get(p, p)
        if not predicate_uri.startswith(("http://", "https://")):
            predicate_uri = base + predicate_uri
        graph.add(
            (
                URIRef(base + str(subject)),
                URIRef(predicate_uri),
                URIRef(base + str(obj)),
            )
        )
    original = set(graph)
    DeductiveClosure(
        OWLRL_Semantics, axiomatic_triples=False, datatype_axioms=False
    ).expand(graph)
    inferred = []
    for subject, predicate, obj in graph:
        if (subject, predicate, obj) in original:
            continue
        inferred.append(
            (
                str(subject).removeprefix(base),
                str(predicate),
                str(obj).removeprefix(base),
            )
        )
    inferred.sort()
    added = inferred[:budget]
    evidence = [{"triple": t, "because": "owlrl"} for t in added]
    result = {
        "items": [{"subject": s, "predicate": p, "object": o} for s, p, o in added],
        "count": len(added),
        "truncated": len(added) < len(inferred),
        "source": "logical_entailment",
        "engine": "rdflib+owlrl",
        "depth": depth,
        "supported": ["RDFS", "OWL-RL subset"],
        "unsupported": "full OWL-DL",
    }
    if explain:
        result["explanation"] = evidence
    return result
