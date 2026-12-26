"""Compact terms in project records, canonical IRIs at the RDFLib boundary."""

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, XSD

from .records import is_id, require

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


class Vocabulary:
    """Resolve all IDs relative to the durable project base or an explicit binding."""

    def __init__(self, root, db, write):
        self.base = Namespace(db.execute("select base from project").fetchone()[0])
        self.prefixes = PREFIXES | dict(db.execute("select prefix, namespace from namespaces"))
        path = root / "ontology.ttl"
        self.graph = self.parse(path) if path.is_file() else Graph(bind_namespaces="none")
        for prefix, ns in self.graph.namespaces():
            namespace = str(ns)
            require(prefix and not namespace.startswith(self.base), "expected an absolute shared namespace")
            if prefix in self.prefixes:
                require(self.prefixes[prefix] == namespace, f"cannot rebind {prefix}")
            else:
                require(namespace not in self.prefixes.values(), "duplicate namespace: " + namespace)
                if write:
                    db.execute("insert into namespaces values(?,?)", (prefix, namespace))
                self.prefixes[prefix] = namespace

    def parse(self, path):
        try:
            return Graph(bind_namespaces="none").parse(data=path.read_bytes(), format="turtle", publicID=str(self.base))
        except Exception as exc:
            raise ValueError(f"{path.name}: {exc}") from exc

    def uri(self, value):
        if value is None:
            return None
        prefix, sep, local = value.partition(":")
        if sep and prefix in self.prefixes:
            return URIRef(self.prefixes[prefix] + local)
        return self.base[value]

    def pattern(self, *values):
        require(all(v is None or is_id(v) for v in values), "expected a Factbase ID")
        return tuple(map(self.uri, values))

    def key(self, term):
        value = str(term)
        if value.startswith(self.base):
            return value[len(self.base):]
        for prefix, namespace in self.prefixes.items():
            if value.startswith(namespace):
                return prefix + ":" + value[len(namespace):]
        return value
