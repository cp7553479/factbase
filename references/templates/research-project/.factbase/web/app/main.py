"""The read-only research pages of one knowledge base."""

import json
from functools import cache, partial
from pathlib import Path
from typing import Literal
from urllib.parse import quote, urlencode

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from jinja2 import pass_context

from factbase_cli import Factbase

from . import knowledge, present

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).parent
SITE = HERE.parent / "site.json"
VIEWS = {"home": "投资判断", "graph": "知识图谱", "period": "分期查询", "sources": "来源与缺口"}
app = FastAPI(default_response_class=HTMLResponse, openapi_url=None)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")


@cache
def kb():
    if not (ROOT / ".factbase/facts.sqlite").is_file():
        raise HTTPException(503, "请先在知识库根目录运行 factbase init。")
    return Factbase(ROOT)


def settings():
    return json.loads(SITE.read_text(encoding="utf-8")) if SITE.is_file() else {}


@pass_context
def link(context, name=None, path=None, **params):
    # Identically named routes can belong to different mounted applications.
    request = context["request"]
    if name is None:
        name = context["view"]
        params = {**request.query_params, **params}
    prefix = request.scope.get("root_path", "").rstrip("/")
    route = app.url_path_for(name, **({"path": path} if path is not None else {}))
    query = urlencode({k: v for k, v in params.items() if v})
    return quote(prefix + route) + ("?" + query if query else "")


templates.env.globals.update(link=link, views=VIEWS)
templates.env.filters.update(markdown=present.markdown, target=present.target, number=present.number, external=present.external)


def context():
    company, conclusion = knowledge.overview(kb())
    return {"company": company, "conclusion": conclusion, "site": settings()}


def node_url(request):
    return partial(link, {"request": request}, "graph")


@app.get("/api/nodes/{id}/references", response_class=JSONResponse)
def references(request: Request, id: str, direction: Literal["out", "in"] = "out", offset: int = 0, limit: int = 20, rev: int | None = None):
    try:
        return knowledge.reference_page(kb(), id, node_url(request), direction=direction, offset=offset, limit=limit, rev=rev)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc


def page(request, view, ctx, **data):
    url = node_url(request)

    @cache
    def outgoing(key, rev=None):
        return knowledge.outgoing(kb(), key, url, rev)

    @cache
    def incoming(key):
        return knowledge.reference_page(kb(), key, url, direction="in", limit=8)

    return templates.TemplateResponse(
        request=request, name=f"{view}.html", context={**ctx, "view": view, "outgoing": outgoing, "incoming": incoming, **data}
    )


@app.get("/")
def home(request: Request, rev: int | None = None, offset: int = 0):
    ctx = context()
    node, site = ctx["conclusion"], ctx["site"]
    result = (
        kb().read(
            node["id"], raw=True, rev=rev, trace=True, expand=True, direction="out", relation="draws_on", offset=offset
        )
        if node
        else None
    )
    metrics = {} if rev else knowledge.highlights(kb(), site)
    return page(
        request,
        "home",
        ctx,
        result=result,
        rev=rev,
        history=knowledge.history(kb(), result.entity, rev) if result else [],
        cards=present.kpis(site, metrics),
        waterfall=present.waterfall(site, metrics),
    )


@app.get("/graph")
def graph(
    request: Request,
    q: str = "",
    center: str = "",
    edge: str = "",
    edge_offset: int = 0,
    rev: int | None = None,
    browse: bool = False,
    offset: int = 0,
    left: str = "",
    right: str = "",
):
    ctx = context()
    facets = ctx["site"].get("facets", {})
    selected = {k: request.query_params[k] for k in facets if request.query_params.get(k)}
    q = q.strip()
    catalog = None
    if browse or q or selected or not (center or ctx["conclusion"]):
        catalog = kb().find(
            q,
            where=selected,
            offset=offset,
            limit=500 if browse else 40,
            edge_limit=1,
        )
    nodes = catalog["items"] if catalog else []
    if browse:
        nodes.sort(key=lambda n: str(n.get("properties", {}).get("as_of") or ""), reverse=True)
    options = {
        k: sorted({v for n in nodes if isinstance(v := n.get("properties", {}).get(k), str)}) for k in facets
    }
    pick = center or (next(iter(nodes), {}) if catalog else ctx["conclusion"]).get("id")
    current = kb().read(pick, raw=True, rev=rev, trace=True, limit=7, offset=edge_offset) if pick else None
    if current and "#" in pick:
        rev = current.entity.rev
    links, endpoints = knowledge.neighborhood(kb(), current, edge) if current else ([], [])
    choices = {n["id"]: n["name"] for n in nodes}
    choices.update({row["other"]: row["name"] for row in links})
    compared = []
    if left and right and not rev:
        loaded = {item.entity.id: item for item in endpoints}
        if current:
            loaded[pick] = current
        for key in (left, right):
            if key not in loaded:
                loaded[key] = kb().read(key, raw=True, trace=True, budget=0)
            compared.append((loaded[key], "#" in key))
    return page(
        request,
        "graph",
        ctx,
        q=q,
        catalog=catalog,
        selected=selected,
        browse=browse,
        nodes=nodes,
        facets=options,
        choices=choices,
        current=current,
        rev=rev,
        shown=links,
        endpoints=endpoints,
        edge=edge,
        height=max(160, 74 * len(links)),
        history=knowledge.history(kb(), current.entity, rev) if current else [],
        compared=compared,
        left=left,
        right=right,
    )


@app.get("/period")
def period(request: Request, id: str = "", scope: str = "", offset: int = 0):
    ctx = context()
    site = ctx["site"]
    catalog = kb().find(source_kind="python", sort="name", offset=offset, limit=250, edge_limit=1)
    nodes = {n["id"]: n for n in catalog["items"]}
    if id and id not in nodes and (offset or catalog["truncated"]):
        extra = kb().find(source_kind="python", where={"id": id}, edge_limit=1)["items"]
        if extra:
            nodes[id] = extra[0]
    metrics = {key: node for key, node in nodes.items() if knowledge.periods(node)}
    defaults = [site.get("bridge", {}).get("total"), *site.get("kpis", [])]
    key = id or next((k for k in defaults if k in metrics), next(iter(metrics), ""))
    metric = metrics.get(key)
    codes = knowledge.periods(metric) if metric else []
    scopes = site.get("scopes", {"Q": "季度", "FY": "年度", "M9": "前九月"})
    chosen = [p for p in codes if not scope or (scope in p if scope in scopes else p == scope)]
    data = knowledge.query_metric(kb(), key, chosen)
    return page(
        request,
        "period",
        ctx,
        catalog=catalog,
        metrics=metrics,
        metric=metric,
        key=key,
        scopes=scopes,
        codes=codes,
        scope=scope,
        data=data,
        table=present.table(data),
    )


@app.get("/sources")
def sources(request: Request, offset: int = 0):
    ctx = context()
    catalog = kb().find(type="evidence", sort="ref", offset=offset, limit=60, edge_limit=1)
    groups = {}
    for node in catalog["items"]:
        url = node.get("properties", {}).get("url")
        groups.setdefault(url or node["id"], []).append(node)
    return page(request, "sources", ctx, catalog=catalog, groups=groups)


@app.get("/files/{path:path}")
def files(path: str):
    if path in settings().get("files", {}):
        target = (ROOT / path).resolve()
        if target.is_relative_to(ROOT) and target.is_file():
            return FileResponse(target, filename=None if target.suffix == ".pdf" else target.name)
    raise HTTPException(404, "此文件未发布。")


@app.exception_handler(ValueError)
async def failure(request: Request, exc: ValueError):
    return templates.TemplateResponse(
        request=request, name="error.html", context={"message": str(exc)}, status_code=400
    )
