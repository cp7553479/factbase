"""Load local Python from exactly the source snapshot approved for one project."""

import ast
import builtins
import hashlib
from importlib.util import resolve_name
from pathlib import Path
from types import ModuleType

from .records import require, uid


def sources(root):
    root = Path(root).resolve()
    files = {}
    pending = ["app"]
    seen = set()
    while pending:
        name = pending.pop()
        if name in seen or name.partition(".")[0] == "factbase":
            continue
        seen.add(name)
        parent = name.rpartition(".")[0]
        if parent:
            pending.append(parent)
        path = _source(root, name)
        if path is None:
            continue
        key = path.relative_to(root).as_posix()
        files[key] = path.read_bytes()
        package = name if path.name == "__init__.py" else parent
        pending.extend(_imports(files[key], package, key))
    require(".factbase/app.py" in files, "expected regular .factbase/app.py")
    return files, uid(
        {name: hashlib.sha256(raw).hexdigest() for name, raw in files.items()}
    )


def _source(root, name):
    for folder in (root / ".factbase", root):
        base = folder.joinpath(*name.split("."))
        for path in (base.with_suffix(".py"), base / "__init__.py"):
            if not path.exists() and not path.is_symlink():
                continue
            require(
                path.resolve() == path and path.is_file(),
                f"unsafe Python source: {path}",
            )
            return path
    return None


def _imports(raw, package, filename):
    # Include lazy and conditional imports without executing untrusted code.
    for node in ast.walk(ast.parse(raw, filename)):
        if isinstance(node, ast.Import):
            yield from (item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            name = node.module or ""
            if node.level and package:
                name = resolve_name("." * node.level + name, package)
            if name:
                yield name
            for item in node.names:
                if item.name != "*":
                    yield f"{name}.{item.name}" if name else item.name


class LocalModules:
    """An import table scoped to this application, independent of sys.modules and pyc."""

    def __init__(self, root, files):
        self.root = Path(root).resolve()
        self.files = files
        self.modules = {}
        self.paths = {}
        for path in sorted(files, key=lambda p: p.startswith(".factbase/")):
            parts = Path(path.removeprefix(".factbase/")).with_suffix("").parts
            if not all(part.isidentifier() for part in parts):
                continue
            package = parts[-1] == "__init__"
            names = parts[:-1] if package else parts
            if not names:
                continue
            for i in range(1, len(names)):
                self.paths.setdefault(".".join(names[:i]), (None, True))
            self.paths[".".join(names)] = (path, package)
        self.paths["app"] = (".factbase/app.py", False)

    def module(self, name):
        if name in self.modules:
            return self.modules[name]
        parent, _, child = name.rpartition(".")
        owner = self.module(parent) if parent else None
        if name in self.modules:
            return self.modules[name]
        path, package = self.paths[name]
        module = ModuleType(name)
        module.__package__ = name if package else parent
        if package:
            module.__path__ = []
        self.modules[name] = module
        try:
            if path:
                module.__file__ = str(self.root / path)
                module.__dict__["__builtins__"] = vars(builtins) | {
                    "__import__": self.import_module
                }
                code = compile(
                    self.files[path], module.__file__, "exec", dont_inherit=True
                )
                exec(code, module.__dict__)  # noqa: S102 - exact approved bytes
        except BaseException:
            self.modules.pop(name, None)
            raise
        if owner:
            setattr(owner, child, module)
        return module

    def import_module(self, name, globals=None, locals=None, fromlist=(), level=0):
        if level:
            package = (globals or {}).get("__package__")
            if package:
                name = resolve_name("." * level + name, package)
            elif level != 1:
                raise ImportError("relative import beyond instance root")
        if not name and level:
            module = ModuleType("instance")
        elif name in self.paths and name.partition(".")[0] != "factbase":
            module = self.module(name)
        elif (
            level
            or name.partition(".")[0] in self.paths
            and name.partition(".")[0] != "factbase"
        ):
            raise ImportError("missing local module: " + name)
        else:
            top = name.partition(".")[0]
            if top.isidentifier() and top != "factbase" and _source(self.root, top):
                raise ImportError("local module outside approved snapshot: " + name)
            return builtins.__import__(name, globals, locals, fromlist, level)
        if not fromlist:
            return self.modules[name.partition(".")[0]]
        for item in fromlist:
            sub = name + "." + item if name else item
            if not hasattr(module, item) and sub in self.paths:
                setattr(module, item, self.module(sub))
        return module
