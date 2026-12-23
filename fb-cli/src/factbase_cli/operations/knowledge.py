"""Grouped knowledge operations."""

from pathlib import PurePosixPath
from uuid import uuid4

from ..entity import Content, validate_confidence
from ..finance import observation
from ..integrations import okf
from ..projections import navigation
from ..records import require
from ..runtime.dispatch import Transaction, operation
from .helpers import attach, register, save
from .helpers import restore as restore_revision


class KnowledgeOperations:
    @operation("write", entity_write=True)
    def put(
        self,
        name: str,
        type: str,
        content: dict,
        *,
        id: str | None = None,
        expected: int = 0,
        relations: dict | None = None,
        evidence: list | None = None,
        confidence: str | None = None,
    ):
        """Save Content as JSON with value or expression; use strings for exact decimals."""
        require(name.strip() and isinstance(content, dict), "invalid entity")
        validate_confidence(confidence)
        key = uuid4().hex if id is None else id
        c = Content(**content)
        data = dict(c.value) if c.value_type == "record" else {}
        attach(data, evidence)
        require(
            not (
                set(data)
                & {
                    "title",
                    "type",
                    "value_type",
                    "content_format",
                    "_ends",
                    "_fields",
                    "relations",
                    "expression",
                    "confidence",
                }
            ),
            "reserved content field",
        )
        data.update(
            title=name,
            type=type,
            relations=relations or {},
            value_type=c.value_type,
        )
        if c.format and not c.path:
            data["content_format"] = c.format
        if confidence is not None:
            data["confidence"] = str(confidence)
        if type in ("type", "formula", "evidence", "predicate"):
            data["kind"] = type
        require(not self.rows.get(key, {}).get("deleted"), "restore first")
        require(
            self.rows.get(key, {}).get("data", {}).get("kind") != "okf",
            "okf bundle member",
        )
        if c.path:
            self.local(c.path)
        if c.path and c.path.endswith(".md"):
            require(isinstance(c.value, str), "expected Markdown text")
            return save(
                self,
                key,
                data,
                c.value,
                c.path,
                expected,
                header=self.rows.get(key, {}).get("header", ""),
            )
        if c.path:
            require(c.value is None and c.expression is None, "use a file reference")
            return register(self, c.path, key, data, expected, c.format)
        if c.expression:
            data["expression"] = c.expression
        elif c.value_type != "record":
            data["value"] = c.value
        return save(self, key, data, None, None, expected)

    @operation("write", entity_write=True)
    def register(
        self,
        path: str,
        *,
        id: str | None = None,
        type: str | None = None,
        expected: int = 0,
    ):
        """Register a declared Python entity file; its declared name and metadata come from the file."""
        row = register(
            self,
            path,
            id or PurePosixPath(path).stem,
            {"type": type} if type else {},
            expected,
        )
        require(okf.is_python(row), "not a declared Python entity: " + path)
        return row

    @operation("write", entity_write=True)
    def observe(
        self,
        name: str,
        subject: str,
        metric: str,
        value: str,
        period: dict,
        currency: str,
        unit: str,
        *,
        accounting_basis: str | None = None,
        precision_policy: dict | None = None,
        as_of: str | None = None,
        source_revision: dict | None = None,
        quality_status: str = "unverified",
        valid_time: str | None = None,
        observed: str | None = None,
        collected: str | None = None,
        fetched: str | None = None,
        state: str | None = None,
        superseded_by: str | None = None,
        dependencies: list | None = None,
        evidence: list | None = None,
        id: str | None = None,
        expected: int = 0,
    ):
        """Create a Decimal financial Observation; no currency or unit conversion is performed."""
        data: dict[str, object] = {
            "kind": "observation",
            "subject": subject,
            "metric": metric,
            "value": value,
            "period": period,
            "currency": currency,
            "unit": unit,
            "quality_status": quality_status,
        }
        if accounting_basis is not None:
            data["accounting_basis"] = accounting_basis
        if precision_policy is not None:
            data["precision_policy"] = precision_policy
        if as_of is not None:
            data["as_of"] = as_of
        if source_revision is not None:
            data["source_revision"] = source_revision
        for key, value_ in (
            ("valid_time", valid_time),
            ("observed", observed),
            ("collected", collected),
            ("fetched", fetched),
            ("state", state),
            ("superseded_by", superseded_by),
            ("dependencies", dependencies),
        ):
            if value_ is not None:
                data[key] = value_
        observation(data)
        attach(data, evidence)
        data.update(title=name, type="Observation", relations={}, value_type="record")
        return save(self, uuid4().hex if id is None else id, data, None, None, expected)

    @operation("write", entity_write=True)
    def derive_observation(
        self,
        name: str,
        expression: str,
        *,
        unit: str = "",
        period: dict | None = None,
        currency: str | None = None,
        id: str | None = None,
        expected: int = 0,
    ):
        """Create a traceable derived result using the existing closed FEL engine."""
        require(expression.strip(), "expression required")
        data = {"kind": "derived", "expression": expression, "unit": unit}
        if period is not None:
            data["period"] = period
        if currency is not None:
            data["currency"] = currency
        data.update(
            title=name, type="DerivedObservation", relations={}, value_type="expression"
        )
        return save(self, uuid4().hex if id is None else id, data, None, None, expected)

    @operation("write", entity_write=True)
    def write(
        self,
        id: str,
        *,
        data: dict | None = None,
        path: str | None = None,
        body: str | None = None,
        expected: int = 0,
        reason: str | None = None,
    ):
        """Replace supplied fields; expected=0 requires creation."""
        if id.startswith("@") or "/" in id or "." in id:
            id, pin = navigation.resolve(self, id)
            require(pin is None or pin == expected, "revision conflict")
        old = self.rows.get(id, {})
        require(
            "_ends" not in old.get("data", {})
            and not {"_fields", "_ends"}.intersection(data or {}),
            "use relate",
        )
        require(not old.get("deleted"), "restore first")
        require(
            old.get("data", {}).get("kind") != "okf", "okf bundle member"
        )
        if old.get("path") and old["body"] is None:
            if path:
                self.local(path)
            require(body is None, "binary resource")
            return register(
                self, path or old["path"], id, data, expected, old["format"]
            )
        return save(
            self,
            id,
            old.get("data", {}) if data is None else data,
            old.get("body") if body is None else body,
            path or old.get("path"),
            expected,
            header=old.get("header", ""),
        )

    @operation("write", entity_write=True)
    def update(
        self, id: str, expected: int, changes: dict, *, reason: str | None = None
    ):
        """Replace only named data/body/path fields and verify the stored revision."""
        require(type(expected) is int and expected > 0, "expected revision required")
        require(
            isinstance(changes, dict)
            and changes
            and changes.keys() <= {"body", "data", "path"}
            and None not in changes.values(),
            "invalid update scope",
        )
        return self.operations["write"].handler(self, id, expected=expected, **changes)

    @operation("write", entity_write=True)
    def delete(self, id: str, *, expected: int = 0):
        """Append a tombstone and remove a clean managed document."""

        r = self.get(id, deleted=True)
        return self.append(
            id,
            r["data"],
            r["body"],
            r["path"],
            True,
            expected,
            header=r["header"],
            meta=r["meta"],
            resource=r,
            binding=r,
        )

    @operation("write", entity_write=True, public=False)
    def restore(self, id: str, rev: int | None = None, *, expected: int = 0):
        """Restore the tombstone or append a selected historical revision."""
        if rev is None:
            r = self.get(id, deleted=True)
            require(r["deleted"], "not deleted")
        else:
            r = self.get(id, rev)
        return restore_revision(self, r, expected)

    @operation("write")
    def apply(self, payload: dict):
        """Apply completed put or relate parameters atomically."""
        require(
            isinstance(payload, dict) and payload.get("operation") in ("put", "relate"),
            "invalid apply payload",
        )
        params = payload.get("params")
        require(
            isinstance(params, dict) and params.get("expected") == 0,
            "apply payload with expected=0 required",
        )
        return Transaction(self, True).call(payload["operation"], **params)

    @operation("write", entity_write=True)
    def edit(
        self,
        id: str,
        old: str,
        new: str,
        expected: int,
        *,
        field: str | None = None,
        reason: str | None = None,
    ):
        """Replace one unique literal in an existing text field or Markdown body."""
        key, pin = navigation.resolve(self, id)
        row = self.get(key)
        require(row["rev"] == expected and pin in (None, expected), "revision conflict")
        field = field or ("body" if row["body"] is not None else "value")
        value = row["body"] if field == "body" else row["data"].get(field)
        position = value.find(old) if isinstance(value, str) and old else -1
        require(
            field not in ("kind", "type", "value_type", "content_format")
            and position >= 0
            and position == value.rfind(old),
            "expected unique text match",
        )
        value = value[:position] + new + value[position + len(old) :]
        if "_ends" in row["data"]:
            require(
                field in row["data"].get("_fields", ("value",)),
                "edit relation content only",
            )
            return save(self, key, {**row["data"], field: value}, None, None, expected)
        changes = (
            {"body": value}
            if field == "body"
            else {"data": dict(row["data"], **{field: value})}
        )
        return self.operations["write"].handler(self, key, expected=expected, **changes)
