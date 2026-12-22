"""Grouped extensions operations."""

from ..integrations.plugins import (
    load_registry,
    manifest_from_path,
    save_registry,
    validate_manifest,
)
from ..records import require
from ..runtime.dispatch import operation, operation_theme


class ExtensionsOperations:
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

    @operation()
    def connector_describe(self, resource: str = ""):
        """Describe the bounded schema of the built-in SQLite source."""
        return self.connector_registry.describe("sqlite", resource)

    @operation()
    def connector_query(self, statement: str, *, budget: int = 20):
        """Run a bounded, read-only SELECT against the built-in SQLite source."""
        return self.connector_registry.query("sqlite", statement, budget=budget)
