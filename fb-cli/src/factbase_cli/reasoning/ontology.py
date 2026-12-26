"""Optional project vocabulary shared by native documents and structured nodes."""

from ..records import is_id, number, require
from ..vocabulary import PROPERTIES

PRODUCED = "extracted"


def properties(row):
    return row["meta"] | row["data"]


def is_implicit_type(data):
    return "value_type" not in data and data.get("implicit") is True and data.get("rdf:type") == "owl:Class"


def names(value):
    """Whether a value is a list of nonblank names, the only form `aliases` may take."""
    return isinstance(value, list) and all(isinstance(name, str) and name.strip() for name in value)


def aliases(row):
    """The names a row can also be resolved by; any other stored value declares none."""
    value = properties(row).get("aliases")
    return value if names(value) else []


def definitions(store, kind, rev, trail=(), seen=None):
    require(kind not in trail, "inheritance cycle")
    if seen is None:
        seen = set()
    if (kind, rev) in seen:
        return
    seen.add((kind, rev))
    rule = store.get(kind, rev)
    require(rule["rdf:type"] == "owl:Class", "expected type: " + kind)
    yield rule
    for parent, pin in rule["parents"].items():
        yield from definitions(store, parent, pin, trail + (kind,), seen)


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
    if row["rdf:type"] == row["id"]:
        yield row
        for parent, pin in row["parents"].items():
            yield from definitions(store, parent, pin)
    elif row["type_rev"] is not None:
        yield from definitions(store, row["rdf:type"], row["type_rev"])


def hold(store, row, defer=()):
    """Hold a row to type definitions, except the deferred fields."""
    fields = properties(row)
    if row["rdf:type"] == "owl:Class":
        validate_fields({}, fields, row["id"], True)
    for rule in held(store, row):
        validate_fields(fields, properties(rule), row["id"], defer=defer)


def check(store, row, defer=()):
    """Validate one node and its declared type before any extension runs."""
    fields = properties(row)
    require(
        not {"relations", "_ends", "_fields"}.intersection(fields),
        "inline relations are not supported; use add",
    )
    hold(store, row, defer)
    if row["rdf:type"] in PROPERTIES:
        parents = fields.get("rdfs:subPropertyOf", [])
        require(isinstance(parents, list) and all(map(is_id, parents)), "invalid rdfs:subPropertyOf")
        for attr in ("rdfs:domain", "rdfs:range"):
            require(attr not in fields or is_id(fields[attr]), "invalid " + attr)


def produced(store, row):
    """Hold the field a content handler supplied after the row was planned to the
    definitions of its type; every other field was settled by `check`."""
    fields = properties(row)
    for rule in held(store, row):
        declared = properties(rule)
        names = set(declared.get("required", [])) | set(declared.get("fields", {}))
        validate_fields(fields, declared, row["id"], defer=names - {PRODUCED})
