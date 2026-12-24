"""Project conventions for research nodes and live financial metrics."""

from concurrent.futures import ThreadPoolExecutor


def overview(kb):
    result = kb.triples(predicate="assessed_by", limit=1, edge_limit=1)
    if result["items"]:
        edge = result["items"][0]
        return result["nodes"][edge["subject"]], result["nodes"][edge["object"]]
    conclusions = kb.find(type="investment_conclusion", limit=1, edge_limit=1)
    return None, next(iter(conclusions["items"]), None)


def history(kb, entity, rev):
    if entity.rev == 1 and not rev:
        return []
    return [row for row in kb.log(entity.id) if not row["deleted"]]


def neighborhood(kb, current, selected):
    """Resolve names for just the displayed neighbors and evidence for the selected edge."""
    center = current.entity.id
    links = []
    endpoints = []
    for edge in current.relations:
        s, p, o = edge["subject"], edge["predicate"], edge["object"]
        other = o if s == center else s
        triple = f"{s} {p} {o}"
        if triple == selected:
            neighbor = current if other == center else kb.read(other, raw=True, trace=True, budget=0)
            endpoints = [current, neighbor] if s == center else [neighbor, current]
        links.append(dict(edge, other=other, name=edge["neighbor_name"], triple=triple))
    return links, endpoints


def link_page(kb, key, direction, offset, limit, url, hrefs=None):
    result = kb.read(key, raw=True, direction=direction, relation="link", offset=offset, limit=limit)
    side = "object" if direction == "out" else "subject"
    items = []
    for edge in result.relations:
        if edge["category"] != "reference" or not edge.get("body_hrefs"):
            continue
        target = edge[side]
        path = url(center=target)
        items.append(dict(id=target, rev=edge[side + "_rev"], name=edge["neighbor_name"], url=path))
        if hrefs is not None:
            hrefs.update(dict.fromkeys(edge["body_hrefs"], path))
    return dict(items=items, next_offset=result.diagnostics.get("next_offset"))


def references(kb, key, url):
    hrefs = {}

    def collect(direction):
        offset = 0
        while offset is not None:
            page = link_page(kb, key, direction, offset, 100, url, hrefs if direction == "out" else None)
            yield from page["items"]
            offset = page["next_offset"]

    return dict(out=list(collect("out")), incoming=list(collect("in")), hrefs=hrefs)


def periods(node):
    params = node.get("properties", {}).get("parameters")
    codes = params.get("periods") if isinstance(params, dict) else None
    return codes if isinstance(codes, list) and all(isinstance(p, str) for p in codes) else []


def query_metric(kb, key, codes):
    if not codes:
        return {}
    try:
        data = kb.read(key, params={"periods": codes}, budget=0)["data"]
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
            "name": node["name"],
            "rows": [rows.get(code, {}) for code in codes],
            "error": data.get("error"),
        }

    with ThreadPoolExecutor() as pool:
        return dict(zip(required, pool.map(read, required)))
