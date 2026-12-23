"""Grouped extensions operations."""

from ..runtime.dispatch import operation, operation_theme


class ExtensionsOperations:
    @operation("local")
    def init(self):
        """Initialize an empty project."""
        return self.initialize()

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
