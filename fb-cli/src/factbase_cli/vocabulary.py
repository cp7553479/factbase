"""Compact terms in project records, canonical IRIs at the RDFLib boundary."""

from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, PROV, RDF, RDFS, SH, XSD

from .records import is_id, require

PREFIXES = {name: str(ns) for name, ns in (
    ("sh", SH), ("rdf", RDF), ("rdfs", RDFS), ("owl", OWL), ("xsd", XSD), ("prov", PROV), ("dcterms", DCTERMS),
)}
PROPERTIES = ("owl:ObjectProperty", "owl:DatatypeProperty", "owl:AnnotationProperty")
DECLARATIONS = ("owl:Class", *PROPERTIES)

# Only this PROV-O fragment participates in entailment.
PROVENANCE = Graph(bind_namespaces="none")
for prop, domain, target in (
    (PROV.wasDerivedFrom, PROV.Entity, PROV.Entity),
    (PROV.wasGeneratedBy, PROV.Entity, PROV.Activity),
    (PROV.used, PROV.Activity, PROV.Entity),
    (PROV.wasAttributedTo, PROV.Entity, PROV.Agent),
    (PROV.wasAssociatedWith, PROV.Activity, PROV.Agent),
):
    PROVENANCE.add((prop, RDFS.domain, domain))
    PROVENANCE.add((prop, RDFS.range, target))
for prop in (PROV.wasQuotedFrom, PROV.wasRevisionOf, PROV.hadPrimarySource):
    PROVENANCE.add((prop, RDFS.subPropertyOf, PROV.wasDerivedFrom))


class Vocabulary:
    """Resolve all IDs relative to the durable project base or an explicit binding."""

    def __init__(self, root, db, write):
        self.base = Namespace(db.execute("select base from project").fetchone()[0])
        self.prefixes = PREFIXES | dict(db.execute("select prefix, namespace from namespaces"))
        path = root / "ontology.ttl"
        self.graph = self.parse(path) if path.is_file() else Graph(bind_namespaces="none")
        for prefix, ns in self.graph.namespaces():
            namespace = str(ns)
            if not prefix and namespace == str(self.base):
                continue
            require(prefix and not namespace.startswith(self.base), "expected an absolute shared namespace")
            if prefix in self.prefixes:
                require(self.prefixes[prefix] == namespace, f"cannot rebind {prefix}")
            else:
                require(namespace not in self.prefixes.values(), "duplicate namespace: " + namespace)
                # A prefix cannot change the identity of an existing local ID or predicate.
                first, last = prefix + ":", prefix + ";"
                occupied = db.execute("select 1 from nodes where id>=? and id<? limit 1", (first, last)).fetchone()
                local = db.execute("select 1 from triples where predicate>=? and predicate<? limit 1", (str(self.base[first]), str(self.base[last]))).fetchone()
                require(not occupied and not local, "prefix already used locally: " + prefix)
                if write:
                    db.execute("insert into namespaces values(?,?)", (prefix, namespace))
                self.prefixes[prefix] = namespace

        self.reverse = sorted(self.prefixes.items(), key=lambda pair: -len(pair[1]))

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
        for prefix, namespace in self.reverse:
            if value.startswith(namespace):
                return prefix + ":" + value[len(namespace):]
        return value
