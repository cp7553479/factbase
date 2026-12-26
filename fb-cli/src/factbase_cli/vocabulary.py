"""Compact terms in project records, canonical IRIs at the RDFLib boundary."""

from rdflib import URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, XSD

NAMESPACE = "https://factbase.local/id/"
PREFIXES = {name: str(ns) for name, ns in (
    ("rdf", RDF), ("rdfs", RDFS), ("owl", OWL), ("xsd", XSD), ("prov", PROV), ("dcterms", DCTERMS),
)}
PROPERTIES = {"owl:ObjectProperty", "owl:DatatypeProperty", "owl:AnnotationProperty"}

# (superproperties, domain, range). Only the selected PROV-O entailments.
PROVENANCE = {
    "prov:wasDerivedFrom": ((), "prov:Entity", "prov:Entity"),
    "prov:wasGeneratedBy": ((), "prov:Entity", "prov:Activity"),
    "prov:used": ((), "prov:Activity", "prov:Entity"),
    "prov:wasAttributedTo": ((), "prov:Entity", "prov:Agent"),
    "prov:wasAssociatedWith": ((), "prov:Activity", "prov:Agent"),
    **{term: (("prov:wasDerivedFrom",), "prov:Entity", "prov:Entity")
       for term in ("prov:wasQuotedFrom", "prov:wasRevisionOf", "prov:hadPrimarySource")},
}


def uri(value):
    if value is None:
        return None
    prefix, sep, local = value.partition(":")
    return URIRef(PREFIXES[prefix] + local if sep and prefix in PREFIXES else NAMESPACE + value)


def key(term):
    value = str(term)
    if value.startswith(NAMESPACE):
        return value[len(NAMESPACE):]
    for prefix, namespace in PREFIXES.items():
        if value.startswith(namespace):
            return prefix + ":" + value[len(namespace):]
    raise ValueError("unknown graph namespace: " + value)
