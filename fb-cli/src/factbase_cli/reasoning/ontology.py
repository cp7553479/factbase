"""Optional project vocabulary shared by native documents and structured nodes."""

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
    return fields.get("type", fields.get("kind", row.get("type", "entity")))


def definitions(store, kind, rev, trail=()):
    require(kind not in trail, "inheritance cycle")
    rule = store.get(kind, rev)
    require(rule["type"] == "type", "expected type: " + kind)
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
    """Validate one node and its declared type before any extension runs."""
    fields = properties(row)
    require(
        not {"relations", "_ends", "_fields"}.intersection(fields) and not {"s", "p", "target"} <= fields.keys(),
        "inline relations are not supported; use add",
    )
    hold(store, row, defer)
    if "s" in fields and "p" in fields:
        require(isinstance(fields["p"], str) and isinstance(fields["s"], str), "invalid predicate or subject")


def produced(store, row):
    """Hold the field a content handler supplied after the row was planned to the
    definitions of its type; every other field was settled by `check`."""
    fields = properties(row)
    for rule in held(store, row):
        declared = properties(rule)
        names = set(declared.get("required", [])) | set(declared.get("fields", {}))
        validate_fields(fields, declared, row["id"], defer=names - {PRODUCED})


def predicate(rule):
    return properties(rule) if rule and not rule["deleted"] and rule["type"] == "predicate" else {}


def endpoint(store, key, expected, predicate, side, *, errors=None):
    """One pinned type chain must satisfy every distinct endpoint constraint."""
    row = store.get(key)
    missing = dict.fromkeys(kind for kind in expected if kind is not None)
    if not missing:
        return
    for rule in held(store, row):
        missing.pop(rule["id"], None)
        if not missing:
            return
    for kind in missing:
        message = f"{predicate}: {side} expects {kind}, got {key}"
        if errors is None:
            raise ValueError(message)
        errors.append(message)


def scalar(store, key, fields):
    """Apply the subject and predicate that are visible together at commit."""
    if "s" not in fields or "p" not in fields:
        return
    subject, name = fields["s"], fields["p"]
    rule = predicate(store.rows.get(name))
    if rule.get("domain"):
        endpoint(store, subject, (rule["domain"],), name, "domain")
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
        raise ValueError(f"{key}: use add for a predicate with entity range")
