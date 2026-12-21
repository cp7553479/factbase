"""Optional project vocabulary shared by native documents and structured nodes."""

from graphlib import TopologicalSorter

from .records import number, require

# Stable semantic names at the application boundary.  The RDF terms are used
# only when exporting/entailing; callers should use the natural Factbase name.
SEMANTIC_PROPERTIES = {
    "supported_by": "http://www.w3.org/ns/prov#wasDerivedFrom",
    "sourced_from": "http://www.w3.org/ns/prov#hadPrimarySource",
}


def semantic_property(name):
    """Return the bounded standard mapping for a Factbase predicate."""
    require(isinstance(name, str) and name, "property name required")
    return SEMANTIC_PROPERTIES.get(name, name)


def bounded_entailment(triples):
    """Apply small RDFS/OWL-safe closure and explain each inferred triple.

    This intentionally handles only subclass and subproperty transitivity;
    full OWL-DL reasoning remains outside Factbase's scope.
    """
    triples = {tuple(t) for t in triples}
    explanations = []
    changed = True
    while changed:
        changed = False
        for subject, predicate, obj in list(triples):
            if predicate not in {"rdfs:subClassOf", "rdfs:subPropertyOf"}:
                continue
            for parent, same_predicate, grandparent in list(triples):
                if same_predicate != predicate or parent != obj:
                    continue
                inferred = (subject, predicate, grandparent)
                if inferred not in triples:
                    triples.add(inferred)
                    explanations.append({"triple": inferred, "because": predicate})
                    changed = True
    return triples, explanations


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


VIEW_SCHEMAS = {
    "summary": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": [],
        "depth": 0,
    },
    "entity": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": [],
        "depth": 0,
    },
    "relation": {
        "fields": ["name", "summary", "id", "type", "ref"],
        "relations": ["source", "target"],
        "depth": 1,
    },
}


def view_schema(store, view):
    require(view in VIEW_SCHEMAS, "unknown view: " + view)
    return {"name": view, **VIEW_SCHEMAS[view], "read_only": True}


def _view_row(row, view):
    from .entity import Entity
    from .views import summary

    result = summary(Entity.from_row(row))
    result["ref"] = f"@{row['id']}#{row['rev']}"
    # Summary values are intentionally excluded: only the declared short summary survives.
    value = properties(row).get("summary")
    result.pop("value", None)
    if value:
        result["summary"] = value
    if view == "relation" and "_ends" in row["data"]:
        ends = row["data"]["_ends"]
        result["source"], result["target"] = ends[0], ends[1]
    return {
        k: result[k]
        for k in VIEW_SCHEMAS[view]["fields"] + VIEW_SCHEMAS[view]["relations"]
        if k in result
    }


def view_query(
    store, view, where=None, kind=None, offset=0, limit=50, depth=0, budget=500
):
    from .graph import active

    schema = view_schema(store, view)
    require(isinstance(where, (dict, type(None))), "expected object for where")
    require(0 <= depth <= schema["depth"], "view depth exceeds schema budget")
    require(budget >= 1, "budget must be positive")
    require(0 <= offset and 1 <= limit <= 1000, "invalid pagination")
    rows = []
    for row in active(store):
        if len(rows) >= budget:
            break
        if view == "relation" and "_ends" not in row["data"]:
            continue
        if view == "entity" and "_ends" in row["data"]:
            continue
        if kind and not (row["type"] == kind or node_type(row) == kind):
            continue
        props = properties(row)
        if where and not all((row.get(k, props.get(k)) == v) for k, v in where.items()):
            continue
        rows.append(_view_row(row, view))
    page = rows[offset : offset + limit]
    return {
        "items": page,
        "offset": offset,
        "total": len(rows),
        "truncated": len(rows) > offset + limit or len(rows) >= budget,
        "next_offset": offset + limit if len(rows) > offset + limit else None,
        "budget": budget,
        "schema": schema,
    }


def discover(
    store, phrase="", kind=None, view="summary", offset=0, limit=50, budget=500
):
    result = view_query(store, view, kind=kind, offset=0, limit=limit, budget=budget)
    needle = phrase.casefold()
    if needle:
        result["items"] = [
            r
            for r in result["items"]
            if needle
            in " ".join(
                str(r.get(k, "")) for k in ("name", "summary", "id", "type")
            ).casefold()
        ]
    result["total"] = len(result["items"])
    result["items"] = result["items"][offset : offset + limit]
    result["offset"] = offset
    result["next_offset"] = offset + limit if result["total"] > offset + limit else None
    result["truncated"] = result["next_offset"] is not None
    return result


def properties(row):
    return row["meta"] | row["data"]


def node_type(row):
    fields = properties(row)
    return fields.get("type", fields.get("kind", row.get("type")))


def relations(row):
    fields = properties(row)
    mapping = fields.get("relations", {})
    require(isinstance(mapping, dict), "relations must map predicates to IDs")
    for predicate, targets in mapping.items():
        for target in targets if isinstance(targets, list) else [targets]:
            require(
                isinstance(predicate, str)
                and predicate
                and isinstance(target, str)
                and target,
                "invalid semantic relation",
            )
            yield row["id"], target, predicate
    if all(k in fields for k in ("s", "p", "target")):
        require(
            all(isinstance(fields[k], str) for k in ("s", "p", "target")),
            "invalid semantic triple",
        )
        yield fields["s"], fields["target"], fields["p"]


def definitions(store, kind, rev, trail=()):
    require(kind not in trail, "inheritance cycle")
    rule = store.get(kind, rev)
    require(rule["type"] in ("type", "predicate"), "expected type: " + kind)
    yield rule
    for parent, pin in rule["parents"].items():
        yield from definitions(store, parent, pin, trail + (kind,))


def validate_fields(fields, rule, key, declaration=False):
    required = rule.get("required", [])
    require(
        isinstance(required, list) and all(isinstance(x, str) for x in required),
        "invalid required",
    )
    specs = rule.get("fields", {})
    require(isinstance(specs, dict), "invalid fields")
    for name in [] if declaration else required:
        require(fields.get(name) is not None, f"{key}: missing {name}")
    kinds = {
        "text": str,
        "integer": int,
        "boolean": bool,
        "record": dict,
        "list": list,
        "decimal": None,
    }
    for name, spec in specs.items():
        require(
            isinstance(spec, dict) and isinstance(spec.get("meaning", ""), str),
            "invalid field definition",
        )
        kind = spec.get("type")
        require(kind is None or kind in kinds, "unknown field type")
        if declaration:
            continue
        if spec.get("required"):
            require(fields.get(name) is not None, f"{key}: missing {name}")
        if fields.get(name) is not None and kind:
            if kind == "decimal":
                number(fields[name])
            else:
                require(type(fields[name]) is kinds[kind], f"{key}: invalid {name}")


def audit(store):
    rows = [r for r in store.rows.values() if not r["deleted"]]
    types = {r["id"]: properties(r) for r in rows if r["type"] == "type"}
    predicates = {r["id"]: properties(r) for r in rows if node_type(r) == "predicate"}
    list(
        TopologicalSorter(
            {k: v.get("extends", []) for k, v in types.items()}
        ).static_order()
    )

    def matches(row, expected):
        return any(
            expected in (r["id"], r["name"])
            for r in definitions(store, row["type"], row["type_rev"])
        )

    def endpoint(key, expected, predicate, side, pin=None):
        if expected is not None:
            require(
                matches(store.get(key, pin), expected),
                f"{predicate}: {side} expects {expected}, got {key}",
            )

    def edge(source, target, predicate, pin=None):
        rule = predicates.get(predicate, {})
        endpoint(source, rule.get("domain"), predicate, "domain")
        endpoint(target, rule.get("range"), predicate, "range", pin)

    for row in rows:
        fields = properties(row)
        key = row["id"]
        kind = node_type(row)
        if "_ends" in fields:
            a, b = fields["_ends"]
            rule = predicates.get(kind, {})
            endpoint(a["id"], rule.get("domain"), kind, "domain", a["rev"])
            endpoint(b["id"], rule.get("range"), kind, "range", b["rev"])
        require(kind is None or isinstance(kind, str), "invalid type")
        if row["type"] == "type":
            validate_fields({}, fields, key, True)
        for rule in definitions(store, row["type"], row["type_rev"]):
            validate_fields(fields, properties(rule), key)
        for source, target, predicate in relations(row):
            edge(source, target, predicate)
        if "s" in fields and "p" in fields and "target" not in fields:
            require(
                isinstance(fields["p"], str) and isinstance(fields["s"], str),
                "invalid predicate or subject",
            )
            predicate = fields["p"]
            rule = predicates.get(predicate, {})
            endpoint(fields["s"], rule.get("domain"), predicate, "domain")
            if rule.get("range") == "decimal":
                value = number(fields.get("value"))
                if "min" in rule:
                    require(value >= number(rule["min"]), f"{key}: below minimum")
                if "max" in rule:
                    require(value <= number(rule["max"]), f"{key}: above maximum")
                if "unit" in rule:
                    require(fields.get("unit") == rule["unit"], f"{key}: unit mismatch")
            elif rule.get("range") == "text":
                require(isinstance(fields.get("value"), str), f"{key}: text required")
            elif rule.get("range"):
                raise ValueError(f"{key}: target required")
