"""Project conventions for research nodes and live financial metrics."""

from concurrent.futures import ThreadPoolExecutor

SIDES = ("subject", "predicate", "object")
PAGE = 1000


def overview(kb):
    result = kb.triples(predicate="assessed_by", limit=1, edge_limit=1)
    if result["items"]:
        edge = result["items"][0]
        return result["nodes"][edge["subject"]], result["nodes"][edge["object"]]
    conclusions = kb.find(rdf_type="investment_conclusion", limit=1, edge_limit=1)
    return None, next(iter(conclusions["items"]), None)


def history(kb, entity, rev):
    if entity["rev"] == 1 and not rev:
        return []
    return [row for row in kb.log(entity["id"]) if not row["deleted"]]


def detail(kb, key, rev=None):
    """The stored node at `rev`, or the current one, with every whole-node reference of that revision."""
    return kb.read(key, raw=True, rev=rev).to_dict() | {"dcterms:references": references(kb, key, rev)}


def references(kb, key, rev=None):
    """Every whole-node reference of the node at `rev`, across pages."""
    items, offset = [], 0
    while offset is not None:
        page = kb.references(key, rev=rev, offset=offset, limit=PAGE)
        items += page["items"]
        offset = page["next_offset"]
    return items


def mention_page(kb, key, url, *, direction="out", offset=0, limit=20, rev=None):
    """One page of the `[[cite:ID]]` targets in the Markdown body of a node, or of the bodies naming it, each at the address of the target it names."""
    page = kb.cite(key, direction=direction, offset=offset, limit=limit, rev=rev)
    for node in page["items"]:
        if node["rev"] is not None:
            node["url"] = url(center=node["id"], rev=node["rev"] if rev else None)
    return page


def outgoing(kb, key, url, rev):
    targets = {}
    offset = 0
    while offset is not None:
        page = mention_page(kb, key, url, offset=offset, limit=PAGE, rev=rev)
        targets.update((n["id"], n) for n in page["items"])
        offset = page["next_offset"]
    return targets


def chapters(kb, key, offset):
    """One page of the chapters that a judgment draws on, each with its body and its references."""
    page = kb.triples(subject=key, predicate="draws_on", offset=offset, limit=20, edge_limit=1)

    def chapter(edge):
        return page["nodes"][edge["object"]] | {"content": kb.read(edge["object"], raw=True).to_dict()["entity"]["content"], "dcterms:references": references(kb, edge["object"])}

    return page | {"items": [chapter(edge) for edge in page["items"]]}


def edges(kb, key, selected, *, offset=0, limit=7):
    """One page of the authored edges of a node from `offset`, outgoing before incoming and a self-loop once.

    Return `{items, offset, limit, next_offset, endpoints}`: each item names the node at its other end,
    and `endpoints` holds the details of the two ends of the selected edge, subject first.
    """
    rows, names = [], {}
    for side in ("subject", "object"):
        at = 0
        while len(rows) <= offset + limit and at is not None:
            page = kb.triples(**{side: key}, offset=at, limit=PAGE, edge_limit=1)
            names |= {id: node["rdfs:label"] for id, node in page["nodes"].items()}
            rows += [edge for edge in page["items"] if edge not in rows]
            at = page["next_offset"]
    items = []
    for edge in rows[offset : offset + limit]:
        other = edge["object"] if edge["subject"] == key else edge["subject"]
        items.append(edge | {"other": other, "rdfs:label": names.get(other), "triple": " ".join(edge[side] for side in SIDES)})
    edge = next((edge for edge in items if edge["triple"] == selected), None)
    return {
        "items": items,
        "offset": offset,
        "limit": limit,
        "next_offset": offset + limit if len(rows) > offset + limit else None,
        "endpoints": [detail(kb, end) for end in (edge["subject"], edge["object"])] if edge else [],
    }


def periods(node):
    params = node.get("properties", {}).get("parameters")
    codes = params.get("periods") if isinstance(params, dict) else None
    return codes if isinstance(codes, list) and all(isinstance(p, str) for p in codes) else []


def query_metric(kb, key, codes):
    if not codes:
        return {}
    try:
        data = kb.read(key, params={"periods": codes})["data"]
    except (RuntimeError, TimeoutError, ValueError) as exc:
        return {"error": str(exc)}
    rows = data.get("rows") if isinstance(data, dict) else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return {"error": "指标未返回分期记录。"}
    return data


def highlights(kb, site):
    bridge = site.get("bridge", {})
    cards = set(site.get("kpis", []))
    total = bridge.get("total")
    steps = {step["metric"] for step in bridge.get("steps") or []}
    metrics = {}

    def collect(keys):
        for key in keys:
            hits = kb.find(where={"id": key}, source_kind="python", edge_limit=1)["items"]
            if hits and (codes := periods(hits[0])):
                metrics[key] = hits[0], codes[-2:]

    keys = cards | {total} if total and steps else cards
    collect(keys)
    required = cards & metrics.keys()
    if steps and total in metrics and len(metrics[total][1]) == 2:
        collect(steps - keys)
        if all(key in metrics and metrics[key][1] == metrics[total][1] for key in steps):
            required |= steps | {total}

    def read(key):
        node, codes = metrics[key]
        data = query_metric(kb, key, codes)
        rows = {row.get("period"): row for row in data.get("rows", [])}
        return {
            "rdfs:label": node["rdfs:label"],
            "rows": [rows.get(code, {}) for code in codes],
            "error": data.get("error"),
        }

    with ThreadPoolExecutor() as pool:
        return dict(zip(required, pool.map(read, required)))
