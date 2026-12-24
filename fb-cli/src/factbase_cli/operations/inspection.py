"""Grouped inspection operations."""

import difflib
import hashlib
import json
from datetime import UTC, datetime

from ..integrations import okf, templates
from ..projections import navigation
from ..projections.views import knowledge, project, revision_summary
from ..reasoning import ontology
from ..reasoning.fel import Engine, markdown_body
from ..reasoning.graph import active, edges
from ..reasoning.rules import audit_graph
from ..records import dump, require
from ..runtime.dispatch import operation
from ..store import Store, content, markdown
from .helpers import validate


class InspectionOperations:
    @operation()
    def describe(self, id: str, *, rev: int | None = None, as_of: str | None = None):
        """Read the exact type and inherited definitions bound to a revision."""
        row = self.get(id, rev)
        if not row["type_rev"]:
            return []
        return [
            revision_summary(rule)
            for rule in ontology.definitions(self, row["type"], row["type_rev"])
        ]

    @operation()
    def read(
        self,
        id: str,
        *,
        field: str | None = None,
        page: int | None = None,
        line: int | None = None,
        count: int | None = None,
        rev: int | None = None,
        as_of: str | None = None,
        raw: bool = False,
        trace: bool = False,
        direction: str = "both",
        relation: str | None = None,
        kind: str | None = None,
        depth: int = 1,
        limit: int = 20,
        budget: int = 100,
        expand: bool = False,
        diagnostics: bool = False,
        view: str | None = None,
        format: str = "json",
        params: dict | None = None,
        timeout: int = 10,
        max_rows: int = 1000,
        max_bytes: int = 1_000_000,
    ):
        """Read ID, path or @ID#REV; line/page are one-based, count controls excerpts. A live read of a Python entity runs `get(context, params)` under `timeout`, `max_rows` and `max_bytes`; `raw`, `rev` or `as_of` never run it."""
        virtual = id.removeprefix("/")
        item = navigation.virtual_item(self, id)
        if item:
            if item["field"]:
                require(field in (None, item["field"]), "field mismatch")
                field = item["field"]
            if virtual.startswith("views/"):
                view = virtual.split("/")[1]
            id = item["ref"] if "/@" in virtual else item["id"]
        id, rev = navigation.resolve(self, id, rev)
        provider = self.get(id, rev=rev)
        live = okf.is_python(provider) and rev is None and as_of is None and not raw
        require(
            params is None or live,
            "params applies only to a live read of a Python entity",
        )
        if live:
            # Only a live read runs the entity; revisions, snapshots and raw
            # reads return the stored registration. Safe mode refuses, because
            # the entity is project code.
            require(
                not self.safe,
                "python entity execution is skipped by --safe; add --raw for the stored registration",
            )
            result = okf.read_python(
                self,
                provider,
                params=params,
                timeout=timeout,
                max_rows=max_rows,
                max_bytes=max_bytes,
            )
            return {
                "id": id,
                "ref": okf.ref(id, provider["rev"]),
                "name": provider["name"],
                "type": provider["type"],
                "url": provider["path"],
                "refreshed_at": datetime.now(UTC).isoformat(),
                "data": result,
            }
        if any(x is not None for x in (field, page, line, count)):
            return navigation.excerpt(
                self,
                self.get(id, rev),
                field,
                page,
                1 if line is None else line,
                50 if count is None else count,
            )
        return knowledge(
            self,
            id,
            rev=rev,
            raw=raw,
            trace=trace,
            direction=direction,
            relation=relation,
            kind=kind,
            depth=depth,
            limit=limit,
            budget=budget,
            expand=expand,
            diagnostics=diagnostics,
            view=view,
            format=format,
        )

    @operation()
    def resolve(self, name: str, *, as_of: str | None = None):
        """List all exact name and alias matches with stable ID and revision."""
        aliases = {
            e.target
            for e in edges(self, [])
            if e.relation == "alias" and self.rows.get(e.source, {}).get("name") == name
        }
        return [
            {k: r[k] for k in ("id", "name", "type", "rev")}
            for r in active(self)
            if not r["data"].get("implicit")
            and (
                r["id"] in aliases
                or r["name"] == name
                or name in ontology.aliases(r)
            )
        ]

    @operation()
    def log(self, id: str, *, as_of: str | None = None):
        """List immutable revisions including tombstones."""
        if not id.startswith("auto:"):
            self.get(id, deleted=True)
        return [revision_summary(row) for row in self.history(id)]

    @operation(public=False)
    def diff(self, id: str, left: int, right: int):
        """Compare content and metadata of two revisions."""

        def lines(n):
            return json.dumps(
                revision_summary(self.get(id, n, True)), indent=2, ensure_ascii=False
            ).splitlines()

        return list(difflib.unified_diff(lines(left), lines(right), lineterm=""))

    @operation("write", public=False)
    def snapshot(self, name: str):
        """Name the last committed sequence."""
        require(name.strip(), "empty name")
        self.db.execute("insert into snapshots values(?,?)", (name, self.cutoff))
        self.db.execute(
            "create table if not exists snapshot_components(name text primary key, versions text not null)"
        )
        self.db.execute(
            "insert into snapshot_components values(?,?)",
            (name, dump(self.app.versions())),
        )
        return {"name": name, "seq": self.cutoff}

    @operation(public=False)
    def present(
        self,
        id: str,
        *,
        channel: str = "output",
        template: str | None = None,
        view: str = "overview",
        as_of: str | None = None,
    ):
        """Render a snapshot projection using output or context data templates."""
        key, rev = navigation.resolve(self, id)
        result = knowledge(
            self,
            key,
            rev=rev,
            trace=channel == "context" or view == "evidence",
            expand=view in ("table", "dependencies"),
        )
        projection = project(self, result, view, "json")
        return templates.present(self, result, projection, channel, template)

    @operation()
    def validate(self, id: str, *, kind: str | None = None):
        errors = []
        row = next((r for r in active(self) if r["id"] == id), None)
        if row is None:
            errors.append({"field": "id", "message": "unknown object"})
        elif kind and row["data"].get("kind") != kind:
            errors.append({"field": "kind", "message": "unexpected kind"})
        return {"valid": not errors, "errors": errors}

    @operation()
    def eval(self, expression: str, *, as_of: str | None = None):
        """Evaluate one FEL expression with provenance."""
        engine = Engine(self)
        v = engine.compute(expression)
        return {
            "value": v.show(),
            "unit": v.unit,
            "period": v.period,
            "dimensions": v.dimensions,
            "trace": engine.trace,
            "components": engine.components,
        }

    @operation()
    def render(self, id: str, *, rev: int | None = None, as_of: str | None = None):
        """Compute Markdown without modifying source."""
        result = knowledge(self, id, rev=rev, trace=True, tolerant=False)
        return {
            "body": result.entity.content.value,
            "values": result.context.get("values", {}),
            "trace": result.provenance["trace"],
        }

    @operation()
    def check(self, *, as_of: str | None = None):
        """Audit integrity, references, citations, formulas and document drift."""
        errors = []
        if self.db.execute("pragma integrity_check").fetchone() != ("ok",):
            errors.append("database integrity")
        links = []
        try:
            links = edges(self, errors, ontology.audit(self, errors))
            audit_graph(self, links)
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            errors.append(str(exc))
        for e in links:
            try:
                self.get(e.source, e.source_pin or None)
                self.get(e.target, e.pin or None)
            except ValueError as exc:
                errors.append(str(exc))
        for row in active(self):
            try:
                ontology.hold(self, row)
            except (ValueError, TypeError, KeyError) as exc:
                errors.append(str(exc))
            try:
                validate(self, row["data"])
                engine = Engine(self)
                if markdown_body(row) is not None:
                    knowledge(self, row["id"], tolerant=False)
                if row["data"].get("kind") == "formula" or "expression" in row["data"]:
                    engine.compute("@" + row["id"] + ".value")
                if row["path"] and row["body"] is None:
                    if as_of:
                        Store(self.root, self.actor).resource(row)
                    else:
                        require(
                            hashlib.sha256(
                                self.asset(row["path"]).read_bytes()
                            ).hexdigest()
                            == row["sha256"],
                            "resource drift",
                        )
                elif not as_of and row["path"]:
                    require(
                        content(self.asset(row["path"])) == markdown(row),
                        "document drift",
                    )
            except (ValueError, ArithmeticError, KeyError, TypeError, OSError) as exc:
                errors.append(f"{row['id']}: {exc}")
        warnings = []
        try:
            warnings = navigation.taxonomy(self, links)[-1]
        except ValueError as exc:
            errors.append(str(exc))
        return {"ok": not errors, "errors": sorted(set(errors)), "warnings": warnings}
