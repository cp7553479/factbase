"""Factbase-local, explicitly trusted Python components."""

import inspect
import os
import re
from dataclasses import dataclass
from pathlib import Path
from tempfile import NamedTemporaryFile
from types import UnionType
from typing import Any, Union, get_args, get_origin

from .local import LocalModules, sources
from .records import require, uid

KINDS = {
    "type",
    "function",
    "aggregate",
    "command",
    "view",
    "renderer",
    "validator",
    "content",
    "parser",
    "predicate",
    "codec",
    "middleware",
    "before_commit",
    "after_commit",
}
BUILTINS = {
    "function": {"sum", "min", "max", "abs", "round", "format"},
    "view": {"overview", "table", "timeline", "evidence", "dependencies"},
    "renderer": {"text", "markdown"},
}


def parameter_type(annotation):
    if get_origin(annotation) in (Union, UnionType):
        variants = [t for t in get_args(annotation) if t is not type(None)]
        if len(variants) == 1:
            return variants[0]
    return annotation


@dataclass(frozen=True)
class Component:
    fn: Any
    version: str
    write: bool = False


@dataclass(frozen=True)
class OperationSpec:
    """Canonical description of an executable application operation.

    The description is concise Agent-facing guidance: what problem the
    operation solves, when to choose it, and the important input/output
    contract. Adapters should consume this description rather than infer a
    second contract from the handler. Subclasses may add presentation metadata
    while retaining the registry and dispatch semantics.
    """

    name: str
    description: str | None
    parameters: dict[str, dict[str, Any]]
    mode: str
    handler: Any
    entity_write: bool = False
    extension: bool = False
    public: bool = True
    commit: Any = None

    @property
    def write(self):
        return self.mode == "write"

    @classmethod
    def from_handler(cls, name, handler, *, mode="read", write=False, extension=False, entity_write=False, public=True, commit=None, signature=None):
        signature = signature or inspect.signature(handler, eval_str=True)
        return cls(
            name=name,
            description=inspect.getdoc(handler),
            parameters={
                p.name: {
                    "type": parameter_type(p.annotation).__name__,
                    "required": p.default is inspect.Parameter.empty,
                    "positional": not extension and p.kind == inspect.Parameter.POSITIONAL_OR_KEYWORD,
                    "default": None if p.default is inspect.Parameter.empty else p.default,
                }
                for p in list(signature.parameters.values())[1:]
            },
            mode="write" if write else mode,
            handler=handler,
            extension=extension,
            entity_write=entity_write,
            public=public,
            commit=commit,
        )


class Registry:
    def __init__(self):
        self.entries = {kind: {} for kind in KINDS}

    def register(self, kind, name, *, version="1", replace=False, write=False):
        require(kind in KINDS and re.fullmatch(r"[\w-]+", name), "invalid component")
        require(isinstance(version, str) and version, "version required")
        require(not write or kind == "command", "only commands declare writes")
        if kind in ("function", "aggregate"):
            require(name.isidentifier() and name.isascii(), "invalid FEL identifier")
            require(
                name
                not in self.entries["aggregate" if kind == "function" else "function"],
                "duplicate FEL identifier",
            )
            require(
                kind != "aggregate" or name not in BUILTINS["function"],
                "reserved function",
            )

        def install(fn):
            exists = name in self.entries[kind] or name in BUILTINS.get(kind, ())
            require(
                exists == replace, f"{kind}:{name}: duplicate or missing replacement"
            )
            if kind == "codec":
                require(
                    all(callable(getattr(fn, k, None)) for k in ("encode", "decode")),
                    "codec requires encode and decode",
                )
                require(
                    name
                    not in {
                        "text",
                        "integer",
                        "decimal",
                        "record",
                        "set",
                        "list",
                        "boolean",
                        "date",
                        "datetime",
                        "time",
                        "null",
                        "bytes",
                    },
                    "reserved codec",
                )
            if kind == "command":
                require(
                    name not in ("trust", "fingerprint", "untrust", "serve"), "reserved command"
                )
                params = list(inspect.signature(fn, eval_str=True).parameters.values())
                require(params, "command needs transaction")
                for p in params[1:]:
                    require(
                        p.name
                        not in {"project", "actor", "safe", "json", "command", "help"}
                        and p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY),
                        "invalid command parameter",
                    )
                    annotation = parameter_type(p.annotation)
                    require(
                        annotation in (int, str, dict, float, bool, list),
                        f"{p.name}: annotate command parameters with a supported CLI type",
                    )
                    if annotation is bool:
                        require(p.default is False, "boolean flags default to False")
            self.entries[kind][name] = Component(fn, version, write)
            return fn

        return install

    def relation(self, name, *, version="1", replace=False, **options):
        from .reasoning.rules import Predicate

        return self.register("predicate", name, version=version, replace=replace)(
            Predicate(**options)
        )

    def include(self, registry):
        for kind, entries in registry.entries.items():
            for name, item in entries.items():
                self.register(kind, name, version=item.version, write=item.write)(
                    item.fn
                )
        return self

    def __getattr__(self, kind):
        if kind in KINDS:
            return lambda name, **options: self.register(kind, name, **options)
        raise AttributeError(kind)


class Application(Registry):
    fingerprint: str = ""

    def versions(self):
        return {
            f"{kind}:{name}": item.version + "@" + self.fingerprint
            for kind, entries in self.entries.items()
            for name, item in entries.items()
        }

    def resolve(self, kind, name, versions=None):
        key = f"{kind}:{name}"
        item = self.entries[kind].get(name)
        current = self.versions().get(key)
        if versions is not None and versions.get(key) != current:
            raise ValueError(
                f"historical component unavailable: {key} expected {versions.get(key, 'core')}"
            )
        return item


class CommittedError(RuntimeError):
    def __init__(self, result, errors):
        self.result = result
        self.errors = errors
        super().__init__("committed; after_commit failed: " + "; ".join(errors))


def _record(root):
    root = Path(root).resolve()
    directory = Path.home().resolve() / ".config" / "factbase" / "trusted"
    path = directory / uid(str(root))
    require(
        path.resolve() == path and not path.is_relative_to(root),
        "unsafe trust directory",
    )
    return path


def fingerprint(root):
    return sources(root)[1]


def trust(root, digest):
    require(digest == fingerprint(root), "fingerprint changed")
    path = _record(root)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        temp.write(digest.encode())
    os.replace(temp.name, path)


def untrust(root):
    _record(root).unlink(missing_ok=True)


def load(root, safe, previous):
    if safe or not (Path(root) / ".factbase" / "app.py").is_file():
        return Application()
    try:
        record = _record(root)
        if not record.is_file():
            return Application()
        files, digest = sources(root)
        approved = record.read_bytes()
    except (OSError, ValueError, SyntaxError, ImportError, RecursionError):
        return Application()
    if approved != digest.encode():
        return Application()
    if previous and previous.fingerprint == digest:
        return previous
    app = getattr(LocalModules(root, files).module("app"), "app", None)
    if not isinstance(app, Application):
        raise TypeError("app.py must define app = Application()")
    app.fingerprint = digest
    return app
