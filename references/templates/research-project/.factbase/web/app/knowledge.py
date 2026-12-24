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
    names = {center: current.entity.name}
    links = []
    endpoints = []
    for edge in current.relations:
        s, p, o = edge["subject"], edge["predicate"], edge["object"]
        other = o if s == center else s
        triple = f"{s} {p} {o}"
        if triple == selected:
            neighbor = current if other == center else kb.read(other, raw=True, trace=True, budget=0)
            names[other] = neighbor.entity.name
            endpoints = [current, neighbor] if s == center else [neighbor, current]
        if other not in names:
            hit = kb.find(where={"id": other}, edge_limit=1)["items"]
            names[other] = hit[0]["name"] if hit else other
        links.append(dict(edge, other=other, name=names[other], triple=triple))
    return links, endpoints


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
    keys = set(site.get("kpis", []))
    if bridge.get("total") and bridge.get("steps"):
        keys.add(bridge["total"])
        keys.update(step["metric"] for step in bridge["steps"])
    metrics = {}
    for key in keys:
        hits = kb.find(where={"id": key}, source_kind="python", edge_limit=1)["items"]
        if hits and (codes := periods(hits[0])):
            metrics[key] = hits[0], codes[-2:]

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
        return dict(zip(metrics, pool.map(read, metrics)))
