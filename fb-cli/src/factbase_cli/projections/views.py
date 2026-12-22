"""Snapshot results, projections and presentation. Renderers never query the store."""

from dataclasses import asdict, dataclass, replace

from markdown_it import MarkdownIt

from ..entity import Entity, Relation
from ..provenance import locate
from ..reasoning.fel import Engine, markdown_body
from ..reasoning.graph import walk
from ..records import dump, require


def public(entity):
    content = {k: v for k, v in asdict(entity.content).items() if v is not None}
    return {
        "id": entity.id,
        "rev": entity.rev,
        "content_hash": entity.content_hash,
        "name": entity.name,
        "type": entity.type,
        "content": content,
        **(
            {"evidence": [asdict(ref) for ref in entity.evidence]}
            if entity.evidence
            else {}
        ),
        **(
            {
                k: getattr(entity, k)
                for k in ("category", "valid_from", "valid_to", "origin")
            }
            | {"source": asdict(entity.source), "target": asdict(entity.target)}
            if isinstance(entity, Relation)
            else {}
        ),
    }


@dataclass
class KnowledgeResult:
    entity: Entity | Relation
    relations: list
    entities: list[Entity | Relation]
    provenance: dict
    context: dict
    diagnostics: dict

    def to_dict(self):
        return {
            "entity": public(self.entity),
            "relations": self.relations,
            "entities": [public(e) for e in self.entities],
            "provenance": self.provenance,
            "context": self.context,
            "diagnostics": self.diagnostics,
        }


@dataclass
class Projection:
    name: str
    rows: list[dict]
    context: dict
    diagnostics: dict

    def to_dict(self):
        return asdict(self)


def summary(entity):
    value = entity.content.value
    row = {
        "name": entity.name,
        "type": entity.type,
        "id": entity.id,
        "rev": entity.rev,
        "content_hash": entity.content_hash,
    }
    if isinstance(entity, Relation):
        row.update(source=asdict(entity.source), target=asdict(entity.target))
    if isinstance(value, dict) and "value" in value:
        row.update(
            {
                k: value[k]
                for k in ("value", "unit", "period", "dimensions", "q")
                if k in value
            }
        )
        extra = {
            k: value[k]
            for k in value
            if k not in ("value", "unit", "period", "dimensions", "q")
        }
        if extra:
            row["details"] = extra
    elif isinstance(value, dict) and any(
        key in value
        for key in (
            "conclusion",
            "business_model",
            "competitive_advantage",
            "market",
            "capital_compute",
            "governance_safety_regulation",
            "risks",
            "valuation_clues",
        )
    ):
        # Keep structured research conclusions visible in generic views,
        # including explicit unavailable/not_applicable states.
        row["details"] = value
    elif isinstance(value, dict) and "text" in value:
        row["value"] = value["text"]
    else:
        row["value"] = (
            value
            if value is not None
            else entity.content.expression or entity.content.path
        )
    return row


def revision_summary(row):
    return public(Entity.from_row(row)) | {
        key: row.get(key) for key in ("at", "actor", "reason", "deleted")
    }


def describe(row):
    value = row.get("value")
    text = value if isinstance(value, str) else dump(value)
    context = " · ".join(
        str(row[k]) for k in ("unit", "period", "dimensions", "q") if row.get(k)
    )
    if "source" in row and "target" in row:
        text = f"{row['source']['id']} → {row['target']['id']} · {text}"
    return f"{row['name']} · {row['type']} [{row['id']}#{row['rev']}]\n{text} {context}".rstrip()


class Renderer:
    def render(self, projection, format="text"):
        rows = projection.rows
        lines = []
        if projection.name == "overview" and rows:
            lines.append(describe(rows[0]))
            lines.extend(dump(row) for row in rows[1:])
        elif rows:
            keys = list(dict.fromkeys(k for row in rows for k in row))
            separator = " | " if format == "markdown" else "\t"
            lines.append(separator.join(keys))
            if format == "markdown":
                lines.append(separator.join("---" for _ in keys))
            for row in rows:
                values = [row.get(k, "") for k in keys]
                cells = [v if isinstance(v, str) else dump(v) for v in values]
                lines.append(
                    separator.join(
                        v.replace("\n", "<br>").replace("|", r"\|")
                        if format == "markdown"
                        else v.replace("\n", " ")
                        for v in cells
                    )
                )
        if projection.diagnostics.get("truncated"):
            lines.append("… truncated")
        lines.extend(projection.diagnostics.get("missing", []))
        return "\n".join(lines) or "∅"


def project(store, result, view, format):
    entity = result.entity
    versions = store.versions(store.get(entity.id, entity.rev))
    app = store.app
    custom = app.resolve("view", view, versions)
    context = dict(result.context)
    context["components"] = dict(context["components"])
    key = "view:" + view
    context["components"][key] = app.versions().get(key, "core:1")
    first = summary(entity)
    if "value" in context:
        first.update(
            {
                k: context[k]
                for k in ("value", "unit", "period", "dimensions")
                if k in context
            }
        )
    if "rendered" in context:
        first["value"] = context["rendered"]
    if custom:
        rows = custom.fn(result)
    elif view == "overview":
        rows = [first, *(summary(e) for e in result.entities)]
        if "trace" in result.provenance:
            rows.append(result.provenance)
        if "storage" in result.diagnostics:
            rows.append(result.diagnostics["storage"])
    elif view == "table":
        rows = [first, *(summary(e) for e in result.entities)]
    elif view == "timeline":
        rows = [
            {
                "rev": r["rev"],
                "at": r["at"],
                "actor": r["actor"],
                "reason": r.get("reason"),
                "deleted": r["deleted"],
                "value": summary(Entity.from_row(r))["value"],
            }
            for r in store.history(entity.id)
            if r["seq"] <= store.cutoff
        ]
    elif view == "dependencies":
        rows = result.relations
    elif view == "evidence":
        rows = result.provenance["citations"]
    else:
        raise ValueError("unknown view: " + view)
    require(
        isinstance(rows, list) and all(isinstance(r, dict) for r in rows),
        "view must return list[dict]",
    )
    projection = Projection(view, rows, context, result.diagnostics)
    if format == "json":
        return projection
    renderer = app.resolve("renderer", format, versions)
    require(renderer or format in ("text", "markdown"), "unknown format: " + format)
    output = (
        renderer.fn(projection) if renderer else Renderer().render(projection, format)
    )
    require(isinstance(output, str), "renderer must return text")
    return output


def embed(store, body, stack, components):
    lines = body.splitlines(keepends=True)
    for token in reversed(MarkdownIt().parse(body)):
        if token.type != "fence" or token.info.strip() != "factbase" or not token.map:
            continue
        args = token.content.split()
        require(len(args) == 2, "expected VIEW ID in factbase block")
        view, key = args
        start, end = token.map
        lines[start:end] = [
            knowledge(
                store,
                key,
                view=view,
                format="markdown",
                stack=stack,
                parent_components=components,
            )
            + "\n"
        ]
    return "".join(lines)


def knowledge(
    store,
    id,
    *,
    rev=None,
    raw=False,
    trace=False,
    direction="both",
    relation=None,
    kind=None,
    depth=1,
    limit=20,
    budget=100,
    expand=False,
    diagnostics=False,
    view=None,
    format="json",
    stack=(),
    parent_components=None,
    deleted=False,
    tolerant=True,
):
    row = store.get(id, rev, deleted=deleted)
    require(id not in stack and len(stack) < 10, "embedded view cycle or depth limit")
    if rev:
        store.freeze(row)
    entity = Entity.from_row(row)
    data = row["data"]
    details = trace or view == "evidence"
    expand = (
        expand
        or view in ("table", "dependencies")
        or bool(relation or kind)
        or (direction, depth, limit, budget) != ("both", 1, 20, 100)
    )
    related = (
        walk(store, id, direction, relation, kind, depth, limit, budget, expand=True)
        if expand
        else {"nodes": [], "edges": [], "truncated": False, "errors": []}
    )
    context = {
        "snapshot": max(store.cutoff, row["seq"]),
        "components": {},
        **{k: row.get(k) for k in ("at", "actor", "reason", "deleted")},
    }
    diagnostics_data = {"truncated": related["truncated"], "missing": related["errors"]}
    if diagnostics:
        diagnostics_data["storage"] = row
    if "extracted" in data:
        context["extracted"] = data["extracted"]
    origin = (
        "original"
        if row["path"] or "text" in data
        else "inferred"
        if row["type"] == "inference"
        else "recorded"
    )
    engine = Engine(store)
    if not raw:
        if row["path"] and row["body"] is None:
            store.resource(row)
        if "expression" in data:
            quantity = engine.field(row, "value", ())
            context.update(
                value=quantity.show(),
                unit=quantity.unit,
                period=quantity.period,
                dimensions=quantity.dimensions,
            )
            origin = "calculated"
        if markdown_body(row) is not None:
            rendered = engine.render(row, tolerant=tolerant)
            body = embed(store, rendered["body"], stack + (id,), engine.components)
            if body != markdown_body(row):
                origin = "calculated"
            entity = replace(entity, content=replace(entity.content, value=body))
            context["values"] = rendered["values"]
            if rendered["diagnostics"]:
                diagnostics_data["formulas"] = rendered["diagnostics"]
        codec = store.app.resolve("codec", row["value_type"], store.versions(row))
        if codec:
            component = "codec:" + row["value_type"]
            engine.components[component] = store.app.versions()[component]
            native = codec.fn.decode(entity.content.value)
            if hasattr(codec.fn, "render"):
                context["rendered"] = codec.fn.render(native)
            if hasattr(codec.fn, "compute"):
                from ..entity import portable

                context["value"] = portable(codec.fn.compute(native))
                origin = "calculated"
        context["components"] = engine.components
    provenance = {"origin": origin}
    if details:
        citations = {
            (c["id"], c["rev"]): c for t in engine.trace for c in t["citations"]
        }
        for key in data.get("evidence", []):
            proof = store.get(key, data.get("evidence_revs", {}).get(key))
            citations[key, proof["rev"]] = dict(
                id=key, rev=proof["rev"], **locate(store, proof["data"])
            )
        if data.get("kind") == "evidence":
            citations[id, row["rev"]] = dict(
                id=id, rev=row["rev"], **locate(store, data)
            )
        provenance.update(trace=engine.trace, citations=list(citations.values()))
    if raw and row["path"]:
        provenance.update(header=row["header"], meta=row["meta"])
    result = KnowledgeResult(
        entity,
        related["edges"],
        [Entity.from_row(r) for r in related["nodes"]],
        provenance,
        context,
        diagnostics_data,
    )
    if parent_components is not None:
        parent_components.update(context["components"])
        for key in ("view:" + (view or "overview"), "renderer:" + format):
            parent_components[key] = store.app.versions().get(key, "core:1")
    if view or format != "json":
        return project(store, result, view or "overview", format)
    return result
