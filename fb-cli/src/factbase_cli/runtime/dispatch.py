"""Operation specifications, transaction dispatch, and commit boundaries."""

import inspect
import json
from copy import copy, deepcopy
from functools import wraps

from ..application import CommittedError, OperationSpec
from ..contracts import OperationContext
from ..projections import navigation
from ..projections.views import KnowledgeResult, knowledge
from ..reasoning import ontology
from ..reasoning.graph import edges
from ..records import dump, require
from ..store import Store

OPERATION_THEMES = {
    "knowledge_write_revision": {
        "put",
        "write",
        "update",
        "edit",
        "delete",
        "apply",
        "observe",
        "derive-observation",
        "register",
    },
    "read_audit": {
        "read",
        "resolve",
        "describe",
        "log",
        "diff",
        "snapshot",
        "check",
        "validate",
        "render",
        "present",
    },
    "search_structured_query": {
        "search",
        "query",
        "discover",
        "view-schema",
        "view-query",
        "list",
    },
    "relations_evidence": {
        "link",
        "unlink",
        "relate",
        "cite",
        "path",
        "trace",
    },
    "formulas": {"eval"},
    "ontology_schema": {
        "vocabulary",
        "type-define",
        "type-describe",
        "type-list",
        "property-define",
        "property-describe",
        "property-list",
        "relation-define",
        "relation-describe",
        "relation-list",
    },
    "connectors": {
        "connector-describe",
        "connector-query",
    },
    "project_contract": {"init", "schema"},
}


def operation_theme(name):
    for theme, names in OPERATION_THEMES.items():
        if name in names:
            return theme
    return "extension"


def resolve(store, spec, params):
    """Validate a call and settle the input of an operation that commits later."""
    if "expected" in params:
        expected = params["expected"]
        require(type(expected) is int and expected >= 0, "expected revision required")
    return spec.handler(store, **params) if spec.commit else None


def invoke(store, spec, params, resolved=None):
    if spec.extension:
        return spec.handler(Transaction(store, spec.mode == "write"), **params)
    if spec.commit:
        result = spec.commit(
            store, resolve(store, spec, params) if resolved is None else resolved
        )
    else:
        resolve(store, spec, params)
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
    """Public operations on one connection, snapshot, and write boundary."""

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
        # An operation with a `commit` hook settles its input first, so a refused
        # write reaches no policy hook, middleware, or callback.
        resolved = resolve(store, spec, params) if spec.commit else None
        chain = list(store.app.entries["middleware"].values())

        def run(index):
            try:
                if index == len(chain):
                    return invoke(store, spec, params, resolved)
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
            from ..projections import catalog

            baseline = store.baseline
            for key, history in store.log.items():
                for row in history[baseline.get(key, 0) :]:
                    catalog.refresh(store, row)
            for item in store.app.entries["before_commit"].values():
                item.fn(tx, name)
            require(not store.rollback_only, "transaction aborted by nested failure")
            links = edges(store, [], ontology.audit(store))
            from ..reasoning.rules import audit_graph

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


def operation(mode="read", *, command=None, entity_write=False, public=True, commit=None):
    """Register an operation; `commit` performs what the handler settled before extensions ran."""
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
        call.commit = commit
        call.public = public
        call.command = command or fn.__name__.replace("_", "-")
        call.operation = OperationSpec.from_handler(
            call.command, fn, mode=mode, extension=command is not None
        )
        call.operation = call.operation.__class__(
            **{
                **call.operation.__dict__,
                "handler": fn,
                "commit": commit,
                "entity_write": entity_write,
                "public": public,
            }
        )
        return call

    return register
