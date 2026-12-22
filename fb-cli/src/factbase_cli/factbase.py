import difflib
import getpass
import hashlib
import inspect
import json
import mimetypes
import re
import tomllib
from base64 import b64encode
from copy import copy, deepcopy
from dataclasses import asdict
from datetime import UTC, datetime
from functools import wraps
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from . import catalog, documents, navigation, okf, ontology, templates
from .application import CommittedError, OperationSpec, load
from .contracts import (
    ConnectorRegistry,
    OperationContext,
    PolicyHooks,
    ReviewRecord,
    SQLiteConnector,
)
from .entity import (
    Content,
    Entity,
    KnowledgeObject,
    ObjectRef,
    Relation,
    validate_confidence,
)
from .fel import Engine, markdown_body
from .finance import observation
from .graph import active, edges, walk
from .plugins import load_registry, manifest_from_path, save_registry, validate_manifest
from .rdf import export as rdf_export
from .records import dump, locate, number, require, uid, verify_binding
from .rules import audit_graph, derive
from .semantic import EmbeddingUnavailable, SQLiteVectorIndex
from .store import ID, Store, content, markdown
from .views import KnowledgeResult, knowledge, project, revision_summary, summary


OPERATION_THEMES = {
    "knowledge_write_revision": {"put", "write", "update", "edit", "delete", "recover", "revert", "apply", "observe", "derive-observation", "capture", "import-text", "sync"},
    "read_audit": {"read", "resolve", "describe", "history", "diff", "snapshot", "check", "validate", "render", "present"},
    "search_structured_query": {"search", "query", "discover", "view-schema", "view-query"},
    "relations_evidence": {"link", "unlink", "relate", "cite", "path", "trace", "infer"},
    "formula_reasoning": {"eval", "reason"},
    "ontology_schema": {"vocabulary", "type-define", "type-describe", "type-list", "property-define", "property-describe", "property-list", "relation-define", "relation-describe", "relation-list"},
    "resources_exports": {"resource", "fetch", "ls", "tree", "glob", "pdf", "reindex", "rdf-export", "okf-catalog", "okf-import", "okf-export"},
    "plugins_connectors": {"plugin-list", "plugin-register", "plugin-remove", "connector-describe", "connector-query"},
    "project_contract": {"init", "schema"},
}


def operation_theme(name):
    for theme, names in OPERATION_THEMES.items():
        if name in names:
            return theme
    # Third-party application commands are intentionally outside the curated
    # core map but must remain schema-compatible and discoverable.
    return "extension"


def invoke(store, spec, params):
    if spec.extension:
        return spec.handler(Transaction(store, spec.mode == "write"), **params)
    if "expected" in params:
        expected = params["expected"]
        require(type(expected) is int and expected >= 0, "expected revision required")
    result = spec.handler(store, **params)
    if not spec.entity_write:
        return result
    key = result["id"]
    payload = store.db.execute(
        "select payload from revisions where id=? and rev=?", (key, result["rev"])
    ).fetchone()[0]
    require(
        json.loads(payload) == {k: v for k, v in result.items() if k != "seq"},
        "readback mismatch",
    )
    return knowledge(store, key, raw=True, deleted=result["deleted"])


class Transaction:
    """Public operations on one connection, snapshot and write boundary."""

    def __init__(self, store, write):
        self._store = store
        self.write = write

    def call(self, name, /, **params):
        store = self._store
        fn = store.operations[name]
        require(
            fn.mode != "local" and (self.write or fn.mode == "read"),
            "read-only transaction",
        )
        require(params.get("as_of") is None, "transaction snapshot already selected")
        require(
            not (self.write and params.get("rev") and name in ("read", "render")),
            "historical read in write transaction",
        )
        target = copy(store) if fn.mode == "read" else store
        try:
            return deepcopy(invoke(target, fn, params))
        except Exception:
            if fn.mode == "write":
                store.rollback_only = True
            raise

    def read(self, id, **options):
        return self.call("read", id=id, **options)

    def put(self, name, type, content, *, id, expected, **options):
        return self.call(
            "put",
            name=name,
            type=type,
            content=content,
            id=id,
            expected=expected,
            **options,
        )

    def parse(self, name, text):
        return self._store.app.entries["parser"][name].fn(text)


def dispatch(store, spec, params):
    write = spec.mode == "write"
    name = spec.name
    with store.session(write, params.get("as_of")):
        store.reason = params.get("reason")
        store.rollback_only = False
        tx = Transaction(store, write)
        chain = list(store.app.entries["middleware"].values())

        def run(index):
            try:
                if index == len(chain):
                    return invoke(store, spec, params)
                return chain[index].fn(tx, name, lambda: run(index + 1))
            except Exception:
                store.rollback_only = True
                raise

        context = OperationContext(
            name, params.get("id") or params.get("target"), store.actor
        )
        context = store.policy_hooks.before(context)
        result = run(0)
        result = store.policy_hooks.after(context, result)
        if write:
            for item in store.app.entries["before_commit"].values():
                item.fn(tx, name)
            require(not store.rollback_only, "transaction aborted by nested failure")
            ontology.audit(store)
            links = edges(store, [])
            audit_graph(store, links)
            navigation.taxonomy(store, links)
            dump(result.to_dict() if hasattr(result, "to_dict") else result)
            if spec.entity_write or name == "apply":
                require(
                    isinstance(result, KnowledgeResult)
                    and store.get(result.entity.id, deleted=True)["rev"]
                    == result.entity.rev,
                    "writeback changed by callback",
                )
    if write:
        errors = []
        for key, item in store.app.entries["after_commit"].items():
            try:
                item.fn(name, deepcopy(result))
            except Exception as exc:  # noqa: BLE001 - report every post-commit failure
                errors.append(f"{key}: {exc}")
        if errors:
            raise CommittedError(result, errors)
    return result


def operation(mode="read", *, command=None, entity_write=False):
    def register(fn):
        sig = inspect.signature(fn, eval_str=True)

        @wraps(fn)
        def call(self, *args, **kwargs):
            args = sig.bind(self, *args, **kwargs)
            args.apply_defaults()
            store = Store(self.root, self.actor)
            store.safe = self.safe
            store.app = self.application
            store.connector_registry = self.connector_registry
            store.policy_hooks = self.policy_hooks
            if command:
                require(
                    command in store.app.entries["command"]
                    and store.app.entries["command"][command].fn is fn,
                    "application changed during dispatch",
                )
            store.handlers = {k: v.fn for k, v in store.app.entries["content"].items()}
            store.operations = self._operations(store.app)
            if mode == "local":
                return fn(store, *args.args[1:], **args.kwargs)
            params = dict(args.arguments)
            params.pop(next(iter(sig.parameters)))
            return dispatch(store, call.operation, params)

        call.mode = mode
        call.entity_write = entity_write
        call.extension = command is not None
        call.command = command or fn.__name__.replace("_", "-")
        call.operation = OperationSpec.from_handler(
            call.command,
            fn,
            mode=mode,
            write=mode == "write",
            extension=command is not None,
        )
        call.operation = call.operation.__class__(
            **{**call.operation.__dict__, "handler": fn, "entity_write": entity_write}
        )
        return call

    return register


def attach(data, evidence):
    if evidence:
        refs = [
            ObjectRef(**ref) if isinstance(ref, dict) else ObjectRef(ref)
            for ref in evidence
        ]
        data.update(
            evidence=[ref.id for ref in refs],
            evidence_revs={ref.id: ref.rev for ref in refs},
        )


def validate(store, data, *, bind=False):
    require(isinstance(data, dict), "expected object")
    aliases = data.get("aliases", [])
    require(
        isinstance(aliases, list)
        and all(isinstance(a, str) and a.strip() for a in aliases),
        "expected aliases as a list of nonblank names",
    )
    for field in ("args", "evidence"):
        items = data.get(field, [])
        require(
            isinstance(items, list)
            and all(isinstance(i, str) and re.fullmatch(ID, i) for i in items),
            "invalid " + field,
        )
    for field in ("source", "target", "s"):
        if field in data:
            require(isinstance(data[field], str), "invalid " + field)
    if "expression" in data:
        require(
            isinstance(data["expression"], str)
            and data["expression"].strip()
            and "value" not in data,
            "invalid expression",
        )
    elif data.get("kind") == "formula":
        raise ValueError("formula needs an expression")
    if data.get("kind") == "okf":
        require(
            isinstance(data.get("parsed"), dict)
            and all(isinstance(data.get(k), str) for k in ("bundle", "name")),
            "invalid OKF record",
        )
    if data.get("evidence"):
        pins = data.get("evidence_revs", {})
        require(isinstance(pins, dict), "invalid evidence pins")
        revisions = {}
        for key in data["evidence"]:
            proof = store.get(key, pins.get(key))
            citation = proof["data"]
            require(citation.get("kind") == "evidence", "invalid evidence reference")
            if "binding" in citation:
                verify_binding(data, citation["binding"])
            revisions[key] = proof["rev"]
        if bind:
            data["evidence_revs"] = revisions
    if data.get("kind") == "evidence":
        if bind and "source" in data:
            source = store.get(data["source"], data.get("source_rev"))
            data["source_rev"] = source["rev"]
        locate(store, data)
    config = store.folder / "plugins.toml"
    if config.exists():
        plugins = tomllib.loads(content(config))
        for name in plugins.get("enabled", []):
            rule = plugins[name]
            if rule["kind"] == data.get("kind"):
                require(
                    "entry_point" not in rule,
                    "register Python validators in trusted app.py",
                )
                for field in rule.get("required", []):
                    require(field in data, f"{name}: missing {field}")


def save(
    store, key, data, body, path, expected=None, external=None, header="", binding=None
):
    require(isinstance(data, dict), "expected object")
    data = dict(data)
    if data.get("type") in ("evidence", "formula", "type"):
        data["kind"] = data["type"]
    validate(store, data, bind=True)
    require((path is None) == (body is None), "Markdown needs path and body")
    meta = {}
    if body is not None:
        header, meta, body = okf.document(key, body, header)
    return store.append(
        key,
        data,
        body,
        path,
        expected=expected,
        external=external,
        header=header,
        meta=meta,
        binding=binding,
    )


def restore(store, r, expected):
    if r["data"].get("kind") == "okf":
        return store.append(
            r["id"],
            r["data"],
            r["body"],
            r["path"],
            expected=expected,
            resource=r,
            binding=r,
        )
    if r["path"] and r["body"] is None:
        return store.append(
            r["id"], r["data"], path=r["path"], expected=expected, resource=r, binding=r
        )
    return save(
        store,
        r["id"],
        r["data"],
        r["body"],
        r["path"],
        expected,
        header=r["header"],
        binding=r,
    )


def edge(store, source, target, relation, deleted, pin, expected):
    require(
        relation.strip() and type(pin) is int and pin >= 0, "invalid relation or pin"
    )
    data = {"source": source, "target": target, "relation": relation, "pin": pin}
    if deleted:
        matches = [
            row
            for row in active(store)
            if row["data"].get("_ends")
            == [{"id": source, "rev": None}, {"id": target, "rev": pin or None}]
            and row["type"] == relation
        ]
        require(len(matches) == 1, "missing or ambiguous relation; delete by ID")
        row = Factbase.delete.__wrapped__(store, matches[0]["id"], expected=expected)
    else:
        row = Factbase.relate.__wrapped__(
            store,
            uuid4().hex,
            relation,
            source,
            target,
            target_rev=pin or None,
            expected=expected,
        )
    return {**data, "id": row["id"], "rev": row["rev"], "deleted": row["deleted"]}


def register(
    store,
    path,
    key=None,
    data=None,
    expected=None,
    fmt=None,
    media_type=None,
    representation_kind=None,
    derived_from=None,
    locator=None,
):
    file = store.asset(path)
    require(file.is_file() and path == str(Path(path)), "invalid resource path")
    raw = file.read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    by_path = next((r for r in active(store) if r["path"] == path), None)
    if by_path:
        require(key in (None, by_path["id"]), "path collision: " + path)
        key = by_path["id"]
    if key is None:
        matches = [
            r
            for r in active(store)
            if r["path"]
            and r["body"] is None
            and r["sha256"] == digest
            and not store.asset(r["path"]).exists()
        ]
        require(len(matches) <= 1, "ambiguous resource move")
        key = matches[0]["id"] if matches else uuid4().hex
    old = store.rows.get(key)
    if old:
        require(
            not old["deleted"] and old["path"] and old["body"] is None,
            "resource ID collision",
        )
        require(
            old["path"] == path or not store.asset(old["path"]).exists(),
            "duplicate resource ID",
        )
    data = dict(
        data if data is not None else old["data"] if old else {"kind": "resource"}
    )
    fmt = (
        fmt
        or (old and old["format"] if old and old["path"] == path else None)
        or file.suffix.lower().lstrip(".")
        or "binary"
    )
    if fmt in store.handlers:
        data["extracted"] = store.handlers[fmt](raw)
    elif old and digest != old["sha256"]:
        data.pop("extracted", None)
    media_type = media_type or data.get("media_type") or mimetypes.guess_type(path)[0]
    if media_type is not None:
        require(
            isinstance(media_type, str)
            and re.fullmatch(r"[\w.+-]+/[\w.+-]+", media_type),
            "invalid MIME type; use type/subtype",
        )
        data["media_type"] = media_type
    representation_kind = (
        representation_kind or data.get("representation_kind") or "file"
    )
    require(
        isinstance(representation_kind, str) and representation_kind.strip(),
        "representation kind required",
    )
    data["representation_kind"] = representation_kind
    if derived_from is not None:
        require(
            isinstance(derived_from, (str, dict)),
            "derived_from must be an ID or reference",
        )
        data["derived_from"] = derived_from
    if locator is not None:
        require(isinstance(locator, dict), "locator must be an object")
        data["locator"] = locator
    validate(store, data, bind=True)
    return store.append(
        key,
        data,
        path=path,
        expected=expected,
        resource={"format": fmt, "sha256": digest},
    )


def bundle_file(store, file, bundle, name):
    path = store.source_path(file)
    raw = store.asset(path).read_bytes()
    parsed = json.loads(json.dumps(okf.parse(name, raw), default=str))
    digest = hashlib.sha256(raw).hexdigest()
    external_id = parsed.get("meta", {}).get("id")
    entries = [
        r
        for r in active(store)
        if r["data"].get("kind") == "okf" and r["data"]["bundle"] == bundle
    ]
    matches = [r for r in entries if r["data"]["name"] == name]
    if not matches:
        matches = [
            r
            for r in entries
            if not store.asset(r["path"]).exists()
            and (
                r["sha256"] == digest
                or external_id
                and r["data"]["parsed"].get("meta", {}).get("id") == external_id
            )
        ]
    require(len(matches) <= 1, "ambiguous OKF move")
    key = matches[0]["id"] if matches else "okf:" + uuid4().hex
    data = {"kind": "okf", "bundle": bundle, "name": name, "parsed": parsed}
    if name.endswith(".md"):
        store.append(key, data, raw.decode(), path, external=raw.decode())
    else:
        register(store, path, key, data)
    return key


class Factbase:
    def __init__(
        self,
        root=".",
        actor=None,
        *,
        safe=False,
        connector_registry=None,
        policy_hooks=None,
        embedding_provider=None,
    ):
        self.root = Path(root).resolve()
        self.safe = safe
        self._app = None
        self.actor = actor or getpass.getuser()
        self.connector_registry = connector_registry or ConnectorRegistry()
        Store(self.root, self.actor).initialize()
        if self.connector_registry.get("sqlite") is None:
            self.connector_registry.register(
                SQLiteConnector(self.root / ".factbase" / "facts.sqlite")
            )
        self.policy_hooks = policy_hooks or PolicyHooks()
        self.embedding_provider = embedding_provider
        self._python_current_cache = {}
        self.semantic_index = SQLiteVectorIndex(
            self.root / ".factbase" / "semantic.sqlite"
        )
        Store._semantic_bindings = getattr(Store, "_semantic_bindings", {})
        Store._semantic_bindings[str(self.root)] = (self.embedding_provider, self.semantic_index)
        # Operation Store instances are created per call; retain optional
        # retrieval adapters on the facade for dispatch to bind.

    @property
    def application(self):
        self._app = load(self.root, self.safe, self._app)
        return self._app

    def _operations(self, app):
        operations = {
            value.operation.name: value.operation
            for value in vars(type(self)).values()
            if hasattr(value, "operation")
        }
        for name, item in app.entries["command"].items():
            require(name not in operations, "reserved core command: " + name)
            wrapper = operation("write" if item.write else "read", command=name)(
                item.fn
            )
            operations[name] = wrapper.operation
        return operations

    def call(self, command, **options):
        operations = self._operations(self.application)
        require(command in operations, "unknown command: " + command)
        spec = operations[command]
        if spec.mode == "local":
            return spec.handler(self, **options)
        store = Store(self.root, self.actor)
        store.safe = self.safe
        store.app = self.application
        store.connector_registry = self.connector_registry
        store.policy_hooks = self.policy_hooks
        store.embedding_provider = self.embedding_provider
        store.semantic_index = self.semantic_index
        store.operations = operations
        store.handlers = {k: v.fn for k, v in store.app.entries["content"].items()}
        return dispatch(store, spec, options)

    def encode(self, name, value):
        """Convert a native project value to a portable content envelope."""
        codec = self.application.resolve("codec", name)
        require(codec, "unknown codec: " + name)
        return Content(codec.fn.encode(value), value_type=name)

    def decode(self, content):
        codec = self.application.resolve("codec", content.value_type)
        return codec.fn.decode(content.value) if codec else content.native

    def review_record(self, record: ReviewRecord):
        """Persist a review as a regular revision, bound to target and revision."""
        target, revision = navigation.resolve(self, record.target, record.revision)
        self.get(target, rev=revision)
        return self.put(
            record.kind,
            "Review",
            {
                "kind": "review",
                **record.to_dict(),
                "target": target,
                "revision": revision,
            },
            id=record.id,
            expected=0,
        )

    def save(self, entity: KnowledgeObject):
        """Persist a native entity using optimistic revision checks."""
        evidence = [
            asdict(ref if isinstance(ref, ObjectRef) else ObjectRef(ref))
            for ref in entity.evidence
        ]
        if isinstance(entity, Relation):
            return self.relate(
                entity.id,
                entity.type,
                entity.source.id,
                entity.target.id,
                name=entity.name,
                content=asdict(entity.content),
                source_rev=entity.source.rev,
                target_rev=entity.target.rev,
                expected=entity.rev,
                evidence=evidence,
                valid_from=entity.valid_from,
                valid_to=entity.valid_to,
                category=entity.category,
                confidence=entity.confidence,
            )

        require(isinstance(entity, Entity), "expected entity or relation")
        return self.put(
            entity.name,
            entity.type,
            asdict(entity.content),
            id=entity.id,
            expected=entity.rev,
            relations=entity.relations,
            evidence=evidence,
            confidence=entity.confidence,
        )

    def get(self, id, **options):
        return self.read(id, raw=True, **options)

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
        require(not self.rows.get(key, {}).get("deleted"), "recover first")
        require(
            self.rows.get(key, {}).get("data", {}).get("kind") != "okf",
            "refresh bundle with okf-import",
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

    @operation("local")
    def vocabulary(self):
        """Discover active predicate policies and content codecs."""
        return {
            "predicates": {
                name: asdict(item.fn)
                for name, item in self.app.entries["predicate"].items()
            },
            "codecs": sorted(self.app.entries["codec"]),
            "versions": self.app.versions(),
        }

    @operation("local")
    def init(self):
        """Initialize an empty project."""
        return self.initialize()

    @operation("local")
    def plugin_list(self):
        """List declarative plugins installed in this repository."""
        return load_registry(self.root)

    @operation("local")
    def plugin_register(self, manifest: dict | None = None, path: str | None = None):
        """Register a local plugin manifest; registration never launches services."""
        require(
            (manifest is None) != (path is None), "provide exactly one manifest or path"
        )
        item = (
            validate_manifest(manifest)
            if manifest is not None
            else manifest_from_path(path)
        )
        plugins = load_registry(self.root)
        require(
            item["id"] not in {plugin["id"] for plugin in plugins},
            "duplicate plugin id",
        )
        plugins.append(item)
        save_registry(self.root, sorted(plugins, key=lambda plugin: plugin["id"]))
        return item

    @operation("local")
    def plugin_remove(self, id: str):
        """Remove a plugin declaration; no service process is stopped."""
        plugins = load_registry(self.root)
        remaining = [plugin for plugin in plugins if plugin["id"] != id]
        require(len(remaining) != len(plugins), "plugin not found: " + id)
        save_registry(self.root, remaining)
        return {"id": id, "removed": True}

    @operation("local")
    def schema(self):
        """Describe Python operations and CLI parameters."""
        operations = (
            self.operations
            if hasattr(self, "operations")
            else self._operations(self.application)
        )
        return {
            name: {
                "description": spec.description,
                "mode": spec.mode,
                "theme": operation_theme(name),
                "parameters": {
                    key: {
                        **param,
                        **({"positional": False} if name == "plugin-register" else {}),
                    }
                    for key, param in spec.parameters.items()
                },
            }
            for name, spec in operations.items()
        }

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
        require(not old.get("deleted"), "recover first")
        require(
            old.get("data", {}).get("kind") != "okf", "refresh bundle with okf-import"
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
        """Read ID, path or @ID#REV; line/page are one-based, count controls excerpts."""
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
        parsed = provider.get("data", {}).get("parsed", {})
        if (
            provider.get("data", {}).get("kind") == "okf"
            and parsed.get("kind") == "python"
        ):
            result = okf.read_python(
                str(self.asset(provider["path"])),
                parsed.get("meta", {}),
                params=params,
                timeout=timeout,
                max_rows=max_rows,
                max_bytes=max_bytes,
            )
            return {
                "id": id,
                "ref": okf.ref(id, provider["rev"]),
                "type": parsed.get("meta", {}).get("type"),
                "name": parsed.get("meta", {}).get("name"),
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

    @operation("write", entity_write=True)
    def capture(
        self,
        id: str,
        *,
        params: dict | None = None,
        name: str | None = None,
        rev: int | None = None,
        timeout: int = 10,
        max_rows: int = 1000,
        max_bytes: int = 1_000_000,
        expected: int = 0,
    ):
        """Materialize one live Python provider result as a revisioned entity."""
        source_id, source_rev = navigation.resolve(self, id, rev)
        provider = self.get(source_id, rev=source_rev)
        parsed = provider.get("data", {}).get("parsed", {})
        require(
            provider.get("data", {}).get("kind") == "okf"
            and parsed.get("kind") == "python",
            "capture requires a Python provider",
        )
        payload = okf.read_python(
            str(self.asset(provider["path"])),
            parsed.get("meta", {}),
            params=params,
            timeout=timeout,
            max_rows=max_rows,
            max_bytes=max_bytes,
        )
        data = {
            "kind": "provider_capture",
            "provider": {"id": source_id, "rev": provider["rev"]},
            "captured_at": datetime.now(UTC).isoformat(),
            "payload": payload,
        }
        if params:
            data["params"] = params
        data.update(
            title=name or parsed.get("meta", {}).get("name") or source_id,
            type="ProviderCapture",
            relations={},
            value_type="record",
        )
        return save(self, uuid4().hex, data, None, None, expected)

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
                or name in r["data"].get("aliases", [])
            )
        ]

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
        return Factbase.write.__wrapped__(self, id, expected=expected, **changes)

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

    @operation("write", entity_write=True)
    def recover(self, id: str, *, expected: int = 0):
        """Revive a deleted node with its document."""
        r = self.get(id, deleted=True)
        require(r["deleted"], "not deleted")
        return restore(self, r, expected)

    @operation("write", entity_write=True)
    def revert(self, id: str, rev: int, *, expected: int = 0):
        """Append a selected live revision as current."""
        r = self.get(id, rev)
        return restore(self, r, expected)

    @operation()
    def history(self, id: str, *, as_of: str | None = None):
        """List immutable revisions including tombstones."""
        if not id.startswith("auto:"):
            self.get(id, deleted=True)
        return [revision_summary(row) for row in self.history(id)]

    @operation()
    def diff(self, id: str, left: int, right: int):
        """Compare content and metadata of two revisions."""

        def lines(n):
            return json.dumps(
                revision_summary(self.get(id, n, True)), indent=2, ensure_ascii=False
            ).splitlines()

        return list(difflib.unified_diff(lines(left), lines(right), lineterm=""))

    @operation("write")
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

    @operation("write", entity_write=True)
    def relate(
        self,
        id: str,
        type: str,
        source: str,
        target: str,
        *,
        name: str | None = None,
        content: dict | None = None,
        source_rev: int | None = None,
        target_rev: int | None = None,
        expected: int = 0,
        evidence: list | None = None,
        valid_from: str | None = None,
        valid_to: str | None = None,
        category: str = "semantic",
        reason: str | None = None,
        confidence: str | None = None,
    ):
        """Save a relation by ID. Omit endpoint revisions for live references."""
        require(not self.rows.get(id, {}).get("deleted"), "recover first")
        require(
            type not in ("type", "evidence", "predicate", "formula", "okf"),
            "reserved predicate",
        )
        refs = [ObjectRef(source, source_rev), ObjectRef(target, target_rev)]
        for ref in refs:
            self.get(ref.id, ref.rev)
        c = Content(**(content or {}))
        validate_confidence(confidence)
        require(
            not c.path and category in ("semantic", "dependency", "reference"),
            "invalid relation content or category",
        )
        data = dict(c.value) if c.value_type == "record" else {"value": c.value}
        require(
            not data.keys()
            & {
                "_ends",
                "_fields",
                "content_format",
                "type",
                "kind",
                "category",
                "valid_from",
                "valid_to",
                "expression",
                "value_type",
                "evidence",
                "evidence_revs",
                "confidence",
            },
            "reserved relation field",
        )
        if c.value_type == "record":
            data["_fields"] = sorted(data)
        if c.expression:
            data = {"expression": c.expression}
        if c.format:
            data["content_format"] = c.format
        if confidence is not None:
            data["confidence"] = str(confidence)
        if name is not None:
            require(isinstance(name, str) and name.strip(), "invalid relation name")
            if name != id:
                require("title" not in data, "reserved relation title")
                data["title"] = name
        data.update(
            _ends=[asdict(ref) for ref in refs],
            type=type,
            value_type=c.value_type,
            category=category,
            valid_from=valid_from,
            valid_to=valid_to,
        )
        attach(data, evidence)
        return save(self, id, data, None, None, expected)

    @operation()
    def infer(
        self,
        id: str,
        *,
        relation: str | None = None,
        impact: bool = False,
        valid_at: str | None = None,
        budget: int = 100,
        as_of: str | None = None,
    ):
        """Derive inverse, symmetric or transitive links, or follow reverse impact."""
        return derive(self, id, relation, impact, valid_at, budget)

    @operation()
    def reason(self, *, budget: int = 500, depth: int = 3, explain: bool = False):
        """Compute bounded RDFS/OWL-style logical entailment over the graph."""
        return ontology.reason(self, budget=budget, depth=depth, explain=explain)

    @operation("write")
    def link(
        self,
        source: str,
        target: str,
        relation: str,
        *,
        pin: int = 0,
        expected: int = 0,
    ):
        """Add a typed directed edge."""
        return edge(self, source, target, relation, False, pin, expected)

    @operation("write")
    def unlink(
        self,
        source: str,
        target: str,
        relation: str,
        *,
        pin: int = 0,
        expected: int = 0,
    ):
        """Tombstone a manual edge."""
        return edge(self, source, target, relation, True, pin, expected)

    @operation()
    def path(
        self,
        source: str,
        target: str,
        *,
        direction: str = "both",
        relation: str | None = None,
        depth: int = 20,
        limit: int = 100,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Find a shortest bounded path."""
        self.get(target)
        return walk(
            self, source, direction, relation, None, depth, limit, budget, target
        )

    @operation()
    def trace(
        self,
        id: str,
        *,
        direction: str = "both",
        relation: str | None = None,
        kind: str | None = None,
        depth: int = 5,
        limit: int = 100,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Traverse dependencies or consumers."""
        return walk(self, id, direction, relation, kind, depth, limit, budget)

    @operation()
    def query(
        self,
        *,
        where: dict | None = None,
        kind: str | None = None,
        as_of: str | None = None,
    ):
        """Filter live nodes by exact data fields."""
        require(where is None or isinstance(where, dict), "expected object")
        return [
            summary(Entity.from_row(r))
            for r in active(self)
            if (not kind or r["type"] == kind or ontology.node_type(r) == kind)
            and all(
                (k in ontology.properties(r) and ontology.properties(r)[k] == v)
                or (
                    k in {"name", "id", "type", "path", "format", "value_type"}
                    and r[k] == v
                )
                for k, v in (where or {}).items()
            )
        ]

    @operation()
    def connector_describe(self, resource: str = ""):
        """Describe the bounded schema of the built-in SQLite source."""
        return self.connector_registry.describe("sqlite", resource)

    @operation()
    def connector_query(self, statement: str, *, budget: int = 20):
        """Run a bounded, read-only SELECT against the built-in SQLite source."""
        return self.connector_registry.query("sqlite", statement, budget=budget)

    @operation()
    def discover(
        self,
        phrase: str = "",
        *,
        kind: str | None = None,
        view: str = "summary",
        offset: int = 0,
        limit: int = 50,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Discover bounded candidates using a read-only allowlisted view."""
        return ontology.discover(self, phrase, kind, view, offset, limit, budget)

    @operation()
    def view_schema(self, view: str = "summary", *, as_of: str | None = None):
        """Show the schema of a read-only view."""
        return ontology.view_schema(self, view)

    @operation()
    def view_query(
        self,
        view: str = "summary",
        *,
        where: dict | None = None,
        kind: str | None = None,
        offset: int = 0,
        limit: int = 50,
        depth: int = 0,
        budget: int = 500,
        as_of: str | None = None,
    ):
        """Query an allowlisted view without reading bodies or writing revisions."""
        return ontology.view_query(
            self, view, where, kind, offset, limit, depth, budget
        )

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

    @operation()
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

    @operation("write", entity_write=True)
    def cite(
        self,
        source: str,
        *,
        locator: dict | None = None,
        metadata: dict | None = None,
        id: str | None = None,
    ):
        """Capture an independent URL or pinned object citation with locator and collection metadata."""
        require(
            isinstance(locator if locator is not None else {}, dict)
            and isinstance(metadata if metadata is not None else {}, dict),
            "invalid citation",
        )
        citation = {
            "kind": "evidence",
            "title": source,
            "collected": self.timestamp,
            "metadata": metadata or {},
            "locator": locator or {},
        }
        if source.startswith("@"):
            key, rev = navigation.resolve(self, source)
            citation.update(source=key, source_rev=rev)
        else:
            citation.update(url=source)
        return save(self, uuid4().hex if id is None else id, citation, None, None, 0)

    @operation()
    def search(
        self,
        phrase: str,
        *,
        pattern: str = "**",
        fuzzy: bool = False,
        offset: int = 0,
        limit: int = 50,
        as_of: str | None = None,
        page_size: int | None = None,
        type: str | None = None,
        source_kind: str | None = None,
        path: str | None = None,
        sort: str = "relevance",
        scope: str = "all",
    ):
        """Search database/documents, then confirm Python candidates live."""
        if page_size is not None:
            require(limit == 50 or limit == page_size, "conflicting limit and page_size")
            limit = page_size
        require(sort in {"relevance", "ref", "name"}, "invalid search sort")
        require(source_kind in {None, "database", "document", "python", "semantic"}, "invalid source_kind")
        require(scope in {"all", "database", "document", "python", "semantic"}, "invalid search scope")
        require(not (source_kind and scope != "all" and source_kind != scope), "conflicting source_kind and scope")
        source_kind = source_kind or (None if scope == "all" else scope)
        require(offset >= 0 and 1 <= limit <= 1000, "invalid pagination")
        result = catalog.query(
            self, "search", phrase=phrase, pattern=pattern, fuzzy=fuzzy,
            offset=(offset if sort == "relevance" else 0),
            limit=(limit if sort == "relevance" else 1000),
            type=type, source_kind=source_kind, path=path,
        )
        from .catalog import identity, make_hit
        for row in active(self):
            parsed = row["data"].get("parsed", {})
            if parsed.get("kind") != "python":
                continue
            if source_kind not in (None, "python"):
                continue
            metadata = parsed.get("meta", {})
            if type is not None and metadata.get("type") != type:
                continue
            if path is not None and row["path"] != path:
                continue
            try:
                value = okf.read_python(str(self.asset(row["path"])), parsed.get("meta", {}))
            except (OSError, RuntimeError, TimeoutError, ValueError):
                self._python_current_cache.pop(row["id"], None)
                continue
            self._python_current_cache[row["id"]] = value
            text = json.dumps(value, ensure_ascii=False, default=str)
            start = text.casefold().find(phrase.casefold())
            if start >= 0:
                result["items"].append(
                    make_hit(
                        identity(row),
                        source_kind="python",
                        snippet=text[max(0, start - 60) : start + len(phrase) + 140],
                        locator=f"{row['path']}#provider",
                        match_start=start,
                        match_end=start + len(phrase),
                        refreshed_at=datetime.now(UTC).isoformat(),
                        payload=value,
                    )
                )
        provider = getattr(self, "embedding_provider", None)
        semantic_index = getattr(self, "semantic_index", None)
        if provider is None or semantic_index is None:
            provider, semantic_index = getattr(Store, "_semantic_bindings", {}).get(
                str(self.root), (provider, semantic_index)
            )
        if source_kind in (None, "semantic") and provider is not None and semantic_index is not None:
            try:
                vector_hits = semantic_index.search(
                    provider.embed([phrase])[0],
                    limit=limit if sort == "relevance" else 1000,
                    budget=max(100, limit),
                    type=type,
                )
            except (EmbeddingUnavailable, OSError, RuntimeError, TimeoutError, ValueError, TypeError):
                vector_hits = []
            existing = {item.get("resource_ref") or item.get("ref") for item in result["items"]}
            for hit in vector_hits:
                ref = hit.get("ref", "")
                identity_ref = ref.removeprefix("factbase://")
                item_id, _, rev_text = identity_ref.partition("#")
                try:
                    rev = int(rev_text)
                except ValueError:
                    rev = 0
                item = make_hit(
                    {"id": item_id, "rev": rev, "name": hit.get("name") or item_id,
                     "type": type or "semantic", "ref": "@" + identity_ref,
                     "resource_ref": ref, "path": "", "virtual": "/semantic/" + item_id},
                    source_kind="semantic", snippet=hit.get("match") or hit.get("summary"),
                    score=hit.get("score"), semantic_score=hit.get("score"),
                    model=hit.get("model"), version=hit.get("version"),
                )
                key = item.get("resource_ref") or item.get("ref")
                if key not in existing:
                    result["items"].append(item)
                    existing.add(key)
        items = result["items"]
        if sort == "relevance":
            items.sort(key=lambda item: (-item.get("score", 0), item.get("path", ""), item.get("id", "")))
        elif sort == "ref":
            items.sort(key=lambda item: (item.get("ref", ""), item.get("id", "")))
        else:
            items.sort(key=lambda item: (item.get("name", ""), item.get("id", "")))
        total = len(items)
        result["items"] = items if sort == "relevance" else items[offset : offset + limit]
        result["offset"] = offset
        result["limit"] = limit
        result["page_size"] = limit
        result["total"] = total
        result["truncated"] = total > offset + limit
        result["next_offset"] = offset + limit if result["truncated"] else None
        return result

    @operation("write")
    def type_define(self, name: str, *, id: str | None = None, properties: dict | None = None):
        key = id or name
        return save(self, key, {"kind": "TypeDefinition", "title": name, "type": "TypeDefinition", "properties": properties or {}}, None, None, 0)

    @operation()
    def type_list(self):
        return [{"id": r["id"], "rev": r["rev"], "name": r["data"].get("title")} for r in active(self) if r["data"].get("kind") == "TypeDefinition"]

    @operation()
    def type_describe(self, id: str):
        return next((r for r in active(self) if r["id"] == id), None)

    @operation("write")
    def property_define(self, name: str, *, domain: str | None = None, value_type: str | None = None, required: bool = False, multiple: bool = False, id: str | None = None):
        key = id or name
        data = {"kind": "PropertyDefinition", "title": name, "type": "PropertyDefinition", "domain": domain, "value_type": value_type, "required": required, "multiple": multiple}
        return save(self, key, data, None, None, 0)

    @operation()
    def property_list(self):
        return [{"id": r["id"], "rev": r["rev"], "name": r["data"].get("title")} for r in active(self) if r["data"].get("kind") == "PropertyDefinition"]

    @operation()
    def property_describe(self, id: str):
        return next((r for r in active(self) if r["id"] == id), None)

    @operation("write")
    def relation_define(self, name: str, *, domain: str | None = None, range: str | None = None, id: str | None = None):
        key = id or name
        return save(self, key, {"kind": "RelationDefinition", "title": name, "type": "RelationDefinition", "domain": domain, "range": range}, None, None, 0)

    @operation()
    def relation_list(self):
        return [{"id": r["id"], "rev": r["rev"], "name": r["data"].get("title")} for r in active(self) if r["data"].get("kind") == "RelationDefinition"]

    @operation()
    def relation_describe(self, id: str):
        return next((r for r in active(self) if r["id"] == id), None)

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
        return Factbase.write.__wrapped__(self, key, expected=expected, **changes)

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
        try:
            ontology.audit(self)
            audit_graph(self)
        except (ValueError, TypeError, KeyError, ArithmeticError) as exc:
            errors.append(str(exc))
        for e in edges(self, errors):
            try:
                self.get(e.source, e.source_pin or None)
                self.get(e.target, e.pin or None)
            except ValueError as exc:
                errors.append(str(exc))
        for row in active(self):
            try:
                validate(self, row["data"])
                engine = Engine(self)
                if markdown_body(row) is not None:
                    knowledge(self, row["id"], tolerant=False)
                if row["data"].get("kind") == "formula" or "expression" in row["data"]:
                    engine.compute("@" + row["id"] + ".value")
                if row["path"] and row["body"] is None:
                    if as_of:
                        self.resource(row)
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
            warnings = navigation.taxonomy(self)[-1]
        except ValueError as exc:
            errors.append(str(exc))
        return {"ok": not errors, "errors": sorted(set(errors)), "warnings": warnings}

    @operation("write", entity_write=True)
    def import_text(
        self,
        file: str,
        *,
        source: str | None = None,
        metadata: dict | None = None,
        capture: bool = False,
    ):
        """Ingest UTF-8; capture or metadata creates a separate collection event."""
        p = Path(file).resolve()
        data = {
            "kind": "document",
            "url": source or p.as_uri(),
            "text": p.read_text(encoding="utf8"),
        }
        if capture or metadata is not None:
            require(metadata is None or isinstance(metadata, dict), "invalid metadata")
            data.update(title=p.name, metadata=metadata or {}, collected=self.timestamp)
            return save(self, uuid4().hex, data, None, None, expected=0)
        key = uid(data)
        if key in self.rows:
            existing = self.get(key)
            require(
                existing["data"] == data and not existing["path"], "source ID conflict"
            )
            return existing
        return save(self, key, data, None, None, expected=0)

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
