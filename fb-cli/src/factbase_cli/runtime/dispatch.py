"""Operation specifications, transaction dispatch, and commit boundaries."""

import inspect
from copy import copy, deepcopy
from functools import wraps

from ..application import CommittedError, OperationSpec
from ..contracts import OperationContext
from ..projections import semantic
from ..projections.views import KnowledgeResult, RegistrationBatch, knowledge
from ..reasoning import rules
from ..records import dump, require

OPERATION_THEMES = {
    "knowledge_write_revision": {
        "put",
        "update",
        "edit",
        "delete",
        "observe",
        "register",
    },
    "read_audit": {
        "read",
        "references",
        "resolve",
        "log",
        "check",
    },
    "search_structured_query": {
        "find",
        "ls",
    },
    "relations_evidence": {
        "add",
        "remove",
        "triples",
        "subjects",
        "predicates",
        "objects",
        "cite",
        "path",
        "trace",
    },
    "project_contract": {"init", "schema", "vocabulary"},
}


def operation_theme(name):
    for theme, names in OPERATION_THEMES.items():
        if name in names:
            return theme
    return "extension"


def validate(spec, params):
    """Return handler arguments, parsing project-independent inputs once."""
    if spec.extension:
        return params
    if "expected" in params:
        expected = params["expected"]
        require(
            (expected is None and spec.parameters["expected"]["default"] is None) or (type(expected) is int and expected >= 0),
            "expected revision required",
        )
    if check := spec.handler._validate:
        defaults = {k: p["default"] for k, p in spec.parameters.items() if not p["required"] and k not in params}
        if parsed := check(**defaults, **params):
            return params | parsed
    return params


def invoke(store, spec, params, resolved=None):
    if spec.extension:
        return spec.handler(Transaction(store, spec.write), **params)
    if spec.commit:
        result = spec.commit(store, spec.handler(store, **params) if resolved is None else resolved)
    else:
        result = spec.handler(store, **params)
    if not spec.entity_write:
        return result
    return knowledge(store, result["id"], raw=True, deleted=result["deleted"])


class Transaction:
    """Public operations on one connection, snapshot, and write boundary."""

    def __init__(self, store, write):
        self._store = store
        self.write = write

    def call(self, name, /, **params):
        store = self._store
        fn = store.operations[name]
        try:
            require(
                fn.mode != "local" and (self.write or fn.mode == "read"),
                "read-only transaction",
            )
            require(params.get("as_of") is None, "transaction snapshot already selected")
            require(
                not (self.write and params.get("rev") and name == "read"),
                "historical read in write transaction",
            )
            # Core reads can freeze their view. Extension commands receive a
            # transaction whose own calls select the appropriate view.
            target = copy(store) if fn.mode == "read" and not fn.extension else store
            if self.write and target is not store:
                target.embedding_provider = None
            return deepcopy(invoke(target, fn, validate(fn, params)))
        except Exception:
            if fn.write:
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


def dispatch(store, spec, params, *, checked=False, collect=None):
    write = spec.write
    name = spec.name
    # An observation's as_of is a field of the stored value.
    with store.session(write, None if name == "observe" else params.get("as_of")):
        store.reason = params.get("reason")
        store.rollback_only = False
        tx = Transaction(store, write)
        # An operation with a `commit` hook settles its input first, so a refused
        # write reaches no policy hook, middleware, or callback.
        if spec.commit and not checked:
            params = validate(spec, params)
        resolved = spec.handler(store, **params) if spec.commit else None
        chain = list(store.app.entries["middleware"].values())

        def run(index):
            try:
                if index == len(chain):
                    args = params if checked or spec.commit else validate(spec, params)
                    return invoke(store, spec, args, resolved)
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
            rules.changed(store)
            dump(result.to_dict() if hasattr(result, "to_dict") else result)
            if isinstance(result, KnowledgeResult):
                written = ((result.entity.id, result.entity.rev),)
            elif isinstance(result, RegistrationBatch):
                written = result.revisions()
            else:
                require(not spec.entity_write and not spec.commit, "writeback changed by callback")
                written = ()
            for key, rev in written:
                require(store.rows[key]["rev"] == rev, "writeback changed by callback")
            if collect is not None and store.written:
                collect(store)
    if write:
        errors = []
        if store.to_embed:
            try:
                semantic.index(store)
            except Exception as exc:
                errors.append(f"embedding: {exc}")
        for key, item in store.app.entries["after_commit"].items():
            try:
                item.fn(name, deepcopy(result))
            except Exception as exc:  # noqa: BLE001 - report every post-commit failure
                errors.append(f"{key}: {exc}")
        if errors:
            raise CommittedError(result, errors)
    return result


def operation(mode="read", *, entity_write=False, public=True, commit=None, validate=None):
    """Register an operation with optional argument checks and a separate commit step."""

    def register(fn):
        sig = inspect.signature(fn, eval_str=True)
        spec = OperationSpec.from_handler(fn.__name__.replace("_", "-"), fn, mode=mode, entity_write=entity_write, public=public, commit=commit, signature=sig)

        @wraps(fn)
        def call(self, *args, **kwargs):
            args = sig.bind(self, *args, **kwargs)
            args.apply_defaults()
            store = self._store()
            if spec.mode == "local":
                return fn(store, *args.args[1:], **args.kwargs)
            params = dict(args.arguments)
            params.pop(next(iter(sig.parameters)))
            return dispatch(store, spec, params)

        fn._validate = validate
        call.operation = spec
        return call

    return register
