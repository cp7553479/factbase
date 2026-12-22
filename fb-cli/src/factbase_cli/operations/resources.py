"""Grouped resources operations."""

import hashlib
import json
import re
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from ..integrations import documents, okf
from ..integrations.rdf import export as rdf_export
from ..projections import catalog, navigation
from ..reasoning.fel import Engine
from ..reasoning.graph import active, edges
from ..records import dump, number, require, uid
from ..runtime.dispatch import operation
from ..store import ID, content
from .helpers import bundle_file, register, save


class ResourcesOperations:
    @operation("write", entity_write=True)
    def resource(
        self,
        path: str,
        *,
        id: str | None = None,
        expected: int = 0,
        media_type: str | None = None,
        representation_kind: str | None = None,
        derived_from: str | None = None,
        locator: str | None = None,
    ):
        """Register an existing project file or identify a moved resource."""
        if locator is None:
            locator = {}
        elif isinstance(locator, str):
            locator = json.loads(locator)
        self.local(path)
        require(not path.endswith(".md"), "use sync for Markdown")
        return register(
            self,
            path,
            id,
            expected=expected,
            media_type=media_type,
            representation_kind=representation_kind,
            derived_from=derived_from,
            locator=locator,
        )

    @operation()
    def fetch(
        self,
        id: str,
        *,
        rev: int | None = None,
        as_of: str | None = None,
        max_bytes: int | None = None,
    ):
        """Read hash-verified resource bytes as base64."""
        row = self.get(id, rev)
        require(row["path"], "file required")
        raw = self.resource(row)
        require(
            max_bytes is None or (type(max_bytes) is int and max_bytes >= 0),
            "max_bytes must be non-negative",
        )
        require(
            max_bytes is None or len(raw) <= max_bytes,
            "fetch budget exceeded; increase max_bytes",
        )
        return {
            "sha256": row["sha256"],
            "media_type": row["data"].get("media_type"),
            "representation_kind": row["data"].get("representation_kind"),
            "locator": row["data"].get("locator"),
            "derived_from": row["data"].get("derived_from"),
            "base64": b64encode(raw).decode(),
        }

    @operation("write")
    def reindex(self):
        """Rebuild the SQLite document path index without changing any revision."""
        self.db.execute("REINDEX document_paths")
        backend = catalog.rebuild(self)
        errors = []
        rebuilt = [e.id for e in edges(self, errors) if e.origin == "automatic"]
        return {
            "automatic": len(rebuilt),
            "index": backend,
            "digest": uid(rebuilt),
            "missing": errors,
            "documents": sum(bool(r["path"]) for r in active(self)),
            "seq": self.cutoff,
        }

    @operation("write")
    def sync(self, *, directory: str = "."):
        """Sync Markdown, images, PDF and registered files; report missing paths."""
        root = self.root if directory == "." else self.local(directory)
        require(root.is_dir(), "invalid directory")
        found = {}
        paths = {r["path"]: r["id"] for r in active(self) if r["path"]}
        deleted_paths = {r["path"] for r in self.rows.values() if r["deleted"]}
        bundles = {}
        for row in active(self):
            if row["data"].get("kind") == "okf":
                base = self.asset(row["path"]).parents[
                    len(Path(row["data"]["name"]).parts) - 1
                ]
                bundles[base] = row["data"]["bundle"]
        assets = []
        changed = []
        for p in sorted(root.rglob("*")):
            if {".factbase", ".git"} & set(p.relative_to(self.root).parts):
                continue
            name = p.relative_to(self.root).as_posix()
            if p.is_dir() or any(x.startswith(".") for x in Path(name).parts):
                continue
            if "sources" in Path(name).parts:
                # Source material is registered as a raw resource only; it is
                # never promoted into the entity search index.
                if p.suffix.lower()[1:] in {
                    "pdf",
                    "png",
                    "jpeg",
                    "jpg",
                    "gif",
                    "webp",
                    "svg",
                }:
                    assets.append(name)
                continue
            if name not in paths and name in deleted_paths:
                continue
            base = next((parent for parent in p.parents if parent in bundles), None)
            if base and (
                name not in paths or self.rows[paths[name]]["data"].get("kind") == "okf"
            ):
                self.local(name)
                key = bundle_file(
                    self, p, bundles[base], p.relative_to(base).as_posix()
                )
                if self.rows[key]["seq"] > self.cutoff:
                    changed.append(key)
                paths[name] = key
                continue
            if not name.endswith(".md"):
                if name.endswith(".py"):
                    parsed = okf.parse(name, p.read_bytes())
                    if parsed.get("kind") == "python":
                        key = bundle_file(self, p, p.parent.name, p.name)
                        if self.rows[key]["seq"] > self.cutoff:
                            changed.append(key)
                        paths[name] = key
                        continue
                if name in paths or p.suffix.lower()[1:] in {
                    "pdf",
                    "png",
                    "jpeg",
                    "jpg",
                    "gif",
                    "webp",
                    "svg",
                    *self.handlers,
                }:
                    assets.append(name)
                continue
            text = content(self.local(name))
            _, meta, _ = okf.split(text)
            key = meta.get("id", paths.get(name, uuid4().hex))
            require(
                isinstance(key, str) and re.fullmatch(ID, key), "invalid document ID"
            )
            require(key not in found, "duplicate ID: " + key)
            old = self.rows.get(key, {})
            require(
                not old or old.get("path") and not old["deleted"],
                "ID collision: " + key,
            )
            if old and old["path"] != name:
                require(not self.local(old["path"]).exists(), "duplicate ID: " + key)
            require(paths.get(name, key) == key, "path collision: " + name)
            found[key] = (name, text, text)
        for key, (name, text, body) in found.items():
            row = save(
                self,
                key,
                self.rows.get(key, {}).get("data", {}),
                body,
                name,
                external=text,
            )
            if row["seq"] > self.cutoff:
                changed.append(key)
        missing_hashes = {
            r["sha256"]
            for r in active(self)
            if r["path"] and r["body"] is None and not self.asset(r["path"]).exists()
        }
        moving = set()
        for name in assets:
            if missing_hashes and name not in paths:
                digest = hashlib.sha256(self.local(name).read_bytes()).hexdigest()
                if digest in missing_hashes:
                    require(digest not in moving, "ambiguous resource move")
                    moving.add(digest)
            row = register(self, name)
            found[row["id"]] = name
            if row["seq"] > self.cutoff:
                changed.append(row["id"])
        return {
            "changed": changed,
            "missing": [
                p
                for p, k in paths.items()
                if k not in found
                and self.rows[k]["path"] == p
                and not self.asset(p).exists()
            ],
        }

    @operation()
    def glob(
        self,
        pattern: str,
        *,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
    ):
        """Match registered paths; ** spans zero or more directories."""
        return catalog.query(self, "glob", pattern=pattern, offset=offset, limit=limit)

    @operation()
    def ls(
        self,
        path: str = "",
        *,
        depth: int = 1,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
    ):
        """List a virtual directory, default one level."""
        return navigation.browse(self, path, depth, offset, limit)

    @operation()
    def tree(
        self,
        path: str = "",
        *,
        depth: int = 3,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
    ):
        """Browse virtual levels independently of graph traversal budgets."""
        return navigation.browse(self, path, depth, offset, limit)

    @operation("write")
    def pdf(
        self,
        file: str,
        *,
        mapping: str | None = None,
        source: str | None = None,
        pages: bool = False,
        apply: str | None = None,
    ):
        """Inspect PDF pages or review mapped claims before digest approval."""
        preview, records = documents.prepare(
            SimpleNamespace(
                pdf=Path(file),
                mapping=Path(mapping) if mapping else None,
                source=source,
                pages=pages,
            ),
            self.folder,
        )
        if apply:
            require(not pages and apply == preview["digest"], "review digest mismatch")
            pdf_path = self.source_path(file)
            asset = register(self, pdf_path)
            require(asset["sha256"] == preview["sha256"], "PDF changed during review")
            for original in records:
                record = original.copy()
                key = record.pop("id")
                if record["kind"] == "document":
                    record.update(source=asset["id"], source_rev=asset["rev"])
                if key in self.rows:
                    old = self.get(key)["data"]
                    require(
                        {
                            k: v
                            for k, v in old.items()
                            if k not in ("source_rev", "evidence_revs") or k in record
                        }
                        == record
                        or old.get("kind") == record["kind"] == "entity",
                        "ID collision",
                    )
                    continue
                save(self, key, record, None, None)
            for check in preview["checks"]:
                formula, total, tolerance = check["verify"]
                engine = Engine(self)
                delta = engine.compute(f"@{formula}.value - @{total}.value")
                require(abs(delta.value) <= number(tolerance), "PDF check failed")
        return preview

    @operation("write")
    def okf_import(self, directory: str):
        """Import an OKF bundle as versioned source nodes."""
        root = Path(directory)
        require(root.is_dir() and not root.is_symlink(), "invalid bundle")
        keys = []
        for p in sorted(root.rglob("*")):
            name = p.relative_to(root).as_posix()
            if any(x.startswith(".") for x in Path(name).parts):
                continue
            require(not p.is_symlink(), "symlink rejected")
            if p.is_dir():
                continue
            require(p.is_file(), "invalid asset")
            keys.append(bundle_file(self, p, root.resolve().name, name))
        require(keys, "empty bundle")
        return keys

    @operation()
    def okf_catalog(self, bundle: str, *, as_of: str | None = None):
        """Inspect OKF metadata, links, trust and freshness."""
        return [
            dict(okf.status(r["data"]["parsed"]), path=r["data"]["name"], id=r["id"])
            for r in active(self)
            if r["data"].get("kind") == "okf" and r["data"]["bundle"] == bundle
        ]

    @operation()
    def okf_export(
        self, directory: str, *, bundle: str | None = None, as_of: str | None = None
    ):
        """Export an imported bundle byte-for-byte or publish current nodes."""
        out = Path(directory)
        files = {}
        for row in active(self):
            data = row["data"]
            if data.get("implicit"):
                continue
            if bundle:
                if data.get("kind") == "okf" and data["bundle"] == bundle:
                    files[data["name"]] = self.resource(row)
            elif row["path"]:
                name = row["path"]
                if Path(name).is_absolute():
                    name = (
                        data["bundle"] + "/" + data["name"]
                        if data.get("kind") == "okf"
                        else Path(name).name
                    )
                require(name not in files, "duplicate export path")
                files[name] = self.resource(row)
            else:
                meta = {
                    "id": row["id"],
                    "type": data.get("kind", "node"),
                    "title": data.get("title", row["id"]),
                    "factbase": data,
                }
                filename = uid(row["id"]) + ".md"
                require(filename not in files, "duplicate export path")
                files[filename] = (
                    "---\n" + dump(meta) + "\n---\n" + (row["body"] or row["id"])
                ).encode()
        require(files, "nothing to export")
        if not bundle and "index.md" not in files:
            files["index.md"] = (
                '---\nokf_version: "0.3"\n---\n'
                + "".join(f"- [Node]({name})\n" for name in files)
            ).encode()
        for name in files:
            require(
                Path(name).parts
                and not Path(name).is_absolute()
                and all(not x.startswith(".") for x in Path(name).parts),
                "unsafe output",
            )
        out.mkdir()
        for name, raw in files.items():
            p = out / name
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open("xb") as f:
                f.write(raw)
        return len(files)

    @operation()
    def rdf_export(
        self,
        *,
        namespace: str = "https://factbase.local/id/",
        include_body: bool = False,
    ):
        """Export the current snapshot as Turtle with an explicit loss report."""
        return rdf_export(self, namespace=namespace, include_body=include_body)
