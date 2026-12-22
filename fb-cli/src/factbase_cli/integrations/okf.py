import ast
import importlib.util
import json
import re
from concurrent.futures import ThreadPoolExecutor, TimeoutError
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


HEADER = re.compile(r"\A---\r?\n(.*?)^---[ \t]*(?:\r?\n|$)", re.MULTILINE | re.DOTALL)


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


def parse(path, raw):
    if path.endswith(".py"):
        # Metadata is deliberately literal-only: importing a provider during a
        # scan would make search execute arbitrary project code.
        tree = ast.parse(raw.decode("utf8"), filename=path)
        metadata = None
        for node in tree.body:
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id in {"FACTBASE_ENTITY", "ENTITY"}
                for t in node.targets
            ):
                try:
                    value = ast.literal_eval(node.value)
                except (ValueError, TypeError):
                    continue
                if isinstance(value, dict) and isinstance(value.get("id"), str):
                    metadata = value
                    break
        if metadata is None:
            return {"kind": "asset"}
        return {"kind": "python", "meta": metadata, "entry": "get"}
    if not path.endswith(".md"):
        return {"kind": "asset"}
    _, meta, body = split(raw.decode("utf8"))
    # index/log are bundle control documents, not entities unless they opt in
    # with a type.  Plain Markdown remains importable for compatibility but is
    # deliberately marked non-searchable.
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


def read_python(
    path, metadata, *, params=None, timeout=10, max_rows=1000, max_bytes=1_000_000
):
    """Execute an explicitly declared provider only at read time.

    Import and invocation are intentionally outside scanning.  This is a local
    trust boundary, not a sandbox; the limits provide predictable disclosure
    and failure semantics rather than security isolation.
    """
    entry = metadata.get("entry", "get")
    require(entry in {"get", "read"}, "unsupported provider entry")
    module_name = "factbase_provider_" + re.sub(r"\W+", "_", path)
    spec = importlib.util.spec_from_file_location(module_name, path)
    require(spec and spec.loader, "cannot load provider")

    def invoke():
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        fn = getattr(module, entry, None)
        require(callable(fn), f"provider missing {entry}()")
        return fn(**(params or {}))

    try:
        with ThreadPoolExecutor(max_workers=1) as pool:
            value = pool.submit(invoke).result(timeout=timeout)
    except TimeoutError as exc:
        raise TimeoutError(f"provider timeout after {timeout}s") from exc
    except Exception as exc:
        raise RuntimeError(
            f"provider {metadata.get('id', path)} failed: {exc}"
        ) from exc
    result = value if isinstance(value, dict) else {"data": value}
    rows = result.get("rows")
    if isinstance(rows, list) and len(rows) > max_rows:
        result = {**result, "rows": rows[:max_rows], "truncated": True}
    encoded = json.dumps(result, ensure_ascii=False, default=str)
    if len(encoded.encode("utf8")) > max_bytes:
        raise ValueError(f"provider response exceeds max_bytes={max_bytes}")
    return result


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
