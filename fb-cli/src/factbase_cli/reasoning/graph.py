from collections import deque
from copy import copy
from dataclasses import asdict, dataclass

from markdown_it import MarkdownIt

from ..integrations.okf import resolve, resources
from ..persistence.triples import key as term_id
from ..persistence.triples import uri
from ..records import require
from .fel import REF, Engine, analyze, markdown_body
from .ontology import node_type, properties


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    relation: str
    pin: int = 0
    category: str = "semantic"


def active(store):
    return [r for r in store.rows.values() if not r["deleted"]]


def authored(store, subject=None, predicate=None, object=None):
    """Project indexed matches into traversal edges. The graph is current only."""
    for s, p, o in store.graph.triples((uri(subject), uri(predicate), uri(object))):
        yield Edge(term_id(s), term_id(o), term_id(p))


def references(store, row, errors):
    """Derive structural references from a node without adding any triples."""
    key, data = row["id"], row["data"]
    results = set()
    codec = store.app.entries["codec"].get(row["value_type"])
    if store.historical and store.app.versions().get(
        "codec:" + row["value_type"]
    ) != store.versions(row).get("codec:" + row["value_type"]):
        errors.append(
            "historical component unavailable: codec:" + row["value_type"]
        )
        codec = None
    if codec and hasattr(codec.fn, "dependencies"):
        for ref in codec.fn.dependencies(data.get("value")):
            results.add(Edge(key, ref.id, "depends", ref.rev or 0, "dependency"))
    results.add(Edge(key, row["type"], "type", row["type_rev"], "schema"))
    for parent, pin in row["parents"].items():
        results.add(Edge(key, parent, "extends", pin, "schema"))
    for field in ("evidence", "args"):
        for target in data.get(field, []):
            results.add(
                Edge(
                    key, target, field, data.get("evidence_revs", {}).get(target, 0), "reference"
                )
            )
    for field in ("source", "s"):
        if field in data:
            results.add(
                Edge(
                    key,
                    data[field],
                    field,
                    data.get("source_rev", 0) if field == "source" else 0,
                    "reference",
                )
            )
    try:
        body = markdown_body(row) or ""
        named, spans, links = analyze(body)
        if "factbase" in body:
            for token in MarkdownIt().parse(body):
                if token.type == "fence" and token.info.strip() == "factbase":
                    parts = token.content.split()
                    require(len(parts) == 2, "expected VIEW ID in factbase block")
                    results.add(Edge(key, parts[1], "embed", category="dependency"))
        if data.get("kind") == "okf":
            links = [item["href"] for item in data["parsed"].get("links", [])]
        for link in links + resources(row["meta"]):
            if link.startswith("fb:"):
                target = link[3:]
            else:
                name = resolve(row["path"] or "index.md", link)
                if not name:
                    continue
                if (row["path"] or "").startswith("/"):
                    name = "/" + name
                target = store.owner(name)
                if not target:
                    previous = {
                        k
                        for (k,) in store.db.execute(
                            "select distinct id from revisions where path=? and seq<=?",
                            (name, store.cutoff),
                        )
                    }
                    if not previous and not name.endswith(".md"):
                        continue
                    require(
                        len(previous) == 1, "missing or ambiguous link: " + name
                    )
                    target = previous.pop()
            results.add(Edge(key, target, "link", category="reference"))
        for expr in [
            data.get("expression", ""),
            *named.values(),
            *(s[2] for s in spans),
        ]:
            for target, pin, _ in REF.findall(expr):
                try:
                    r = Engine(store).resolve(target, int(pin) if pin else None)
                except ValueError as exc:
                    errors.append(f"{key}: {exc}")
                    continue
                results.add(
                    Edge(key, r["id"], "depends", int(pin or 0), "dependency")
                )
    except ValueError as exc:
        errors.append(f"{key}: {exc}")
    return results


def edges(store, rows, errors):
    """A whole-project projection for the explicit integrity audit."""
    return sorted([*authored(store), *(edge for row in rows for edge in references(store, row, errors))])


def _references(store, errors, relation):
    return sorted(
        e for row in active(store) for e in references(store, row, errors)
        if (e.relation == relation if relation else e.category != "schema")
    )


def _adjacent(store, current, direction, relation, refs):
    if direction != "in":
        yield from authored(store, subject=current, predicate=relation)
    if direction != "out":
        yield from authored(store, predicate=relation, object=current)
    yield from refs


def walk(
    store, key, direction, relation, kind, depth, limit, budget, goal=None, expand=False
):
    require(
        direction in ("in", "out", "both") and min(depth, limit, budget) >= 0,
        "invalid traversal",
    )
    errors = []
    all_edges = _references(store, errors, relation)
    seen = {(key, store.get(key)["rev"])}
    links = []
    nodes = []
    truncated = False
    included = set()
    queue = deque([(key, [key], store, all_edges)])
    path = []
    while queue:
        current, trail, view, neighborhood = queue.popleft()
        if current == goal:
            path = trail
            break
        for edge in _adjacent(view, current, direction, relation, neighborhood):
            if edge.source == current and direction != "in":
                other = edge.target
                pin = edge.pin
            elif edge.target == current and direction != "out":
                other = edge.source
                pin = 0
            else:
                continue
            try:
                row = view.get(other, pin or None)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if kind and node_type(row) != kind:
                continue
            source_rev = view.get(edge.source)["rev"]
            target_rev = edge.pin or view.get(edge.target)["rev"]
            if (
                edge.target == current
                and edge.pin
                and edge.pin != view.get(current)["rev"]
            ):
                continue
            identity = (edge, source_rev, target_rev)
            if identity in included:
                continue
            known = (other, row["rev"]) in seen
            if len(trail) > depth or (not known and len(nodes) >= limit) or budget <= 0:
                truncated = True
                continue
            included.add(identity)
            budget -= 1
            link = dict(asdict(edge), source_rev=source_rev, target_rev=target_rev)
            links.append(link)
            if known:
                continue
            seen.add((other, row["rev"]))
            nodes.append(
                row
                if expand
                else {
                    "id": other,
                    "rev": row["rev"],
                    "kind": node_type(row),
                    "title": properties(row).get("title"),
                    "path": row["path"],
                }
            )
            if pin:
                historical = copy(view)
                historical.freeze(row)
                queue.append(
                    (other, trail + [other], historical, _references(historical, errors, relation))
                )
            else:
                queue.append((other, trail + [other], view, neighborhood))
    return {
        "nodes": nodes,
        "edges": links,
        "truncated": truncated,
        "errors": sorted(set(errors)),
        "path": path,
    }
