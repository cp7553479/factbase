import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from .ledger import instant, require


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


def parse(path, raw):
    from markdown_it import MarkdownIt
    from ruamel.yaml import YAML

    if not path.endswith(".md"):
        return {"kind": "asset"}
    text = raw.decode("utf8").replace("\r\n", "\n")
    meta = {}
    body = text
    if text.startswith("---\n"):
        parts = re.split("^---$", text, 2, flags=re.MULTILINE)
        require(len(parts) == 3, "unterminated header " + path)
        meta = YAML(typ="safe", pure=True).load(parts[1]) or {}
        body = parts[2]
        require(isinstance(meta, dict), "invalid mapping")
    kind = {"index.md": "index", "log.md": "log"}.get(
        PurePosixPath(path).name, "concept" if meta.get("type") else "other"
    )
    links = []
    for token in MarkdownIt().parse(body):
        for child in token.children or []:
            if child.type in ("link_open", "image"):
                links.append(child.attrGet("href") or child.attrGet("src") or "")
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
    return {
        "kind": kind,
        "meta": meta,
        "links": [{"href": h, "target": resolve(path, h)} for h in links],
    }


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


def ingest(db, root):
    require(root.is_dir() and not root.is_symlink(), "invalid root")
    count = 0
    bundle = root.resolve().name

    def fail(e):
        raise e

    for base, dirs, files in os.walk(root, onerror=fail):
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for name in dirs + files:
            if name.startswith("."):
                continue
            p = Path(base) / name
            require(not p.is_symlink(), "symlink rejected")
            if p.is_dir():
                continue
            require(p.is_file(), "not regular")
            path = p.relative_to(root).as_posix()
            raw = p.read_bytes()
            count += 1
            old = db.execute(
                "select raw from files where bundle=? and path=?", (bundle, path)
            ).fetchone()
            if old:
                require(old[0] == raw, "changed bundle: use a new directory name")
            else:
                db.execute(
                    "insert into files values(?,?,?,?)",
                    (
                        bundle,
                        path,
                        raw,
                        json.dumps(parse(path, raw), default=str, allow_nan=False),
                    ),
                )
    require(
        count
        and count
        == db.execute(
            "select count(*) from files where bundle=?", (bundle,)
        ).fetchone()[0],
        "empty or incomplete bundle",
    )
    return {"bundle": bundle, "files": count}


def publish(ledger, out):
    """Write a current snapshot, never interpreting record IDs as paths."""
    from .ledger import refs, uid

    out.mkdir()
    count = 0
    with (out / "index.md").open("x", encoding="utf8") as index:
        index.write('---\nokf_version: "0.3"\n---\n# Factbase\n\n')
        for record in ledger.query():
            name = uid(record["id"]) + ".md"
            deps = refs(record) + [record[k] for k in ("s", "target") if k in record]
            meta = {"type": record["kind"], "title": record["id"], "factbase": record}
            if record.get("evidence"):
                meta["sources"] = [
                    {"resource": uid(i) + ".md"} for i in record["evidence"]
                ]
            with (out / name).open("x", encoding="utf8") as doc:
                doc.write(
                    "---\n" + json.dumps(meta) + "\n---\n# " + record["kind"] + "\n\n"
                )
                for i in deps:
                    doc.write(f"- [Reference]({uid(i)}.md)\n")
            count += 1
            index.write(f"- [{record['kind']} {count}]({name})\n")
    return count


def export(db, bundle, out):
    rows = db.execute("select path,raw from files where bundle=?", (bundle,)).fetchall()
    require(rows, "unknown bundle")
    out.mkdir()
    for path, data in rows:
        p = out / path
        require(
            p.resolve().is_relative_to(out.resolve())
            and all(not a.startswith(".") for a in Path(path).parts)
            and not Path(path).is_absolute(),
            "unsafe output",
        )
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("xb") as f:
            f.write(data)
    return len(rows)
