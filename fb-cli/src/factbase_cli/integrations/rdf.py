"""Small, loss-reporting Turtle profile; not an RDF engine."""

import json
from decimal import Decimal

from ..reasoning.ontology import semantic_property


def _esc(value):
    return (
        '"'
        + str(value).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
        + '"'
    )


def export(store, namespace="https://factbase.local/id/", include_body=False):
    if not namespace.endswith(("/", "#")):
        namespace += "/"
    triples, losses, subjects = [], [], set()

    def iri(key):
        return "<" + namespace + str(key).replace(" ", "%20") + ">"

    def add(s, p, o):
        triples.append((s, p, o))
        subjects.add(s)

    for row in store.rows.values():
        if row.get("deleted"):
            continue
        key, data = row["id"], row.get("data", {})
        s = iri(key)
        add(s, "a", iri(data.get("kind", data.get("type", "Entity"))))
        add(s, "fb:id", _esc(key))
        add(s, "fb:revision", str(row["rev"]))
        if row.get("body") and not include_body:
            losses.append(
                {"id": key, "field": "body", "reason": "progressive disclosure"}
            )
        elif row.get("body") and include_body:
            add(s, "fb:body", _esc(row["body"]))
        for field, value in data.items():
            if field in {"kind", "type", "relations", "evidence", "evidence_revs"}:
                continue
            if field == "body" and not include_body:
                losses.append(
                    {"id": key, "field": field, "reason": "progressive disclosure"}
                )
                continue
            if isinstance(value, (dict, list)):
                add(
                    s,
                    "fb:" + field,
                    _esc(json.dumps(value, ensure_ascii=False, separators=(",", ":"))),
                )
            elif isinstance(value, (str, int, Decimal, float, bool)):
                add(s, "fb:" + field, _esc(value))
            else:
                losses.append(
                    {"id": key, "field": field, "reason": "unsupported value"}
                )
        for pred, targets in data.get("relations", {}).items():
            for target in targets if isinstance(targets, list) else [targets]:
                target_id = target.get("id") if isinstance(target, dict) else target
                mapped = semantic_property(pred)
                add(s, mapped if "://" in mapped else "fb:" + mapped, iri(target_id))
    lines = [
        "@prefix fb: <" + namespace + "vocab#> .",
        "@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .",
        "",
    ]
    for s, p, o in triples:
        predicate = (
            "<" + p + ">"
            if p.startswith(("http://", "https://"))
            else p
            if p == "a" or p.startswith("fb:")
            else "fb:" + p
        )
        lines.append(f"{s} {predicate} {o} .")
    return {
        "turtle": "\n".join(lines) + "\n",
        "namespace": namespace,
        "losses": losses,
        "triple_count": len(triples),
    }
