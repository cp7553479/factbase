"""Resolve local imports within one application, independently of sys.modules."""

import builtins
from importlib.util import resolve_name
from types import ModuleType

from .records import require


class LocalModules:
    def __init__(self, root):
        self.root = root
        self.modules = {}

    def source(self, name):
        for folder in (self.root / ".factbase", self.root):
            base = folder.joinpath(*name.split("."))
            for path in (base.with_suffix(".py"), base / "__init__.py"):
                if path.is_file():
                    require(path.resolve() == path, f"unsafe Python source: {path}")
                    return path
            if base.is_dir():
                return base
        return None

    def module(self, name):
        if name in self.modules:
            return self.modules[name]
        parent, _, child = name.rpartition(".")
        owner = self.module(parent) if parent else None
        if name in self.modules:
            return self.modules[name]
        path = self.source(name)
        if path is None:
            if parent:
                raise ImportError("missing local module: " + name)
            return None
        package = path.name == "__init__.py" or path.is_dir()
        module = ModuleType(name)
        module.__package__ = name if package else parent
        if package:
            module.__path__ = []
        self.modules[name] = module
        try:
            if path.is_file():
                module.__file__ = str(path)
                module.__dict__["__builtins__"] = vars(builtins) | {
                    "__import__": self.import_module
                }
                code = compile(path.read_bytes(), module.__file__, "exec", dont_inherit=True)
                exec(code, module.__dict__)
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
        top = name.partition(".")[0]
        if not name and level:
            module = ModuleType("instance")
        elif top not in ("factbase", "factbase_cli") and self.module(top):
            module = self.module(name)
        elif level:
            raise ImportError("missing local module: " + name)
        else:
            return builtins.__import__(name, globals, locals, fromlist, level)
        if not fromlist:
            return self.modules[top]
        for item in fromlist:
            sub = name + "." + item if name else item
            if not hasattr(module, item) and item != "*" and self.source(sub):
                setattr(module, item, self.module(sub))
        return module
