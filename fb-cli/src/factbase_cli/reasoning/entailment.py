"""RDF projection of revision metadata and the session's indexed resource edges."""

from rdflib import Graph, Literal, URIRef
from rdflib.graph import ReadOnlyGraphAggregate
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

from ..records import require
from ..vocabulary import PROPERTIES, PROVENANCE
from .ontology import held, is_implicit_type, properties


def declarations(store):
    """Only schema nodes participate. Ordinary record keys never declare predicates."""
    graph = Graph()
    if not store.historical:
        graph += store.terms.graph
    kinds = (*sorted(PROPERTIES), "owl:Class")
    if store.historical:
        rows = (row for row in store.rows.values() if not row["deleted"] and row["rdf:type"] in kinds)
    else:
        rows = (store.rows[id] for (id,) in store.db.execute("select id from nodes where type in (?,?,?,?) and not deleted", kinds))
    for row in rows:
        if is_implicit_type(row["data"]):
            continue
        subject, kind = store.terms.uri(row["id"]), row["rdf:type"]
        graph.add((subject, RDF.type, store.terms.uri(kind)))
        fields = properties(row)
        if kind == "owl:Class":
            for parent in row["parents"]:
                graph.add((subject, RDFS.subClassOf, store.terms.uri(parent)))
        else:
            for parent in fields.get("rdfs:subPropertyOf", []):
                graph.add((subject, RDFS.subPropertyOf, store.terms.uri(parent)))
            for attr in (RDFS.domain, RDFS.range):
                if target := fields.get(store.terms.key(attr)):
                    graph.add((subject, attr, store.terms.uri(target)))
    return graph


def catalogue(store):
    """Expose explicit declarations from the same graph used for entailment."""
    graph = declarations(store)
    result = {}
    for kind in ("owl:Class", *sorted(PROPERTIES)):
        for subject in sorted(graph.subjects(RDF.type, store.terms.uri(kind))):
            if not isinstance(subject, URIRef):
                continue
            id = store.terms.key(subject)
            row = store.rows.live(id)
            fields = {}
            item = {"id": id, "rdf:type": kind, "properties": fields}
            if row and not is_implicit_type(row["data"]):
                attrs = properties(row)
                fields.update({k: attrs[k] for k in ("fields", "required") if k in attrs})
                item["rev"] = row["rev"]
                if row["path"]:
                    item["url"] = row["path"]
                if "rdfs:comment" in attrs:
                    item["rdfs:comment"] = attrs["rdfs:comment"]
            item["rdfs:label"] = str(graph.value(subject, RDFS.label) or (row["rdfs:label"] if row else id))
            if comment := graph.value(subject, RDFS.comment):
                item["rdfs:comment"] = str(comment)
            for attr in (RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range):
                ids = sorted(store.terms.key(value) for value in graph.objects(subject, attr))
                if ids:
                    fields[store.terms.key(attr)] = ids[0] if attr in (RDFS.domain, RDFS.range) and len(ids) == 1 else ids
            result[id] = item
    return result


def resource_property(store, graph, predicate):
    require(predicate not in (RDF.type, RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range, DCTERMS.references, RDFS.label, RDFS.comment),
            f"{store.terms.key(predicate)} belongs to node metadata")
    require((predicate, RDF.type, OWL.DatatypeProperty) not in graph, f"{store.terms.key(predicate)} requires a literal")


def values(store, row, schema):
    """Map only declared properties to RDF. Preserve exact lexical decimal values."""
    subject = store.terms.uri(row["id"])
    yield RDF.type, store.terms.uri(row["rdf:type"])
    yield RDFS.label, Literal(row["rdfs:label"])
    for ref in row["data"].get("dcterms:references", []):
        yield DCTERMS.references, store.terms.uri(ref["id"])
    for field, value in properties(row).items():
        if value is None or field in ("rdf:type", "rdfs:label", "dcterms:references"):
            continue
        prop = store.terms.uri(field)
        if prop == RDFS.comment or (prop, RDF.type, OWL.AnnotationProperty) in schema:
            datatype = None
        elif (prop, RDF.type, OWL.DatatypeProperty) in schema:
            datatype = schema.value(prop, RDFS.range)
        else:
            require((prop, RDF.type, OWL.ObjectProperty) not in schema, f"{field} requires add")
            continue
        for part in value if isinstance(value, list) else [value]:
            require(type(part) in (str, int, bool), f"{field} requires a literal")
            literal = Literal(part, datatype=datatype, normalize=False)
            require(not literal.ill_typed, f"invalid {field} on {store.terms.key(subject)}")
            yield prop, literal


def validate(store, errors=None):
    """Keep the writable SQLite graph separate from the read-only SHACL input."""
    path = store.root / "shapes.ttl"
    if store.historical or not path.is_file():
        return
    from pyshacl import validate as shacl

    shapes = store.terms.parse(path)
    data = declarations(store)
    for row in store.rows.values():
        if not row["deleted"]:
            for predicate, target in values(store, row, data):
                data.add((store.terms.uri(row["id"]), predicate, target))
    conforms, _, report = shacl(ReadOnlyGraphAggregate([store.graph, data]), shacl_graph=shapes, inference="none", abort_on_first=errors is None)
    if not conforms:
        if errors is None:
            raise ValueError(report)
        errors.append(report)


def ancestors(graph, term, relation):
    return graph.transitive_objects(term, relation)


def statements(store, schema, subject):
    row = store.rows.live(store.terms.key(subject))
    direct = set(schema.predicate_objects(subject))
    direct.update(store.graph.predicate_objects(subject))
    implied = set()
    if row:
        direct.update(values(store, row, schema))
        for rule in held(store, row):
            implied.add((RDF.type, store.terms.uri(rule["id"])))
    for predicate, target in direct:
        if predicate in (RDFS.subClassOf, RDFS.subPropertyOf):
            implied.update((predicate, ancestor) for ancestor in ancestors(schema, target, predicate))
        for parent in ancestors(schema, predicate, RDFS.subPropertyOf):
            implied.add((parent, target))
            implied.update((RDF.type, domain) for domain in schema.objects(parent, RDFS.domain))
    for predicate in store.graph.predicates(object=subject, unique=True):
        for parent in ancestors(schema, predicate, RDFS.subPropertyOf):
            implied.update((RDF.type, target) for target in schema.objects(parent, RDFS.range))
    for predicate, target in direct | implied:
        if predicate == RDF.type:
            implied.update((RDF.type, parent) for parent in ancestors(schema, target, RDFS.subClassOf))
    for inferred, pairs in ((False, direct), (True, implied - direct)):
        for predicate, target in sorted(pairs):
            yield predicate, target, inferred


def term(store, value):
    if isinstance(value, Literal):
        result = {"@value": str(value), "@type": store.terms.key(value.datatype or XSD.string)}
        if value.language:
            result = {"@value": str(value), "@language": value.language}
        return result
    return store.terms.key(value)


def query(store, subject, predicate, object):
    schema = declarations(store)
    for name, (parents, domain, target) in PROVENANCE.items():
        prop = store.terms.uri(name)
        schema.add((prop, RDF.type, OWL.ObjectProperty))
        schema.add((prop, RDFS.domain, store.terms.uri(domain)))
        schema.add((prop, RDFS.range, store.terms.uri(target)))
        for parent in parents:
            schema.add((prop, RDFS.subPropertyOf, store.terms.uri(parent)))
    subjects = [store.terms.uri(subject)] if subject else sorted({store.terms.uri(row["id"]) for row in store.rows.values() if not row["deleted"]} | {s for s in schema.subjects() if isinstance(s, URIRef)})
    for source in subjects:
        for prop, target, inferred in statements(store, schema, source):
            if (predicate is None or prop == store.terms.uri(predicate)) and (object is None or target == store.terms.uri(object)):
                yield dict(subject=store.terms.key(source), predicate=store.terms.key(prop), object=term(store, target), inferred=inferred)
