"""On-demand reads for the ontology browser of this project."""

import re
from functools import partial
from itertools import chain
from urllib.parse import quote

from factbase_cli.integrations.okf import CITE
from factbase_cli.records import ID

SCAN_ROWS = 1000
ESCAPE = "files/"
RESERVED = ("api/", "static/", ESCAPE)
CONTROL = re.compile(r"[\x00-\x1f\x7f]")
REF = re.compile(r"(?:factbase://|@)?([^#]+)#(\d+)")


def address(id, path=None):
    """The page address of a node, relative to the mount: `@` and its ID, or its project path behind `files/` when it starts with a reserved prefix."""
    if not path:
        return "@" + quote(id, safe=":")
    return (ESCAPE if path.startswith(RESERVED) else "") + quote(path, safe="/")


def local(key):
    """Whether a page address can name a project path: no empty, `.` or `..` segment, no backslash or control character."""
    return 0 < len(key) <= 1024 and "\\" not in key and not CONTROL.search(key) and all(part not in ("", ".", "..") for part in key.split("/"))


def _node(hit):
    """A hit without its background edges, at its page address; edges are paged by `Reader.neighbors`."""
    return {key: value for key, value in hit.items() if key != "edges"} | {"href": address(hit["id"], hit.get("url"))}


def _sources(value):
    """Yield the ID of every source that a `source_ref`, or a `source` beside its `source_rev`, names inside `value`."""
    if isinstance(value, dict):
        if value.get("source_rev") and isinstance(value.get("source"), str):
            yield value["source"]
        source_ref = value.get("source_ref")
        if isinstance(source_ref, str) and (ref := REF.fullmatch(source_ref)):
            yield ref[1]
        value = list(value.values())
    for item in value if isinstance(value, list) else ():
        yield from _sources(item)


def _fields(result):
    """The stored fields of a read node: the value of a record, else its header without identity."""
    content = result["entity"]["content"]
    if content["value_type"] == "record":
        return content["value"]
    return {key: value for key, value in result["provenance"].get("meta", {}).items() if key not in ("id", "rdfs:label", "rdf:type")}


def _inside(node, scope):
    """Whether a node lies in the canvas scope; every node does without a root type."""
    return scope is None or node is not None and node["rdf:type"] in scope


def _descendants(root, types):
    """The IDs of `root` and every type extending it, directly or not, among the type definitions `types`."""
    children = {}
    for node in types:
        for parent in node["properties"].get("rdfs:subClassOf", []):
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
    `detail`, `cite`, `addresses` and `relation_evidence` always read the whole library.
    """

    def __init__(self, kb, root_type=None, focus=None):
        self.kb = kb
        self.root_type = root_type
        self.focus = focus

    def types(self, *, scope=True):
        """List the classes in scope and the declared OWL properties."""
        definitions = self._types()
        inside = _descendants(self.root_type, definitions) if scope and self.root_type else None
        return {
            "types": [node for node in definitions if inside is None or node["id"] in inside],
            "predicates": [item for kind in ("owl:ObjectProperty", "owl:DatatypeProperty", "owl:AnnotationProperty") for item in self._hits(rdf_type=kind)],
        }

    def center(self, id=None):
        """Return the selected node, else the configured focus, else the most connected node among the edges of the canvas scope; None without such a node."""
        if id:
            return self._lookup(id)
        inside = self._scope()
        if self.focus:
            node = self._lookup(self.focus)
            if node is not None and _inside(node, inside):
                return node
        links, nodes = {}, {}
        for page in self._pages(self.kb.triples, edge_limit=1):
            nodes |= page["nodes"]
            for edge in page["items"]:
                ends = [nodes.get(end) for end in {edge["subject"], edge["object"]}]
                if all(_inside(node, inside) for node in ends):
                    for node in ends:
                        if node:
                            links[node["id"]] = links.get(node["id"], 0) + 1
        return _node(nodes[max(links, key=links.get)]) if links else None

    def locate(self, key):
        """The current node at a page address, or None; only registered nodes resolve, never files on disk."""
        if key.startswith("@"):
            id = key[1:]
            return self._lookup(id) if re.fullmatch(ID, id) else None
        if not local(key):
            return None
        hits = self.kb.find("", path=key[len(ESCAPE):] if key.startswith(ESCAPE) else key, limit=1, edge_limit=1)["items"]
        return _node(hits[0]) if hits else None

    def neighbors(self, id, direction="out", *, scope=True, offset=0, limit=50):
        """Return one page `{id, node, direction, items, nodes, offset, limit, truncated, next_offset, missing}` of the authored edges leaving or entering a node.

        `node` is the node itself, `nodes` the nodes at the other ends of the page's edges. A node without a current revision is missing.
        `offset` and `next_offset` count the library's edge rows for this node and direction, so a page can be short, even empty, while `next_offset` continues. A self-loop is returned as an outgoing edge only.
        """
        side, other = ("subject", "object") if direction == "out" else ("object", "subject")
        inside = self._scope() if scope else None
        node = self._lookup(id)
        if node is None:
            raise ValueError("missing: " + id)

        def select(edge, page):
            node = page["nodes"].get(edge[other])
            return (edge, node) if _inside(node, inside) and not (direction == "in" and edge[other] == id) else None

        kept, next_offset, _, _ = self._scan(lambda at, size: self.kb.triples(**{side: id}, offset=at, limit=size, edge_limit=1), select, offset, limit)
        return {
            "id": id,
            "node": node,
            "direction": direction,
            "items": [edge for edge, _ in kept],
            "nodes": {edge[other]: _node(node) for edge, node in kept if node},
            "offset": offset,
            "limit": limit,
            "truncated": next_offset is not None,
            "next_offset": next_offset,
            "missing": [edge[other] for edge, node in kept if node is None],
        }

    def find(self, phrase="", *, rdf_type=None, scope=True, offset=0, limit=50):
        """Return one page of the nodes matching `phrase`, or of the members of `type` without a phrase.

        With a root type, `scope` keeps the nodes of the canvas scope and a type outside it has no members.
        A search without a type then pages through the library's own results, so a page can be short while `next_offset` continues;
        `total` counts the scope only when a page reads the source from its first row to its end.
        """
        inside = self._scope() if scope else None
        if inside is None or rdf_type in inside:
            page = self.kb.find(phrase, rdf_type=rdf_type, offset=offset, limit=limit, edge_limit=1)
            return page | {"items": [_node(hit) for hit in page["items"]]}
        if rdf_type is not None:
            return self.kb.find("", rdf_type=rdf_type, limit=1, edge_limit=1) | {"items": [], "offset": offset, "limit": limit, "total": 0, "truncated": False, "next_offset": None}
        hits, next_offset, total, page = self._scan(lambda at, size: self.kb.find(phrase, offset=at, limit=size, edge_limit=1), lambda hit, page: hit if _inside(hit, inside) else None, offset, limit)
        return page | {"items": [_node(hit) for hit in hits], "offset": offset, "limit": limit, "total": total if offset == 0 else None, "truncated": next_offset is not None, "next_offset": next_offset}

    def detail(self, id, rev=None):
        """Return `{entity, provenance, properties, context, references, links}` from the stored content; `rev` reads that revision.

        `dcterms:references` holds one card per whole-node reference: the reference, the stored fields of the record it names and the references of that record.
        `links` holds the page address of every card and record that a card names, of every source that the content names and of every `[[cite:ID]]` of a Markdown body. Edges come from `neighbors`.
        """
        result = self.kb.read(id, rev=rev, raw=True).to_dict()
        body = result["entity"]["content"].get("value")
        references = [self._card(reference) for reference in self._references(id, rev)]
        ids = {source["id"] for card in references for source in (card, *card["dcterms:references"])} | set(_sources(result)) | set(CITE.findall(body) if isinstance(body, str) else [])
        return {key: result[key] for key in ("entity", "context")} | {
            "entity": result["entity"] | {"ref": f"@{result['entity']['id']}#{result['entity']['rev']}"},
            "provenance": result["provenance"],
            "properties": _fields(result),
            "dcterms:references": references,
            "links": self.addresses(ids),
        }

    def cite(self, id, direction="out", *, offset=0, limit=20):
        """Return one page of the `[[cite:ID]]` targets in the Markdown body of a node, or of the bodies naming it, each at a page address; mentions are no authored edges."""
        page = self.kb.cite(id, direction=direction, offset=offset, limit=limit)
        links = self.addresses(item["id"] for item in page["items"])
        return page | {"items": [item | {"href": links[item["id"]]} for item in page["items"]]}

    def addresses(self, ids):
        """The page addresses, by ID, of the current nodes with these IDs; an ID without one keeps the `@` address that names it."""
        return {id: node["href"] if (node := self._lookup(id)) else address(id) for id in ids}

    def sources(self, *values):
        """The page addresses, by ID, of the sources that `values` name."""
        return self.addresses(set(chain.from_iterable(map(_sources, values))))

    def relation_evidence(self, subject, predicate, object, *, offset=0, limit=20):
        """Return one page of the relation evidence records of an authored edge, each with its references and the addresses they name; an empty page states that none is recorded."""
        page = self.kb.find("", rdf_type="relation_evidence", where={"subject": subject, "predicate": predicate, "object": object}, offset=offset, limit=limit, edge_limit=1)
        records = [(hit, self.detail(hit["id"])) for hit in page["items"]]
        return page | {"items": [_node(hit) | {"dcterms:references": detail["dcterms:references"], "links": detail["links"]} for hit, detail in records]}

    def _types(self):
        return list(self._hits(rdf_type="owl:Class"))

    def _pages(self, fetch, **query):
        """Yield every page of `fetch`, asked for at most `SCAN_ROWS` rows at a time."""
        offset = 0
        while True:
            page = fetch(offset=offset, limit=SCAN_ROWS, **query)
            yield page
            if page["next_offset"] is None:
                return
            offset = page["next_offset"]

    def _hits(self, **query):
        """Yield the nodes found by `query`, across every page."""
        for page in self._pages(self.kb.find, edge_limit=1, **query):
            for node in map(_node, page["items"]):
                node.setdefault("properties", {})
                yield node

    def _references(self, id, rev=None):
        """Yield the whole-node references of the node at `rev`, across every page; `call` is the entry point that a `Factbase` shares with the transaction of a live read."""
        yield from chain.from_iterable(page["items"] for page in self._pages(partial(self.kb.call, "references"), id=id, rev=rev))

    def _card(self, reference):
        """A whole-node reference with the stored fields of the record it names and with the references of that record, each read at the revision the reference names; a missing target stays as listed."""
        if reference["rdfs:label"] is None:
            return reference | {"properties": {}, "dcterms:references": []}
        result = self.kb.read(reference["id"], rev=reference["rev"], raw=True).to_dict()
        return reference | {"properties": _fields(result), "dcterms:references": list(self._references(reference["id"], reference["rev"]))}

    def _lookup(self, id):
        """The current node with this ID, or None; `call` is the entry point that a `Factbase` shares with the transaction of a live read."""
        hits = self.kb.call("find", phrase="", where={"id": id}, limit=1, edge_limit=1)["items"]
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
        found, rows, width, cursor = [], 0, limit + 1, offset
        while len(found) <= limit and rows < SCAN_ROWS:
            page = fetch(cursor, min(width, SCAN_ROWS - rows))
            found += [(page["offset"] + index, value) for index, item in enumerate(page["items"]) if (value := select(item, page)) is not None]
            if page["next_offset"] is None:
                return [value for _, value in found[:limit]], found[limit][0] if len(found) > limit else None, len(found), page
            rows, cursor = rows + len(page["items"]), page["next_offset"]
            width = max(width * 2, (limit + 1) * rows // len(found) - rows + 1 if found else SCAN_ROWS)
        return [value for _, value in found[:limit]], found[limit][0] if len(found) > limit else cursor, None, page
