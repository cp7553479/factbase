from collections import deque
from copy import copy
from dataclasses import asdict, dataclass, replace

from markdown_it import MarkdownIt

from ..integrations.okf import resolve, resources
from ..records import require, uid
from .fel import REF, Engine, analyze, markdown_body
from .ontology import node_type, properties, relations


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    relation: str
    pin: int = 0
    category: str = "semantic"
    source_pin: int = 0
    id: str = ""
    rev: int = 0
    origin: str = "automatic"
    owner: str = ""


def active(store):
    return [r for r in store.rows.values() if not r["deleted"]]


def edges(store, errors, semantic=None):
    """Every edge of the current view. `semantic` are the edges `ontology.audit`
    read from rows, so they are not parsed again."""
    nodes = active(store)
    paths = {r["path"]: r["id"] for r in nodes if r["path"]}
    results = (
        {Edge(s, t, r, owner=o) for o, s, t, r in semantic} if semantic else set()
    )
    for row in store.rows.values():
        if row["deleted"]:
            continue
        key = row["id"]
        data = row["data"]
        if "_ends" in data:
            a, b = data["_ends"]
            results.add(
                Edge(
                    a["id"],
                    b["id"],
                    row["type"],
                    b["rev"] or 0,
                    data["category"],
                    a["rev"] or 0,
                    key,
                    row["rev"],
                    "explicit",
                    key,
                )
            )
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
        results.add(Edge(key, row["type"], "type", row["type_rev"]))
        for parent, pin in row["parents"].items():
            results.add(Edge(key, parent, "extends", pin))
        if semantic is None:
            for src, dst, rel in relations(row):
                results.add(Edge(src, dst, rel, owner=key))
        for field in ("evidence", "args"):
            for target in data.get(field, []):
                results.add(
                    Edge(
                        key, target, field, data.get("evidence_revs", {}).get(target, 0)
                    )
                )
        for field in ("target", "source", "s"):
            if field in data:
                results.add(
                    Edge(
                        key,
                        data[field],
                        field,
                        data.get("source_rev", 0) if field == "source" else 0,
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
                    target = paths.get(name)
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
    resolved = []
    for e in results:
        if not e.id:
            owner = e.owner or e.source
            e = replace(
                e,
                id="auto:" + owner + ":" + uid(asdict(e)),
                owner=owner,
                rev=store.rows[owner]["rev"],
            )
        resolved.append(e)
    return sorted(resolved)


def automatic(store, key, rev):
    owner, sep, _ = key[5:].rpartition(":")
    require(
        sep
        and not owner.startswith("auto:")
        and not getattr(store, "extracting", False),
        "invalid automatic relation",
    )
    row = store.get(owner, rev)
    view = copy(store)
    view.extracting = True
    if rev is not None:
        view.freeze(row)
    edge = next((e for e in edges(view, []) if e.id == key), None)
    require(edge, "missing: " + key)
    refs = [
        {"id": edge.source, "rev": edge.source_pin or None},
        {"id": edge.target, "rev": edge.pin or None},
    ]
    return row | {
        "id": key,
        "name": key,
        "type": edge.relation,
        "type_rev": 0,
        "path": None,
        "body": None,
        "format": None,
        "meta": {},
        "header": "",
        "sha256": None,
        "value_type": "null",
        "data": {"_ends": refs, "category": edge.category, "owner": owner},
    }


def walk(
    store, key, direction, relation, kind, depth, limit, budget, goal=None, expand=False
):
    require(
        direction in ("in", "out", "both") and min(depth, limit, budget) >= 0,
        "invalid traversal",
    )
    store.get(key)
    errors = []
    all_edges = edges(store, errors)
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
        for edge in neighborhood:
            if edge.relation in ("type", "extends") and not relation:
                continue
            if relation and edge.relation != relation:
                continue
            if edge.source == current and direction != "in":
                other = edge.target
                pin = edge.pin
            elif edge.target == current and direction != "out":
                other = edge.source
                pin = edge.source_pin
            else:
                continue
            try:
                row = view.get(other, pin or None)
            except ValueError as exc:
                errors.append(str(exc))
                continue
            if kind and node_type(row) != kind:
                continue
            source_rev = edge.source_pin or view.get(edge.source)["rev"]
            if (
                edge.source == current
                and edge.source_pin
                and edge.source_pin != view.get(current)["rev"]
            ):
                continue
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
                    (other, trail + [other], historical, edges(historical, errors))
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
