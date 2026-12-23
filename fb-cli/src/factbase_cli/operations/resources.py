"""Grouped resources operations."""

import json
from base64 import b64encode
from pathlib import Path
from types import SimpleNamespace

from ..integrations import documents, okf
from ..integrations.rdf import export as rdf_export
from ..projections import catalog, navigation
from ..reasoning.fel import Engine
from ..reasoning.graph import active, edges
from ..records import dump, number, require, uid
from ..runtime.dispatch import operation
from .helpers import bundle_file, register, save


class ResourcesOperations:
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
