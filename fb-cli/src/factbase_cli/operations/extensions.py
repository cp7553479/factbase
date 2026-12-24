"""Grouped extensions operations."""

from copy import deepcopy
from dataclasses import asdict
from pathlib import Path

from ..records import require
from ..runtime.dispatch import operation, operation_theme
from ..skill import skill_root


class ExtensionsOperations:
    @operation("local")
    def init(self, *, git: bool = False, template: str | None = None):
        """Initialize storage, fill missing files from a named Skill template and optionally initialize local Git."""
        if template is not None:
            source = skill_root() / "templates" / template
            require(
                template and not template.startswith(".") and Path(template).name == template and source.is_dir() and not source.is_symlink(),
                "unknown template: " + template,
            )
        folder = self.initialize()
        if template is None and not git:
            return folder
        result = {"folder": folder}
        if template is not None:
            result["added"] = self.fill(source)
        if git:
            result["git"] = self.initialize_git()
        return result

    @operation("local")
    def schema(self):
        """Describe Python operations and CLI parameters."""
        return {
            name: {
                "description": spec.description,
                "mode": spec.mode,
                "theme": operation_theme(name),
                "parameters": deepcopy(spec.parameters),
            }
            for name, spec in self.operations.items()
            if spec.public
        }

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
