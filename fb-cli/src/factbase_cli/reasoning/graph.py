from collections import defaultdict, deque
from copy import copy
from dataclasses import dataclass
from itertools import chain

from markdown_it import MarkdownIt

from ..integrations.okf import resolve, resources
from ..persistence.triples import key as term_id
from ..persistence.triples import uri
from ..records import integer_in, require
from ..store import is_id
from .fel import REF, Engine, analyze, markdown_body
from .ontology import node_type


@dataclass(frozen=True, order=True)
class Edge:
    source: str
    target: str
    relation: str
    pin: int = 0
    category: str = "semantic"

    def triple(self, anchor, revisions=None):
        result = {"subject": self.source, "predicate": self.relation, "object": self.target}
        result["direction"] = "both" if self.source == self.target else "out" if self.source == anchor else "in"
        if revisions:
            result.update(category=self.category, subject_rev=revisions[0], object_rev=revisions[1])
        return result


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
    if store.historical and store.app.versions().get("codec:" + row["value_type"]) != store.versions(row).get("codec:" + row["value_type"]):
        errors.append("historical component unavailable: codec:" + row["value_type"])
        codec = None
    if codec and hasattr(codec.fn, "dependencies"):
        for ref in codec.fn.dependencies(data.get("value")):
            results.add(Edge(key, ref.id, "depends", ref.rev or 0, "dependency"))
    results.add(Edge(key, row["type"], "type", row["type_rev"], "schema"))
    for parent, pin in row["parents"].items():
        results.add(Edge(key, parent, "extends", pin, "schema"))
    for field in ("evidence", "args"):
        for target in data.get(field, []):
            results.add(Edge(key, target, field, data.get("evidence_revs", {}).get(target, 0), "reference"))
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
                    require(len(previous) == 1, "missing or ambiguous link: " + name)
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
                results.add(Edge(key, r["id"], "depends", int(pin or 0), "dependency"))
    except ValueError as exc:
        errors.append(f"{key}: {exc}")
    return results


def edges(store, rows, errors):
    """A whole-project projection for the explicit integrity audit."""
    return sorted([*authored(store), *(edge for row in rows for edge in references(store, row, errors))])


def incident(store, key, direction="both", relation=None):
    """Use the subject and object indexes. A loop appears once, in stored orientation."""
    if direction != "in":
        yield from authored(store, subject=key, predicate=relation)
    if direction != "out":
        for edge in authored(store, predicate=relation, object=key):
            if direction == "in" or edge.source != key:
                yield edge


class Traversal:
    """Resolve graph neighbors and, on demand, derived references in each view."""

    def __init__(self, direction, relation, kind):
        require(direction in ("in", "out", "both"), "invalid direction: use in, out or both")
        require(relation is None or is_id(relation), "expected a Factbase relation ID")
        require(kind is None or is_id(kind), "invalid type")
        self.direction = direction
        self.relation = relation
        self.kind = kind
        self.errors = []
        self.refs = {}

    def derived(self, store, key):
        if self.relation and self.relation not in {"depends", "embed", "link", "type", "extends", "evidence", "args", "s", "source"}:
            return
        if self.direction == "out":
            adjacent = references(store, store.get(key), self.errors)
        else:
            if store.cutoff not in self.refs:
                index = defaultdict(list)
                for row in active(store):
                    for edge in references(store, row, self.errors):
                        index[edge.target].append(edge)
                        if self.direction == "both" and edge.source != edge.target:
                            index[edge.source].append(edge)
                self.refs[store.cutoff] = index
            adjacent = self.refs[store.cutoff][key]
        for edge in sorted(adjacent):
            if self.relation:
                if edge.relation == self.relation:
                    yield edge
            elif edge.category != "schema":
                yield edge

    def matching(self, store, key, *, derived=True):
        edges = incident(store, key, self.direction, self.relation)
        if derived:
            edges = chain(edges, self.derived(store, key))
        rev = store.get(key)["rev"]
        for edge in edges:
            reverse = edge.target == key
            if reverse and edge.pin and edge.pin != rev:
                continue
            row = self.endpoint(store, key, edge) if self.kind else None
            if self.kind and (not row or node_type(row) != self.kind):
                continue
            yield edge, row

    def endpoint(self, store, key, edge):
        try:
            return store.get(edge.source) if edge.target == key else store.get(edge.target, edge.pin or None)
        except ValueError as exc:
            self.errors.append(str(exc))

    def neighbors(self, store, key, edges):
        rev = store.get(key)["rev"]
        for edge, row in edges:
            row = row or self.endpoint(store, key, edge)
            if row:
                yield edge, row, (row["rev"], rev) if edge.target == key else (rev, row["rev"])


def walk(store, key, direction, relation, kind, depth, limit, budget, goal=None):
    """Breadth first traversal. A path result includes only its shortest route."""
    require(integer_in(depth, 1, 32) and integer_in(limit, 1, 1000) and integer_in(budget, 0, 50000), "invalid traversal bounds")
    traversal = Traversal(direction, relation, kind)
    root = key, store.get(key)["rev"]
    seen = {root}
    included = set()
    queue = deque([(key, store, [])])
    nodes = []
    links = []
    truncated = False

    def result(nodes, edges, path):
        return {
            "nodes": nodes,
            "edges": edges,
            "path": path,
            "truncated": truncated,
            "errors": sorted(set(traversal.errors)),
        }

    if key == goal:
        return result([], [], [key])
    while queue:
        current, view, trail = queue.popleft()
        edges = traversal.matching(view, current)
        for edge, row, revisions in traversal.neighbors(view, current, edges):
            identity = edge, revisions
            if identity in included:
                continue
            if len(trail) == depth:
                truncated = True
                break
            point = row["id"], row["rev"]
            if len(links) >= budget or (point not in seen and len(nodes) >= limit):
                truncated = True
                queue.clear()
                break
            included.add(identity)
            link = edge.triple(current, revisions)
            links.append(link)
            if point in seen:
                continue
            seen.add(point)
            target = view
            if edge.pin and edge.target == row["id"]:
                target = copy(view)
                target.freeze(row)
            node = (target, row)
            nodes.append(node)
            steps = trail + [(node, link)]
            if goal == row["id"]:
                return result(
                    [item for item, _ in steps],
                    [step for _, step in steps],
                    [key, *(item["id"] for (_, item), _ in steps)],
                )
            queue.append((row["id"], target, steps))
    return result([], [], []) if goal else result(nodes, links, [])
