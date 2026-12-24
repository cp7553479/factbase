"""One Uvicorn process serving the knowledge bases of a registry, each under its repository name."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from contextlib import contextmanager
from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("jinja2")
pytest.importorskip("uvicorn")

import factbase_cli  # noqa: E402
from factbase_cli import Factbase  # noqa: E402
from factbase_cli.skill import skill_root  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOGO = b"\x00\x89PNG\r\n\x1a\n\xff"
MAIN = '''\
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from factbase_cli import Factbase

from .routes import LABEL, router

ROOT = Path(__file__).resolve().parents[3]
LIFECYCLE = ROOT / ".factbase" / "lifecycle.log"


@asynccontextmanager
async def lifespan(app):
    with LIFECYCLE.open("a") as log:
        log.write("start\\n")
    yield {"label": LABEL}
    with LIFECYCLE.open("a") as log:
        log.write("stop\\n")


app = FastAPI(lifespan=lifespan)
app.include_router(router)
project = Factbase(ROOT)
here = Path(__file__).parent
templates = Jinja2Templates(directory=here / "templates")
app.mount("/static", StaticFiles(directory=here / "static"), name="static")


@app.get("/", name="home")
def home(request: Request):
    return templates.TemplateResponse(request, "home.html", {"label": request.state.label, "value": project.read("entry").entity.content.value})


@app.get("/page/", name="page")
def page():
    return {"page": LABEL}


@app.get("/moved")
def moved():
    return RedirectResponse(url="page/")
'''
ROUTES = '''\
from fastapi import APIRouter

LABEL = {label!r}

router = APIRouter()


@router.get("/item/{{item}}", name="item")
def item(item: str):
    return {{"item": item, "label": LABEL}}
'''
HOME = "<a href=\"{{ url_for('home') }}\">home</a> <a href=\"{{ url_for('item', item='x') }}\">item</a> <link href=\"{{ url_for('static', path='style.css') }}\"> {{ label }} {{ value }}"


def build(root, label):
    """A knowledge base whose pages carry LABEL and the value of its only node."""
    app = root / ".factbase" / "web" / "app"
    files = {"main.py": MAIN, "routes.py": ROUTES.format(label=label), "templates/home.html": HOME, "static/style.css": f"body {{ color: {label} }}\n"}
    for name, text in files.items():
        (app / name).parent.mkdir(parents=True, exist_ok=True)
        (app / name).write_text(text)
    (app / "static" / "logo.bin").write_bytes(LOGO)
    Factbase(root).put("a", "note", {"value": label + " value"}, id="entry")
    return root


def registry(path, **names):
    path.write_text(json.dumps(names))
    return path


def page(base, name, label, value):
    links = f'<a href="{base}/{name}/">home</a> <a href="{base}/{name}/item/x">item</a> <link href="{base}/{name}/static/style.css">'
    return f"{links} {label} {value}".encode()


@contextmanager
def serving(cwd, *args, env=None):
    """A server started in another directory: its base URL and process."""
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    source = str(Path(factbase_cli.__file__).resolve().parents[1])
    server = subprocess.Popen(
        [sys.executable, "-m", "factbase_cli.cli", "serve", "--port", str(port), *args],
        cwd=cwd,
        env={**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, (source, os.environ.get("PYTHONPATH")))), **(env or {})},
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    try:
        yield f"http://127.0.0.1:{port}", server
    finally:
        server.terminate()
        server.communicate(timeout=20)


class Unfollowed(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def get(base, path):
    """Status, Location and body of one request; a redirect is reported, not followed."""
    try:
        response = urllib.request.build_opener(Unfollowed).open(base + path, timeout=10)
    except urllib.error.HTTPError as error:
        response = error
    with response:
        return response.status, response.headers.get("Location"), response.read()


def ready(base, server):
    """Wait for the first answer; a server that gave up reports why."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if server.poll() is not None:
            raise AssertionError(server.communicate()[0])
        try:
            get(base, "/")
            return
        except OSError:
            time.sleep(0.1)
    raise TimeoutError(f"no response from {base}")


def settled(base, path, expected):
    """Read PATH until its body carries EXPECTED, which a reload may still be applying."""
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        try:
            body = get(base, path)[2]
            if expected in body:
                return body
        except OSError:
            body = b"no answer"
        time.sleep(0.2)
    raise AssertionError(body)


def test_one_port_serves_each_registered_knowledge_base_under_its_name(tmp_path):
    elsewhere = tmp_path / "unrelated"
    elsewhere.mkdir()
    for label in ("alpha", "beta"):
        build(tmp_path / label, label)
    names = registry(tmp_path / "repositories.json", alpha="alpha", beta=str(tmp_path / "beta"))
    with serving(elsewhere, "--registry", str(names)) as (base, server):
        ready(base, server)
        assert get(base, "/alpha/") == (200, None, page(base, "alpha", "alpha", "alpha value"))
        assert get(base, "/beta/") == (200, None, page(base, "beta", "beta", "beta value"))
        assert get(base, "/alpha/page/") == (200, None, b'{"page":"alpha"}')
        assert get(base, "/beta/item/7") == (200, None, b'{"item":"7","label":"beta"}')
        assert get(base, "/alpha/static/style.css") == (200, None, b"body { color: alpha }\n")
        assert get(base, "/beta/static/logo.bin") == (200, None, LOGO)
        assert get(base, "/alpha/moved")[1] == "page/"
        assert get(base, "/alpha")[1] == base + "/alpha/"
        assert [get(base, path)[0] for path in ("/", "/docs", "/openapi.json", "/gamma/", "/alpha/static", "/alpha/docs")] == [404, 404, 404, 404, 307, 200]

        Factbase(tmp_path / "alpha").edit("entry", "alpha value", "edited value", 1)
        assert get(base, "/alpha/") == (200, None, page(base, "alpha", "alpha", "edited value"))
    for label in ("alpha", "beta"):
        assert (tmp_path / label / ".factbase" / "lifecycle.log").read_text() == "start\nstop\n"
    assert not (elsewhere / ".factbase").exists()


def test_research_graph_search_reads_stored_python_nodes(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(ROOT))
    project = Factbase(tmp_path / "research")
    project.init(template="research-project")
    (project.root / "metric.py").write_text('FACTBASE_ENTITY = {"description": "periodic"}\nraise RuntimeError("live read")\n')
    project.register("metric.py")
    project.put("Report", "note", {}, id="report")
    project.add("metric", "supports", "report")
    names = registry(tmp_path / "repositories.json", research="research")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)
        status, _, body = get(base, "/research/graph?q=periodic&edge=metric%20supports%20report")
        assert status == 200 and b"Report" in body and b"metric supports report" in body


def test_reload_applies_code_template_and_data_changes(tmp_path):
    for label in ("alpha", "beta"):
        build(tmp_path / label, label)
    app = tmp_path / "alpha" / ".factbase" / "web" / "app"
    lifecycle = tmp_path / "alpha" / ".factbase" / "lifecycle.log"
    names = registry(tmp_path / "repositories.json", alpha="alpha", beta="beta")
    with serving(tmp_path, "--reload", "--registry", str(names)) as (base, server):
        ready(base, server)
        # The reloader takes its first snapshot shortly after the worker starts.
        time.sleep(1)
        assert lifecycle.read_text() == "start\n"

        (app / "routes.py").write_text(ROUTES.format(label="reloaded"))
        assert settled(base, "/alpha/page/", b"reloaded") == b'{"page":"reloaded"}'
        assert get(base, "/beta/page/") == (200, None, b'{"page":"beta"}')
        assert lifecycle.read_text() == "start\nstop\nstart\n"

        (app / "templates" / "home.html").write_text("<h1>{{ label }}</h1>{{ value }}")
        assert get(base, "/alpha/") == (200, None, b"<h1>reloaded</h1>alpha value")
        Factbase(tmp_path / "alpha").edit("entry", "alpha value", "live value", 1)
        assert get(base, "/alpha/") == (200, None, b"<h1>reloaded</h1>live value")
        assert lifecycle.read_text() == "start\nstop\nstart\n"


def test_a_registry_change_needs_a_restart(tmp_path):
    for label in ("alpha", "beta"):
        build(tmp_path / label, label)
    names = registry(tmp_path / "repositories.json", alpha="alpha")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)
        names.write_text(json.dumps({"alpha": "alpha", "beta": "beta"}))
        assert [get(base, path)[0] for path in ("/alpha/", "/beta/")] == [200, 404]
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)
        assert get(base, "/beta/") == (200, None, page(base, "beta", "beta", "beta value"))
    assert (tmp_path / "alpha" / ".factbase" / "lifecycle.log").read_text() == "start\nstop\n" * 2


@pytest.mark.parametrize(
    "text, error",
    [
        ("[]", "must map repository names to knowledge base roots"),
        ('{"alpha": 1}', "must map repository names to knowledge base roots"),
        ('{alpha: "kb"}', "repositories.json: Expecting property name"),
        ('{"alpha": "missing"}', "alpha: cannot load"),
        ('{"alpha": "broken"}', "alpha: cannot load .*/main.py: broken page"),
    ],
)
def test_a_broken_registry_stops_the_server_before_it_listens(tmp_path, text, error):
    elsewhere = tmp_path / "unrelated"
    elsewhere.mkdir()
    (tmp_path / "broken" / ".factbase" / "web" / "app").mkdir(parents=True)
    (tmp_path / "broken" / ".factbase" / "web" / "app" / "main.py").write_text('raise RuntimeError("broken page")\n')
    names = tmp_path / "repositories.json"
    names.write_text(text)
    with serving(elsewhere, "--registry", str(names)) as (base, server):
        with pytest.raises(AssertionError, match=error):
            ready(base, server)
    assert not (elsewhere / ".factbase").exists()


def test_the_registry_defaults_to_the_skill_root(tmp_path, monkeypatch):
    monkeypatch.delenv("FB_ROOT", raising=False)
    assert skill_root() == ROOT
    build(tmp_path / "alpha", "alpha")
    build(tmp_path / "beta", "beta")
    (tmp_path / "skill").mkdir()
    registry(tmp_path / "skill" / "repositories.json", alpha="../alpha")
    names = registry(tmp_path / "elsewhere.json", beta="beta")
    with serving(tmp_path, env={"FB_ROOT": str(tmp_path / "skill")}) as (base, server):
        ready(base, server)
        assert [get(base, path)[0] for path in ("/alpha/", "/beta/")] == [200, 404]
    with serving(tmp_path, "--registry", str(names), env={"FB_ROOT": str(tmp_path / "skill")}) as (base, server):
        ready(base, server)
        assert [get(base, path)[0] for path in ("/alpha/", "/beta/")] == [404, 200]
