"""On-demand reads for the ontology browser of this project."""

SCAN_ROWS = 1000


def _node(hit):
    """A hit without its background edges; edges are paged by `Reader.neighbors`."""
    return {key: value for key, value in hit.items() if key != "edges"}


def _inside(node, scope):
    """Whether a node lies in the canvas scope; every node does without a root type."""
    return scope is None or node is not None and node["type"] in scope


def _descendants(root, types):
    """The IDs of `root` and every type extending it, directly or not, among the type definitions `types`."""
    children = {}
    for node in types:
        for parent in node["properties"].get("extends", []):
            children.setdefault(parent, []).append(node["id"])
    inside, pending = {root}, [root]
    while pending:
        for child in children.get(pending.pop(), []):
            if child not in inside:
                inside.add(child)
                pending.append(child)
    return inside


class Reader:
    """Read one library through the SDK on every call and keep nothing between calls.

    A root type bounds the canvas scope to that type and the types extending it.
    `types`, the automatic center, `neighbors` and `find` stay in the scope unless called with `scope=False`;
    `detail`, `references` and `relation_evidence` always read the whole library.
    """

    def __init__(self, kb, root_type=None, focus=None):
        self.kb = kb
        self.root_type = root_type
        self.focus = focus

    def types(self, *, scope=True):
        """Return `{types, predicates}`: every definition as a node whose `properties` carry `extends`, `fields` and `required`, or `domain` and `range`, exactly as declared; with a root type, `scope` keeps the types of the canvas scope."""
        definitions = self._types()
        inside = _descendants(self.root_type, definitions) if scope and self.root_type else None
        return {"types": [node for node in definitions if inside is None or node["id"] in inside], "predicates": list(self._hits(type="predicate"))}

    def center(self, id=None):
        """Return the selected node, else the configured focus, else the most connected node among the first `SCAN_ROWS` edges of the canvas scope; None without such a node."""
        if id:
            return self._lookup(id)
        inside = self._scope()
        if self.focus:
            node = self._lookup(self.focus)
            if node is not None and _inside(node, inside):
                return node
        page = self.kb.triples(limit=SCAN_ROWS, edge_limit=1)
        links = {}
        for edge in page["items"]:
            ends = [page["nodes"].get(end) for end in {edge["subject"], edge["object"]}]
            if all(_inside(node, inside) for node in ends):
                for node in ends:
                    if node:
                        links[node["id"]] = links.get(node["id"], 0) + 1
        return _node(page["nodes"][max(links, key=links.get)]) if links else None

    def neighbors(self, id, direction="out", *, scope=True, offset=0, limit=50):
        """Return one page `{id, direction, items, nodes, offset, limit, truncated, next_offset, missing}` of the authored edges leaving or entering a node.

        `offset` and `next_offset` count the library's edge rows for this node and direction, so a page can be short, even empty, while `next_offset` continues. A self-loop is returned as an outgoing edge only.
        """
        if direction not in ("out", "in"):
            raise ValueError("expected out or in")
        side, other = ("subject", "object") if direction == "out" else ("object", "subject")
        inside = self._scope() if scope else None

        def select(edge, page):
            node = page["nodes"].get(edge[other])
            return (edge, node) if _inside(node, inside) and not (direction == "in" and edge[other] == id) else None

        kept, next_offset, _, _ = self._scan(lambda at, size: self.kb.triples(**{side: id}, offset=at, limit=size, edge_limit=1), select, offset, limit)
        return {
            "id": id,
            "direction": direction,
            "items": [edge for edge, _ in kept],
            "nodes": {edge[other]: _node(node) for edge, node in kept if node},
            "offset": offset,
            "limit": limit,
            "truncated": next_offset is not None,
            "next_offset": next_offset,
            "missing": [edge[other] for edge, node in kept if node is None],
        }

    def find(self, phrase="", *, type=None, scope=True, offset=0, limit=50):
        """Return one page of the nodes matching `phrase`, or of the members of `type` without a phrase.

        With a root type, `scope` keeps the nodes of the canvas scope and a type outside it has no members.
        A search without a type then pages through the library's own results, so a page can be short while `next_offset` continues;
        `total` counts the scope only when a page reads the source from its first row to its end.
        """
        inside = self._scope() if scope else None
        if inside is None or type in inside:
            page = self.kb.find(phrase, type=type, offset=offset, limit=limit, edge_limit=1)
            return page | {"items": [_node(hit) for hit in page["items"]]}
        if type is not None:
            return self.kb.find("", type=type, limit=1, edge_limit=1) | {"items": [], "offset": offset, "limit": limit, "total": 0, "truncated": False, "next_offset": None}
        hits, next_offset, total, page = self._scan(lambda at, size: self.kb.find(phrase, offset=at, limit=size, edge_limit=1), lambda hit, page: hit if _inside(hit, inside) else None, offset, limit)
        return page | {"items": [_node(hit) for hit in hits], "offset": offset, "limit": limit, "total": total if offset == 0 else None, "truncated": next_offset is not None, "next_offset": next_offset}

    def detail(self, id, rev=None):
        """Return `{entity, provenance, context}` from the stored content with traced citations; edges come from `neighbors`, and `rev` reads that revision without any live edge."""
        result = self.kb.read(id, rev=rev, raw=True, trace=True, direction="out", budget=0).to_dict()
        entity = result["entity"] | {"ref": f"@{result['entity']['id']}#{result['entity']['rev']}"}
        return {key: result[key] for key in ("entity", "provenance", "context")} | {"entity": entity}

    def references(self, id, direction="out", *, offset=0, limit=20):
        """Return one page of the body references of a node; mentions are no authored edges."""
        return self.kb.references(id, direction=direction, offset=offset, limit=limit)

    def relation_evidence(self, subject, predicate, object, *, offset=0, limit=20):
        """Return one page of the relation evidence records of an authored edge, each with the citations of its own evidence; an empty page states that none is recorded."""
        page = self.kb.find("", type="relation_evidence", where={"subject": subject, "predicate": predicate, "object": object}, offset=offset, limit=limit, edge_limit=1)
        return page | {"items": [_node(hit) | {"citations": self.detail(hit["id"])["provenance"]["citations"]} for hit in page["items"]]}

    def _types(self):
        return list(self._hits(type="type"))

    def _hits(self, **query):
        """Yield the nodes found by `query`, across every page."""
        offset = 0
        while True:
            page = self.kb.find("", offset=offset, limit=1000, edge_limit=1, **query)
            for node in map(_node, page["items"]):
                node.setdefault("properties", {})
                yield node
            if page["next_offset"] is None:
                return
            offset = page["next_offset"]

    def _lookup(self, id):
        """The current node with this ID, or None."""
        hits = self.kb.find("", where={"id": id}, limit=1, edge_limit=1)["items"]
        return _node(hits[0]) if hits else None

    def _scope(self):
        """The canvas scope, or None without a root type."""
        return _descendants(self.root_type, self._types()) if self.root_type else None

    def _scan(self, fetch, select, offset, limit):
        """Collect the values for which `select(item, page)` is not None from the pages of `fetch(offset, limit)`.

        Read at most `SCAN_ROWS` rows in all: `limit + 1` rows first, then the larger of twice the last page and what the share of values met so far asks for,
        or the rest once no value was met. Return the first `limit` values, the source position to continue from or None at the end of the source,
        the number of values read when the source ended or None before it, and the last page.
        """
        if not (type(limit) is int and 1 <= limit <= 1000 and type(offset) is int and offset >= 0):
            raise ValueError("invalid pagination")
        found, rows, width, cursor = [], 0, limit + 1, offset
        while len(found) <= limit and rows < SCAN_ROWS:
            page = fetch(cursor, min(width, SCAN_ROWS - rows))
            found += [(page["offset"] + index, value) for index, item in enumerate(page["items"]) if (value := select(item, page)) is not None]
            if page["next_offset"] is None:
                return [value for _, value in found[:limit]], found[limit][0] if len(found) > limit else None, len(found), page
            rows, cursor = rows + len(page["items"]), page["next_offset"]
            width = max(width * 2, (limit + 1) * rows // len(found) - rows + 1 if found else SCAN_ROWS)
        return [value for _, value in found[:limit]], found[limit][0] if len(found) > limit else cursor, None, page
