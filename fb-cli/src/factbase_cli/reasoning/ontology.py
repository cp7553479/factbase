"""Optional project vocabulary shared by native documents and structured nodes."""

from graphlib import TopologicalSorter

from ..records import number, require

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


PRODUCED = "extracted"


def properties(row):
    return row["meta"] | row["data"]


def names(value):
    """Whether a value is a list of nonblank names, the only form `aliases` may take."""
    return isinstance(value, list) and all(
        isinstance(name, str) and name.strip() for name in value
    )


def aliases(row):
    """The names a row can also be resolved by; any other stored value declares none."""
    value = properties(row).get("aliases")
    return value if names(value) else []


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


def validate_fields(fields, rule, key, declaration=False, defer=()):
    """Check a row against one type definition. `declaration` checks the
    definition itself; `defer` names fields whose value is not formed yet."""
    required = rule.get("required", [])
    require(
        isinstance(required, list) and all(isinstance(x, str) for x in required),
        "invalid required",
    )
    specs = rule.get("fields", {})
    require(isinstance(specs, dict), "invalid fields")
    for name in [] if declaration else required:
        require(name in defer or fields.get(name) is not None, f"{key}: missing {name}")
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
        if declaration or name in defer:
            continue
        if spec.get("required"):
            require(fields.get(name) is not None, f"{key}: missing {name}")
        if fields.get(name) is not None and kind:
            if kind == "decimal":
                number(fields[name])
            else:
                require(type(fields[name]) is kinds[kind], f"{key}: invalid {name}")


def held(store, row):
    """The definitions a row is held to: its own and its parents' when it is the
    root type, else those of its type at the pinned revision."""
    if row["type"] == row["id"]:
        yield row
        for parent, pin in row["parents"].items():
            yield from definitions(store, parent, pin)
    elif row["type_rev"] is not None:
        yield from definitions(store, row["type"], row["type_rev"])


def hold(store, row, defer=()):
    """Hold a row to type definitions, except the deferred fields."""
    fields = properties(row)
    if row["type"] == "type":
        validate_fields({}, fields, row["id"], True)
    for rule in held(store, row):
        validate_fields(fields, properties(rule), row["id"], defer=defer)


def check(store, row, defer=()):
    """Apply the rules a row settles without another row: the shape of its
    relations and the definitions it is held to."""
    for _ in relations(row):
        pass
    hold(store, row, defer)


def produced(store, row):
    """Hold the field a content handler supplied after the row was planned to the
    definitions of its type; every other field was settled by `check`."""
    fields = properties(row)
    for rule in held(store, row):
        declared = properties(rule)
        names = set(declared.get("required", [])) | set(declared.get("fields", {}))
        validate_fields(fields, declared, row["id"], defer=names - {PRODUCED})


def audit(store, errors=None):
    """Apply the rules rows settle only together: type inheritance, predicate
    endpoints and triple values. Returns the semantic edges it read, as
    `(owner, source, target, predicate)`, for `graph.edges` to reuse. A write
    passes no `errors` and stops at the first violation; the `check` operation
    passes the list it reports, and every violation is recorded in it."""
    rows = [r for r in store.rows.values() if not r["deleted"]]
    types = {r["id"]: properties(r) for r in rows if r["type"] == "type"}
    predicates = {r["id"]: properties(r) for r in rows if node_type(r) == "predicate"}

    def record(exc):
        if errors is None:
            raise exc
        errors.append(str(exc))

    try:
        list(
            TopologicalSorter(
                {k: v.get("extends", []) for k, v in types.items()}
            ).static_order()
        )
    except ValueError as exc:
        record(exc)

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

    semantic = set()
    for row in rows:
        try:
            fields = properties(row)
            key = row["id"]
            kind = node_type(row)
            if "_ends" in fields:
                a, b = fields["_ends"]
                rule = predicates.get(kind, {})
                endpoint(a["id"], rule.get("domain"), kind, "domain", a["rev"])
                endpoint(b["id"], rule.get("range"), kind, "range", b["rev"])
            require(kind is None or isinstance(kind, str), "invalid type")
            for source, target, predicate in relations(row):
                # The edge is read before it is held to its predicate, so a
                # violation never hides the edges a check reports on.
                semantic.add((key, source, target, predicate))
                try:
                    edge(source, target, predicate)
                except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
                    record(exc)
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
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            record(exc)
    return semantic
