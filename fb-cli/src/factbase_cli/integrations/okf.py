import ast
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt
from ruamel.yaml import YAML, YAMLError

from ..records import instant, require


def resolve(path, href):
    uri = urlsplit(href)
    if uri.scheme or uri.netloc:
        return None
    name = unquote(uri.path)
    parts = [] if name.startswith("/") else list(PurePosixPath(path).parent.parts)
    if not name:
        return path
    for p in name.split("/"):
        if p == "..":
            if not parts:
                return None
            parts.pop()
        elif p not in ("", "."):
            parts.append(p)
    return "/".join(parts)


HEADER = re.compile(r"\A(?:\ufeff)?---\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", re.MULTILINE | re.DOTALL)


def split(text):
    """Keep the original header, including unknown fields, comments and line endings."""
    match = HEADER.match(text)
    if not match:
        return "", {}, text
    try:
        meta = YAML(typ="safe", pure=True).load(match[1]) or {}
    except YAMLError as exc:
        raise ValueError("invalid document YAML") from exc
    require(isinstance(meta, dict), "expected YAML mapping")
    return (
        match[0],
        json.loads(json.dumps(meta, default=str, allow_nan=False)),
        text[match.end() :],
    )


def document(key, text, header=""):
    raw, meta, body = split(text)
    if not raw and header:
        raw, meta, _ = split(header)
    if "id" not in meta:
        newline = "\r\n" if raw.startswith("---\r\n") else "\n"
        field = "id: " + json.dumps(key, ensure_ascii=False) + newline
        if raw:
            first, rest = raw.split("\n", 1)
            if rest.lstrip().startswith("{"):
                # Flow mappings need a field inside the braces, not another block.
                start = raw.index("{") + 1
                raw = raw[:start] + field.strip() + (", " if meta else "") + raw[start:]
            else:
                raw = first + "\n" + field + rest
        else:
            raw = "---\n" + field + "---\n"
        raw, meta, _ = split(raw)
    require(meta.get("id") == key, "document ID mismatch")
    if body and not raw.endswith("\n"):
        raw += "\n"
    return raw, meta, body


def resources(meta):
    links = []
    for s in meta.get("sources") or []:
        if isinstance(s, str):
            links.append(s)
        elif isinstance(s, dict) and isinstance(s.get("resource"), str):
            links.append(s["resource"])
    for key in ("resource", "computation", "superseded_by"):
        if isinstance(meta.get(key), str):
            links.append(meta[key])
    for key in ("executor", "attester"):
        section = meta.get(key)
        if isinstance(section, dict) and isinstance(section.get("resource"), str):
            links.append(section["resource"])
    return links


ENTITY = "FACTBASE_ENTITY"


def assignment(tree):
    """The top-level `FACTBASE_ENTITY = literal` statement, if the file has one."""
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == ENTITY for t in node.targets
        ):
            return node


def declaration(path, raw):
    """Read a Python entity's literal metadata without executing the file.

    `name`, `description` and `url` count only when they are strings with content.
    """
    try:
        node = assignment(ast.parse(raw, filename=path))
    except (SyntaxError, ValueError):
        return None
    if node is None:
        return None
    try:
        value = json.loads(
            json.dumps(ast.literal_eval(node.value), default=str, allow_nan=False)
        )
    except (SyntaxError, TypeError, ValueError):
        return None
    require(isinstance(value, dict), ENTITY + " must be a dict literal")
    return metadata(value)


def metadata(value):
    require("kind" not in value, "declare type, not kind")
    for key in ("name", "description", "url"):
        if isinstance(value.get(key), str) and value[key].strip():
            value[key] = value[key].strip()
        else:
            value.pop(key, None)
    return value


def is_python(row):
    """Whether a row is a registered Python entity. Only a file resource qualifies:
    `register` sets its marker from the declaration, while Markdown and records
    hold user data that may carry a field of the same name."""
    return bool(
        row["path"] and row["body"] is None and row["data"].get("provider") == "python"
    )


def parse(path, raw):
    if not path.endswith(".md"):
        return {"kind": "asset"}
    _, meta, body = split(raw.decode("utf8"))
    # index/log are bundle control documents, not entities unless they opt in
    # with a type. Plain Markdown without a type is a non-searchable asset.
    kind = {"index.md": "index", "log.md": "log"}.get(
        PurePosixPath(path).name, "concept" if meta.get("type") else "other"
    )
    searchable = bool(meta.get("type"))
    links = resources(meta)
    for token in MarkdownIt().parse(body):
        for child in token.children or []:
            if child.type in ("link_open", "image"):
                links.append(child.attrGet("href") or child.attrGet("src") or "")
    return {
        "kind": kind,
        "searchable": searchable,
        "meta": meta,
        "links": [{"href": h, "target": resolve(path, h)} for h in links],
    }


# The child reserves stdout for the result: descriptor 1 becomes stderr, so
# print(), native libraries and spawned processes cannot corrupt it. -P keeps
# the runner's own imports on the standard library; the entity then runs as a
# fresh module with the project root first on sys.path, so it imports project
# helpers like any script of the project. Its bytes come from stdin: the
# Store-verified content of the registered revision. The limits travel with the
# call, so the parent never receives more than one bounded result.
RUNNER = """
import datetime
import json
import os
import sys
import traceback
import types

path, (context, params, limits) = sys.argv[1], json.loads(sys.argv[2])
module = types.ModuleType("factbase_entity")
module.__file__ = path
sys.modules[module.__name__] = module
sys.argv = [path]
sys.path.insert(0, context["project"])


def jsonable(value):
    if isinstance(value, (datetime.date, datetime.time)):
        return value.isoformat()
    if isinstance(value, (set, frozenset)):
        return sorted(value, key=str)
    return str(value)


out, status = os.dup(1), 0
os.dup2(2, 1)
sys.stdout = sys.stderr
try:
    exec(compile(sys.stdin.buffer.read(), path, "exec"), module.__dict__)
    get = getattr(module, "get", None)
    if not callable(get):
        raise TypeError("python entity needs get(context, params)")
    result = get(context, params)
    if not isinstance(result, dict):
        result = {"data": result}
    max_rows, max_bytes = limits
    rows = result.get("rows")
    if isinstance(rows, list) and len(rows) > max_rows:
        result = {**result, "rows": rows[:max_rows], "truncated": True}
    body = '{"data": ' + json.dumps(result, ensure_ascii=False, default=jsonable, allow_nan=False) + "}"
    if len(body.encode("utf8")) > max_bytes:
        raise ValueError(f"result exceeds max_bytes={max_bytes}")
except BaseException as exc:
    traceback.print_exc()
    body = json.dumps({"error": f"{type(exc).__name__}: {exc}"})
    status = 1
sys.stderr.flush()
with os.fdopen(out, "wb") as result:
    result.write(body.encode("utf8"))
os._exit(status)
"""


def read_python(
    store, row, *, params=None, timeout=10, max_rows=1000, max_bytes=1_000_000
):
    """Run a registered Python entity once in a fresh interpreter.

    Only the Store-verified bytes of the registered revision are executed. This
    is a local trust boundary, not a sandbox: the limits bound waiting time and
    disclosure, they do not isolate the entity's code.
    """
    require(params is None or isinstance(params, dict), "params must be a JSON object")
    context = {"id": row["id"], "project": str(store.root)}
    call = json.dumps([context, params or {}, (max_rows, max_bytes)])
    try:
        process = subprocess.run(
            [sys.executable, "-P", "-c", RUNNER, str(store.asset(row["path"])), call],
            input=store.resource(row),
            stdout=subprocess.PIPE,
            cwd=store.root,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError(f"provider {row['id']} timeout after {timeout}s") from exc
    try:
        value = json.loads(process.stdout)
    except ValueError:
        value = None
    if not isinstance(value, dict) or "data" not in value:
        error = value.get("error") if isinstance(value, dict) else None
        raise RuntimeError(
            f"provider {row['id']} failed: "
            + str(error or f"exit code {process.returncode}")
        )
    return value["data"]


def ref(id, rev=None, *, namespace=None, path=None):
    """Format the stable Agent-facing resource reference."""
    if namespace is not None or path is not None:
        require(isinstance(namespace, str) and namespace, "namespace required")
        require(
            isinstance(path, str) and path and not path.startswith("/"), "path required"
        )
        value = "factbase://" + namespace.rstrip("/") + "/" + path
        return value + (f"#{rev}" if rev is not None else "")
    require(isinstance(id, str) and id, "resource ID required")
    require(
        rev is None or (isinstance(rev, int) and rev > 0), "invalid factbase revision"
    )
    return "factbase://" + id + (f"#{rev}" if rev is not None else "")


def parse_ref(value):
    """Parse a factbase:// reference without exposing filesystem URLs."""
    uri = urlsplit(value)
    require(uri.scheme == "factbase" and uri.netloc, "invalid factbase reference")
    rev = uri.fragment
    require(not rev or re.fullmatch(r"[1-9]\d*", rev), "invalid factbase revision")
    return (uri.netloc + uri.path).lstrip("/"), int(rev) if rev else None


def status(x):
    m = x.get("meta", {})
    v = m.get("verified") or []
    tier = 0
    fresh = "unknown"
    for e in v if isinstance(v, list) else [v]:
        try:
            if instant(e["at"]) >= instant(
                (m.get("generated") or {}).get("at", "0001-01-01")
            ):
                tier = max(tier, 2 if e["by"].startswith("human:") else 1)
        except (KeyError, ValueError, TypeError, AttributeError):
            continue
    if m.get("stale_after") not in (None, ""):
        try:
            fresh = (
                "stale"
                if instant(m["stale_after"])
                <= datetime.now(UTC).isoformat(timespec="microseconds")
                else "fresh"
            )
        except (ValueError, TypeError, AttributeError):
            fresh = "malformed"
    return dict(
        x,
        trust=["unverified", "machine-confirmed", "human-reviewed"][tier],
        freshness=fresh,
    )
