"""Read this project's ontology, graph and sources through Factbase."""

import json
from functools import cache
from hashlib import sha256
from html import escape
from pathlib import Path
from sys import maxsize
from typing import Annotated, Literal

from factbase_cli import Application, Factbase
from factbase_cli.integrations.okf import cite
from factbase_cli.records import ID
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from pydantic import BaseModel, Field

from .knowledge import Reader

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = ("atlas.css", "atlas.js", "graph.js", "reader.js")


def settings():
    path = HERE.parent / "site.json"
    config = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    name = config.get("name")
    live_types = config.get("live_types")
    return {
        "name": name.strip() if isinstance(name, str) and name.strip() else ROOT.name,
        "root_type": config.get("root_type"),
        "focus": config.get("focus"),
        "live_types": live_types if isinstance(live_types, list) else [],
    }


site = settings()
reader = Reader(Factbase(ROOT, safe=True), root_type=site["root_type"], focus=site["focus"])
app = FastAPI(openapi_url=None)
templates = Jinja2Templates(directory=HERE / "templates")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


def mention(tokens, index, options, env):
    target = tokens[index].content
    return f'<a data-ref="{escape(target)}" href="{env["base"]}{env["links"][target]}">{escape(target)}</a>'


# Parse exactly what the reference index parses, but never embed HTML or load images.
markdown = MarkdownIt().use(cite)
rules = markdown.renderer.rules
rules.update(cite=mention, html_block=rules["text"], html_inline=rules["text"], image=rules["text"])


@cache
def live_project():
    """Keep the read-only transaction local to this app, without loading project extensions."""
    project = Factbase(ROOT)
    project.application = Application()
    project.application.command("live-detail")(live_detail)
    return project


def live_detail(tx, id: str):
    """Authorize the type and read the registered parameters and provider in the same snapshot."""
    reader = Reader(tx)
    detail = reader.detail(id)
    entity = detail["entity"]
    if entity["rdf:type"] not in site["live_types"] or not entity["content"].get("path", "").endswith(".py"):
        raise HTTPException(403, "Live reading is disabled for this node")
    params = detail["provenance"]["meta"].get("parameters", {})
    try:
        detail["data"] = tx.read(id, params=params)["data"]
        detail["links"] |= reader.sources(detail["data"])
    except (RuntimeError, TimeoutError) as exc:
        detail["error"] = str(exc)
    except (OSError, ValueError):
        detail["error"] = "Live data unavailable"
    return detail


NodeID = Annotated[str, PathParam(pattern=f"^{ID}$")]
Limit = Annotated[int, Field(ge=1, le=1000)]


class Selection(BaseModel, extra="forbid"):
    rev: int | None = Field(None, ge=1, le=maxsize)
    live: Literal["true", "false"] = "false"


class Page(BaseModel, extra="forbid"):
    offset: int = Field(0, ge=0)
    limit: Limit = 20


class Search(Page):
    phrase: str = ""
    rdf_type: str | None = None
    limit: Limit = 50


class Mentions(Page):
    direction: Literal["out", "in"] = "out"


class Neighbors(Mentions):
    limit: Limit = 50


class Evidence(Page):
    subject: str
    predicate: str
    object: str


@app.exception_handler(ValueError)
async def read_error(request, exc):
    if str(exc).startswith(("missing: ", "missing revision: ", "deleted: ")):
        return JSONResponse({"detail": "Node or revision not found"}, status_code=404)
    if str(exc) in ("invalid pagination", "invalid phrase", "invalid rdf_type"):
        return JSONResponse({"detail": str(exc)}, status_code=422)
    return JSONResponse({"detail": "Unable to read the library"}, status_code=500)


def mount(request):
    """The address of the home page, hence the prefix of every address of this app."""
    return request.url_for("home").path


def render(request, origin=None, missing=None):
    """The home page, the page of the node at `origin`, or at 404 the page that names the `missing` address; each names the home node."""
    base = mount(request)
    assets = {name: f"{base}static/{name}?v={sha256((HERE / 'static' / name).read_bytes()).hexdigest()[:16]}" for name in ASSETS}
    return templates.TemplateResponse(
        request,
        "index.html",
        {"site": site, "center": origin, "home": reader.center(), "base": base, "missing": missing, "assets": assets, "imports": {name: assets[f"{name}.js"] for name in ("graph", "reader")}},
        status_code=404 if missing is not None else 200,
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/")
def home(request: Request):
    return render(request)


@app.get("/api/types")
def types():
    return reader.types()


@app.get("/api/nodes")
def nodes(query: Annotated[Search, Query()]):
    return reader.find(**dict(query))


@app.get("/api/nodes/{id}")
def node(id: NodeID, request: Request, query: Annotated[Selection, Query()]):
    if query.live == "true":
        if query.rev is not None or not site["live_types"]:
            raise HTTPException(403, "Live reading is disabled for this selection")
        detail = live_project().call("live-detail", id=id)
        return JSONResponse(detail, status_code=502 if "error" in detail else 200)
    detail = reader.detail(id, rev=query.rev)
    content = detail["entity"]["content"]
    if content.get("format") == "markdown" and isinstance(content.get("value"), str):
        detail["html"] = markdown.render(content["value"], {"base": mount(request), "links": detail["links"]})
    return detail


@app.get("/api/nodes/{id}/neighbors")
def neighbors(id: NodeID, query: Annotated[Neighbors, Query()]):
    return reader.neighbors(id, **dict(query))


@app.get("/api/nodes/{id}/cite")
def cite(id: NodeID, query: Annotated[Mentions, Query()]):
    return reader.cite(id, **dict(query))


@app.get("/api/relations/evidence")
def relation_evidence(query: Annotated[Evidence, Query()]):
    return reader.relation_evidence(**dict(query))


@app.get("/{key:path}")
def page(key: str, request: Request):
    """The page of the node at `key`: `@` and an ID, or a registered project path, behind `files/` when it starts with a reserved prefix."""
    node = reader.locate(key)
    return render(request, node, None if node else key)
