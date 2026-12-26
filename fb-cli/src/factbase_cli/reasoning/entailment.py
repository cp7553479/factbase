"""RDF projection of revision metadata and the session's indexed resource edges."""

from rdflib import Graph, Literal, URIRef
from rdflib.graph import ReadOnlyGraphAggregate
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, XSD

from ..records import require
from ..vocabulary import DECLARATIONS, PROVENANCE
from .ontology import is_implicit_type, properties


def declarations(store, ids=None):
    """Only schema nodes participate. Ordinary record keys never declare predicates."""
    graph = Graph(bind_namespaces="none")
    if not store.historical:
        graph += store.terms.graph
    if ids is not None:
        rows = (row for id in ids if (row := store.rows.live(id)) and row["rdf:type"] in DECLARATIONS)
    elif store.historical:
        rows = (row for row in store.rows.values() if not row["deleted"] and row["rdf:type"] in DECLARATIONS)
    else:
        rows = (store.rows[id] for (id,) in store.db.execute("select id from nodes where type in (?,?,?,?) and not deleted", DECLARATIONS))
    for row in rows:
        if is_implicit_type(row["data"]):
            continue
        subject, kind = store.terms.uri(row["id"]), row["rdf:type"]
        graph.add((subject, RDF.type, store.terms.uri(kind)))
        fields = properties(row)
        for attr in (RDFS.label, RDFS.comment):
            if text := fields.get(store.terms.key(attr)):
                graph.add((subject, attr, Literal(text)))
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
    for kind in DECLARATIONS:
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
            item["rdfs:label"] = str(graph.value(subject, RDFS.label) or id)
            if comment := graph.value(subject, RDFS.comment):
                item["rdfs:comment"] = str(comment)
            for attr in (RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range):
                ids = sorted(store.terms.key(value) for value in graph.objects(subject, attr))
                if ids:
                    fields[store.terms.key(attr)] = ids[0] if attr in (RDFS.domain, RDFS.range) and len(ids) == 1 else ids
            result[id] = item
    return result


def resource_property(store, name):
    predicate = store.terms.uri(name)
    require(predicate not in (RDF.type, RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range, DCTERMS.references, RDFS.label, RDFS.comment),
            f"{store.terms.key(predicate)} belongs to node metadata")
    row = store.rows.live(name)
    require(not (row and row["rdf:type"] == "owl:DatatypeProperty") and (predicate, RDF.type, OWL.DatatypeProperty) not in store.terms.graph, f"{name} requires a literal")


def values(store, row, schema):
    """Map only declared properties to RDF. Preserve exact lexical decimal values."""
    if is_implicit_type(row["data"]):
        return
    yield RDF.type, store.terms.uri(row["rdf:type"])
    if "rdfs:label" in row["meta"] or "rdfs:label" in row["data"]:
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
            require((prop, None, None) not in PROVENANCE and (prop, RDF.type, OWL.ObjectProperty) not in schema, f"{field} requires add")
            continue
        for part in value if isinstance(value, list) else [value]:
            require(type(part) in (str, int, bool), f"{field} requires a literal")
            literal = Literal(part, datatype=datatype, normalize=False)
            require(not literal.ill_typed, f"invalid {field} on {row['id']}")
            yield prop, literal


def validate(store, errors=None):
    """Validate changed terms locally, or the explicit dataset when shapes are present."""
    path = store.root / "shapes.ttl"
    shaped = not store.historical and path.is_file()
    if shaped or errors is not None:
        rows = store.rows.values()
        schema = declarations(store)
    else:
        if not store.written:
            return
        rows = [row for _, row in store.written.values()]
        schema = declarations(store, {name for row in rows for name in properties(row)})
    for row in rows:
        if row["deleted"]:
            continue
        try:
            for predicate, target in values(store, row, schema):
                if shaped:
                    schema.add((store.terms.uri(row["id"]), predicate, target))
        except ValueError as exc:
            if errors is None:
                raise
            errors.append(str(exc))
    if not shaped:
        return
    from pyshacl import validate as shacl
    from pyshacl.errors import ReportableRuntimeError

    shapes = store.terms.parse(path)
    data = ReadOnlyGraphAggregate([store.graph, schema])
    try:
        conforms, _, report = shacl(data, shacl_graph=shapes, inference="none", abort_on_first=errors is None)
    except ReportableRuntimeError as exc:
        raise ValueError(f"shapes.ttl: {exc}") from exc
    if not conforms:
        if errors is None:
            raise ValueError(report)
        errors.append(report)


def statements(store, schema, rules, subject):
    row = store.rows.live(store.terms.key(subject))
    direct = set(schema.predicate_objects(subject))
    direct.update(store.graph.predicate_objects(subject))
    implied = set()
    if row:
        direct.update(values(store, row, schema))
    for predicate, target in direct:
        if predicate in (RDFS.subClassOf, RDFS.subPropertyOf):
            implied.update((predicate, ancestor) for ancestor in rules.transitive_objects(target, predicate))
        for parent in rules.transitive_objects(predicate, RDFS.subPropertyOf):
            implied.add((parent, target))
            implied.update((RDF.type, domain) for domain in rules.objects(parent, RDFS.domain))
    incoming = set(store.graph.predicates(object=subject))
    incoming.update(schema.predicates(object=subject))
    for predicate in incoming:
        for parent in rules.transitive_objects(predicate, RDFS.subPropertyOf):
            implied.update((RDF.type, target) for target in rules.objects(parent, RDFS.range))
    for predicate, target in direct | implied:
        if predicate == RDF.type:
            implied.update((RDF.type, parent) for parent in rules.transitive_objects(target, RDFS.subClassOf))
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
    rules = ReadOnlyGraphAggregate([schema, PROVENANCE])
    if subject is not None:
        subjects = (subject,)
    else:
        subjects = {s for s in schema.subjects() if isinstance(s, URIRef)}
        if store.historical:
            ids = (row["id"] for row in store.rows.values() if not row["deleted"])
        else:
            ids = (id for (id,) in store.db.execute("select id from nodes where not deleted"))
        subjects.update(map(store.terms.uri, ids))
        subjects = sorted(subjects)
    for source in subjects:
        for prop, target, inferred in statements(store, schema, rules, source):
            if (predicate is None or prop == predicate) and (object is None or target == object):
                yield dict(subject=store.terms.key(source), predicate=store.terms.key(prop), object=term(store, target), inferred=inferred)
