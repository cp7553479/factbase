"""Grouped inspection operations."""

import difflib
import hashlib
import json
from datetime import UTC, datetime

from ..entity import Entity
from ..integrations import okf, templates
from ..projections import navigation, triples
from ..projections.views import knowledge, project, public, revision_summary
from ..reasoning import ontology
from ..reasoning.fel import Engine, markdown_body
from ..reasoning.graph import active, edges
from ..reasoning.rules import audit_graph
from ..records import dump, integer_in, require
from ..runtime.dispatch import operation
from ..store import content, markdown
from .helpers import validate

_NO_PARAMS = {}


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
        offset: int = 0,
        limit: int = 20,
        budget: int = 100,
        expand: bool = False,
        diagnostics: bool = False,
        view: str | None = None,
        format: str = "json",
        params: dict = _NO_PARAMS,
        timeout: int = 10,
        max_rows: int = 1000,
        max_bytes: int = 1_000_000,
    ):
        """Read content and direct relations by ID, path or @ID#REV. Use expand for neighbors or line/page for excerpts. Live Python reads run get(context, params) with a JSON object. Use raw for stored views, trace or diagnostics."""
        require(isinstance(params, dict), "params must be a JSON object")
        require(integer_in(max_rows, 0), "max_rows must be a nonnegative integer")
        require(integer_in(max_bytes, 1), "max_bytes must be a positive integer")
        require(integer_in(timeout, 1), "timeout must be a positive integer")
        require(all(isinstance(flag, bool) for flag in (raw, trace, expand, diagnostics)), "expected boolean read flags")
        id, rev, selected_field, selected_view = navigation.select(self, id, rev)
        if selected_field is not None:
            require(field in (None, selected_field), "field mismatch")
            field = selected_field
        if selected_view is not None:
            require(view in (None, selected_view), "view mismatch")
            view = selected_view
        row = self.get(id, rev)
        excerpt = any(x is not None for x in (field, page, line, count))
        live = okf.is_python(row) and rev is None and not (self.historical or raw or excerpt)
        require(
            params is _NO_PARAMS or live,
            "params applies only to a live read of a Python entity",
        )
        if live or excerpt:
            require(view is None and not trace and not diagnostics, "view, trace and diagnostics require a stored node read")
            require(format in ("json", "text"), "invalid format for live read or excerpt: use json or text")
        if live:
            require(
                not self.safe,
                "python entity execution is skipped by --safe; add --raw for the stored registration",
            )
            links, neighbors, details = triples.direct(
                self,
                id,
                direction,
                relation,
                kind,
                offset,
                limit,
                budget,
                expand,
            )
            result = okf.read_python(
                self,
                row,
                params=params,
                timeout=timeout,
                max_rows=max_rows,
                max_bytes=max_bytes,
            )
            return {
                "id": id,
                "ref": okf.ref(id, row["rev"]),
                "name": row["name"],
                "type": row["type"],
                "url": row["path"],
                "refreshed_at": datetime.now(UTC).isoformat(),
                "data": result,
                "relations": links,
                "entities": [public(Entity.from_row(n)) for n in neighbors],
                "diagnostics": details,
            }
        if excerpt:
            return navigation.excerpt(
                self,
                row,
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
            offset=offset,
            include_relations=True,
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
        return [{k: row[k] for k in ("id", "name", "type", "rev")} for row in navigation.named(self, name)]

    @operation()
    def log(self, id: str, *, as_of: str | None = None):
        """List immutable revisions including tombstones."""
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
        """Check whether an active node exists and optionally matches a stored kind. Returns valid and field errors."""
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
        rows = active(self)
        links = edges(self, rows, errors)
        audit_graph(self, links, errors)
        for row in rows:
            try:
                ontology.check(self, row)
                ontology.scalar(self, row["id"], ontology.properties(row))
            except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
                errors.append(str(exc))
            try:
                validate(self, row["data"])
                engine = Engine(self)
                if markdown_body(row) is not None:
                    knowledge(self, row["id"], tolerant=False)
                if row["data"].get("kind") == "formula" or "expression" in row["data"]:
                    engine.compute("@" + row["id"] + ".value")
                if row["path"] and row["body"] is None:
                    if self.historical:
                        self.resource(row)
                    else:
                        require(
                            hashlib.sha256(
                                self.asset(row["path"]).read_bytes()
                            ).hexdigest()
                            == row["sha256"],
                            "resource drift",
                        )
                elif not self.historical and row["path"]:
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
