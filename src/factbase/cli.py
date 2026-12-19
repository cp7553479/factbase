import argparse
import json
import shutil
import sqlite3
import sys
import tempfile
from collections import deque
from decimal import Inexact, localcontext
from pathlib import Path

from . import okf
from .ledger import SCHEMA, Ledger, conflicts, dump, instant, number, require

COMMANDS = {
    "init": "",
    "doctor": "",
    "put": "record",
    "batch": "file",
    "migrate": "file",
    "query": "",
    "import": "file url",
    "search": "phrase",
    "extract": "",
    "calc": "id",
    "trace": "id",
    "path": "id dest",
    "verify": "id other tolerance",
    "conflicts": "",
    "diff": "since until",
    "backup": "file",
    "restore": "file",
    "ingest": "folder",
    "export": "bundle folder",
    "catalog": "bundle",
    "publish": "folder",
}


def parse():
    p = argparse.ArgumentParser(
        description="Local evidence ledger. JSON output; timestamps in ISO 8601."
    )
    p.add_argument("--project", type=Path, help="explicit project directory")
    p.add_argument("--as-of", help="recorded time cutoff for ledger reads")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name, fields in COMMANDS.items():
        q = sub.add_parser(name)
        for f in fields.split():
            q.add_argument(f, type=Path if f in ("file", "folder") else str)
        if name == "extract":
            mode = q.add_mutually_exclusive_group(required=True)
            mode.add_argument("phrase", nargs="?", help="save matching text evidence")
            mode.add_argument(
                "--pdf",
                type=Path,
                help="preview a local text PDF (requires factbase[pdf])",
            )
            q.add_argument(
                "--mapping",
                type=Path,
                help="trusted YAML rules (default: .factbase/mapping.yaml)",
            )
            q.add_argument(
                "--source", help="original URI; defaults to the local file URI"
            )
            q.add_argument(
                "--pages",
                action="store_true",
                help="inspect layout text without mapping or writes",
            )
            q.add_argument(
                "--apply",
                metavar="DIGEST",
                help="atomically import the reviewed PDF preview",
            )
        if name == "query":
            for f in ("id", "kind", "s", "p", "target", "valid", "known"):
                q.add_argument("--" + f)
            q.add_argument("--history", action="store_true")
        if name in ("trace", "path"):
            q.add_argument("--reverse", action="store_true")
    args = p.parse_args()
    if args.cmd == "extract":
        if not args.pdf and (args.mapping or args.source or args.pages or args.apply):
            p.error("PDF options require --pdf")
        if args.pages and (args.mapping or args.apply):
            p.error("--pages is inspection only")
    return args


def check(db):
    require(
        db.execute("pragma user_version").fetchone() == (1,), "unsupported database"
    )
    db.execute("select n,id,data from events limit 0")
    require(
        db.execute("pragma integrity_check").fetchone() == ("ok",), "corrupt database"
    )


def init(folder, source):
    folder.parent.mkdir(parents=True, exist_ok=True)
    require(not folder.exists(), "project already exists")
    stage = Path(tempfile.mkdtemp(dir=folder.parent))
    try:
        db = sqlite3.connect(stage / "facts.sqlite")
        try:
            if source:
                require(source.is_file(), "missing backup")
                src = sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)
                try:
                    src.backup(db)
                finally:
                    src.close()
            else:
                db.executescript(SCHEMA)
            check(db)
        finally:
            db.close()
        (stage / "config.yaml").write_text("schema: 1\n")
        stage.rename(folder)
    finally:
        if stage.exists():
            shutil.rmtree(stage)
    return str(folder)


def dispatch(a, l):
    c = a.cmd
    db = l.db
    if c == "doctor":
        check(db)
        return {
            "ok": True,
            "database": db.execute("pragma database_list").fetchone()[2],
            "events": db.execute("select count(*) from events").fetchone()[0],
        }
    if c == "put":
        return l.put(json.loads(a.record))
    if c in ("batch", "migrate"):
        n = 0
        with a.file.open(encoding="utf8") as f:
            for n, line in enumerate(f, 1):
                try:
                    l.put(json.loads(line), c == "migrate")
                except Exception as e:
                    raise ValueError(f"line {n}: {e}") from e
        if c == "migrate":
            for x in l.query():
                l.validate(x)
        return {"processed": n}
    if c == "query":
        return list(
            l.query(
                a.history,
                a.valid,
                a.known,
                id=a.id,
                k=a.kind,
                s=a.s,
                p=a.p,
                target=a.target,
            )
        )
    if c == "diff":
        return [
            x
            for x in Ledger(db, a.until).query(history=True)
            if x["recorded"] > instant(a.since)
        ]
    if c == "conflicts":
        return list(conflicts(l))
    if c == "calc":
        v, u, p, basis = l.calc(a.id)
        return {
            "subject": basis[0],
            "qualifiers": basis[1],
            "value": str(v),
            "dimensions": u,
            "period": p,
            "kind": "inference",
            "trace": l.trace(a.id),
        }
    if c == "verify":
        v, u, p, left = l.calc(a.id)
        w, t, q, right = l.calc(a.other)
        require(dump(left) == dump(right), "subject, scope or validity mismatch")
        tol = number(a.tolerance)
        require((u, p) == (t, q) and tol >= 0, "incompatible quantities or tolerance")
        with localcontext() as ctx:
            ctx.prec = 128
            ctx.traps[Inexact] = True
            delta = abs(v - w)
            return {"ok": delta <= tol, "delta": str(delta)}
    if c == "trace":
        return l.trace(a.id, a.reverse)
    if c == "path":
        todo = deque([[a.id]])
        seen = set()
        l.get(a.id, "entity")
        l.get(a.dest, "entity")
        while todo:
            path = todo.popleft()
            i = path[-1]
            if i == a.dest:
                return path
            if i in seen:
                continue
            seen.add(i)
            filters = {"target": i} if a.reverse else {"s": i}
            for x in l.query(edges_only=True, **filters):
                todo.append(path + [x["id"], x["s" if a.reverse else "target"]])
        return []
    if c == "import":
        return l.put(
            {
                "kind": "document",
                "text": a.file.read_text(encoding="utf8"),
                "url": a.url,
            }
        )
    if c in ("search", "extract"):
        require(a.phrase, "empty search")
        out = []
        for d in l.query(k="document"):
            text = d["text"]
            pos = text.find(a.phrase)
            while pos >= 0:
                h = {
                    "kind": "evidence",
                    "source": d["id"],
                    "url": d["url"],
                    "offset": pos,
                    "quote": a.phrase,
                }
                if c == "extract":
                    l.put(h)
                out.append(
                    dict(h, context=text[max(0, pos - 60) : pos + len(a.phrase) + 60])
                )
                pos = text.find(a.phrase, pos + len(a.phrase))
        return out
    if c == "ingest":
        return okf.ingest(db, a.folder)
    if c == "export":
        return okf.export(db, a.bundle, a.folder)
    if c == "publish":
        return okf.publish(l, a.folder)
    if c == "catalog":
        return [
            dict(okf.status(json.loads(m)), path=p)
            for p, m in db.execute(
                "select path,meta from files where bundle=? order by path", (a.bundle,)
            )
        ]
    raise ValueError("unknown command")


def run(a):
    cwd = Path.cwd()
    root = a.project
    if not root:
        root = (
            cwd
            if a.cmd in ("init", "restore")
            else next(
                (p for p in (cwd, *cwd.parents) if (p / ".factbase").exists()), None
            )
        )
    require(root, "no project")
    folder = root.resolve() / ".factbase"
    file = folder / "facts.sqlite"
    if a.cmd in ("init", "restore"):
        return init(folder, getattr(a, "file", None))
    require(
        not folder.is_symlink()
        and not file.is_symlink()
        and file.is_file()
        and (folder / "config.yaml").read_text().strip() == "schema: 1",
        "invalid project",
    )
    db = sqlite3.connect(file.resolve().as_uri() + "?mode=rw", uri=True, timeout=60)
    try:
        db.execute("pragma trusted_schema=off")
        require(db.execute("pragma user_version").fetchone() == (1,), "schema mismatch")
        if a.cmd == "backup":
            a.file.touch(exist_ok=False)
            dst = sqlite3.connect(a.file)
            try:
                db.backup(dst)
                check(dst)
            finally:
                dst.close()
            return str(a.file)
        pdf = a.cmd == "extract" and a.pdf
        write = a.cmd in ("put", "batch", "migrate", "import", "extract", "ingest")
        if pdf:
            from .documents import prepare

            require(not a.as_of, "unsupported cutoff")
            preview, records = prepare(a, folder)
            if not a.apply:
                return preview
            require(
                a.apply == preview["digest"],
                "PDF, source or mapping changed; review again",
            )
        require(
            not a.as_of
            or (not write and a.cmd not in ("catalog", "export", "diff", "doctor")),
            "unsupported cutoff",
        )
        with db:
            db.execute("begin immediate" if write else "begin")
            if pdf:
                ledger = Ledger(db)
                for record in records:
                    if record["kind"] == "entity" and next(
                        ledger.query(id=record["id"]), None
                    ):
                        ledger.get(record["id"], "entity")
                    else:
                        ledger.put(record)
                return {"digest": a.apply, "claims": len(preview["candidates"])}
            return dispatch(a, Ledger(db, a.as_of))
    finally:
        db.close()


def main():
    try:
        a = parse()
        result = run(a)
        print(dump(result))
        if a.cmd == "verify" and not result["ok"]:
            sys.exit(1)
    except Exception as e:  # noqa: BLE001 - CLI boundary maps library errors to JSON
        print(dump({"error": str(e) or type(e).__name__}), file=sys.stderr)
        sys.exit(2)
