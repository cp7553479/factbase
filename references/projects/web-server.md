# Serve knowledge bases on one port

`factbase serve` mounts each registered knowledge base’s FastAPI application at `http://127.0.0.1:8000/NAME/`. The project owns its pages, static files and write permissions. The host supplies no home page, management API or knowledge routes.

Follow [Install](../../README.md#install) to set `FB_ROOT`, `PYTHON` and `FB`. Install the optional dependencies in that same environment.

```sh
"$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"
```

The `web` extra adds FastAPI, Uvicorn and Jinja2. You can initialize and export projects without it.

## Templates

Choose one web application per project. Use the [Normal template](../../templates/Normal/README.md) to explore directed relations and follow references. Its [financial queries](../../templates/Normal/database/README.md) require separate setup. Choose [`tech-company`](../../templates/tech-company/README.md) for the same browser with company, product and model definitions, or the [research project](../../templates/research-project/) for research pages and database examples. The following example creates two projects next to the Skill checkout.

```sh
"$FB_ROOT/bin/factbase" --project "$FB_ROOT/../knowledge/research" init --template research-project
"$FB_ROOT/bin/factbase" --project "$FB_ROOT/../knowledge/metrics" init --template Normal
```

`init --template NAME` uses `$FB_ROOT/templates/NAME/`. It prepares storage and copies missing files, including `.factbase/web/`. The result lists new files under `added`. Each project has its own data and editable copy of the read-only pages. Register knowledge files separately with `register PATH`.

Running the command again preserves existing files and the database. To try a different application, pause writes and copy the entire project, including `.factbase/`. Move the copy’s `.factbase/web/` outside the project, then initialize the copy with the chosen template. Point a separate registry at the copy. To roll back, stop the server, move the new web directory aside and restore the saved directory. See [template export](template-export.md) to turn an existing project into a reusable template.

## Register

Edit `$FB_ROOT/fb-cli/repositories.json` by hand. If you already have a registry, merge the entries you need. To create a file only when it is missing, use the [example](../../fb-cli/repositories.example.json).

```sh
cp -n "$FB_ROOT/fb-cli/repositories.example.json" "$FB_ROOT/fb-cli/repositories.json"
```

```json
{
  "research": "../../knowledge/research",
  "metrics": "../../knowledge/metrics"
}
```

- Use one literal URL segment per name. Letters, digits, `_`, `-`, `.` and `~` work. The names `.` and `..` are reserved.
- Each value points to a knowledge base root containing `.factbase/`. Use an absolute path or a path relative to the registry file’s directory. Shell variables and `~` are literal in JSON.
- Git ignores `fb-cli/repositories.json`. `init` and `serve` leave it untouched. The CLI’s `register` operation only binds knowledge files to nodes.
- Review each application before adding it. Startup imports all registered applications with the server user’s permissions. They share a Python process and installed dependencies.

## Start

Run from any directory. The explicit path selects this checkout even if an older `factbase` is on `PATH`.

```sh
"$FB_ROOT/bin/factbase" serve
```

Open [research](http://127.0.0.1:8000/research/) and [metrics](http://127.0.0.1:8000/metrics/). `/research` redirects to `/research/`. The host’s `/` and unknown names return 404. Stop the server with Ctrl+C.

For another port, code reloading or an alternate registry, combine the options you need.

```sh
"$FB_ROOT/bin/factbase" serve --port 8800 --reload --registry "$HOME/knowledge.json"
```

`--registry FILE` takes precedence. A relative `FILE` resolves from the launch directory. The default registry and templates come from `FB_ROOT`, falling back to the source checkout for either checkout launcher. With the installed `"$FB" serve`, export `FB_ROOT` pointing to the Skill or supply `--registry`. `serve` runs independently of `--project` and the operation schema.

If startup fails, check the registry’s JSON, the project path and the reported application import. A broken import prevents the worker from serving any of the projects. With `--reload`, Uvicorn keeps the supervisor running so you can correct the code.

## Write pages

Edit `.factbase/web/app/main.py` in the project. Expose a native `app = FastAPI(...)` and import sibling modules with relative imports such as `from .routes import router`. Resolve paths from the entry file. The server keeps its working directory and loads each `app` package separately.

For example, this read-only route lists up to 20 registered entities. Save its template as `app/templates/home.html` and its stylesheet as `app/static/style.css` under `.factbase/web/`.

```python
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from factbase_cli import Factbase

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
project = Factbase(ROOT, safe=True)
app = FastAPI()
templates = Jinja2Templates(directory=HERE / "templates")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")


@app.get("/")
def home(request: Request):
    hits = project.find(limit=20, edge_limit=1)["items"]
    return templates.TemplateResponse(request, "home.html", {"hits": hits})
```

```html
<!doctype html>
<title>Knowledge</title>
<link rel="stylesheet" href="{{ url_for('static', path='style.css') }}">
<ul>{% for hit in hits %}<li>{{ hit['rdfs:label'] }}</li>{% endfor %}</ul>
```

- Use `request.url_for("home")` in Python and `url_for(...)` in Jinja. A redirect such as `RedirectResponse(request.url_for("home"))` keeps the mount prefix. Hard-coded paths starting with `/` point to the host root.
- The host enters each app’s lifespan and exits it at shutdown. A mapping yielded by the lifespan is available through that app’s `request.state`.
- Query the [SDK](../sdk/README.md) inside the route so a refresh sees current data. `safe=True` skips extensions and live Python execution. The project chooses which routes may write and which directories to expose. Keep credentials and local data outside published directories.

To run just this application, start Uvicorn in its project’s `.factbase/web/` directory. With the environment activated, the equivalent command is `uvicorn app.main:app`.

```sh
cd "$FB_ROOT/../knowledge/research/.factbase/web"
"$PYTHON" -m uvicorn app.main:app --port 8801
```

Open `http://127.0.0.1:8801/`. The same routes now run without a repository prefix.

## Refresh

| Change | How to see it |
| --- | --- |
| SDK write or newly registered file | Refresh a route that reads the current data. After editing a registered file externally, run `register PATH` again. |
| Template or static asset | Refresh the page with the default Jinja and static file handlers. |
| Python code under a registered `.factbase/web/` | Restart or use `--reload`. Uvicorn’s default polling detects edits to existing Python files. Restart after adding new modules if needed. |
| Registry entry, path or name | Stop and start `serve`. The registry is read once per launch, including when `--reload` is enabled. |
