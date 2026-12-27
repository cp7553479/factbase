"""Serve the FastAPI applications of a hand-written registry on one port."""

import importlib
import json
import os
import re
import sys
from contextlib import AsyncExitStack, asynccontextmanager
from pathlib import Path
from types import ModuleType

import uvicorn
from fastapi import FastAPI

from .records import require, uid
from .skill import skill_root


def serve(*, port: int, reload: bool, registry: str | None):
    path = Path(registry) if registry else skill_root() / "fb-cli" / "repositories.json"
    try:
        roots = json.loads(path.read_text(encoding="utf8"))
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc
    message = f"{path} must map repository names to knowledge base roots"
    require(isinstance(roots, dict), message)
    directories = {}
    for name, root in roots.items():
        require(isinstance(root, str) and root.strip(), message)
        require(name not in (".", "..") and re.fullmatch(r"[\w.~-]+", name), f"{path}: expected one literal URL segment, got {name!r}")
        directories[name] = str((path.parent / root / ".factbase" / "web").resolve())

    if not reload:
        return uvicorn.run(create_app(directories), port=port, workers=1)

    # Uvicorn starts a fresh interpreter. Keep its mounts and watched paths in sync.
    os.environ["_FACTBASE_WEB_DIRS"] = json.dumps(directories)
    uvicorn.run("factbase_cli.serve:create_app", factory=True, port=port, reload=True, reload_dirs=list(directories.values()))


def create_app(directories=None):
    if directories is None:
        directories = json.loads(os.environ.pop("_FACTBASE_WEB_DIRS"))
    apps = []

    @asynccontextmanager
    async def lifespan(host):
        # FastAPI does not start mounted apps. Each lifespan owns its request state.
        async with AsyncExitStack() as stack:
            for sub, state in apps:
                state.update(await stack.enter_async_context(sub.router.lifespan_context(sub)) or {})
            yield

    host = FastAPI(lifespan=lifespan, openapi_url=None)
    for name, web in directories.items():
        sub, state = instance(name, web), {}
        apps.append((sub, state))
        host.mount("/" + name, scoped(sub, state))
    return host


def instance(name, web):
    """Give app.main and its relative imports a private package without changing sys.path."""
    package = "_factbase_web_" + uid([name, web])
    module = ModuleType(package)
    module.__path__ = [web]
    sys.modules[package] = module
    try:
        return importlib.import_module(package + ".app.main").app
    except Exception as exc:
        raise ValueError(f"{name}: cannot load {web}/app/main.py: {exc}") from exc


def scoped(sub, state):
    """Resolve request.url_for against the child's routes and the full mount prefix."""

    async def app(scope, receive, send):
        scope["router"] = sub.router
        scope["app_root_path"] = scope["root_path"]
        scope["state"] = state.copy()
        await sub(scope, receive, send)

    return app
