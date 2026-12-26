"""Grouped extensions operations."""

from copy import deepcopy
from pathlib import Path

from ..reasoning.entailment import catalogue
from ..records import require
from ..runtime.dispatch import operation, operation_theme
from ..skill import skill_root


def public_operations(operations):
    """The public part of an operation registry, the one source of CLI commands and schema output."""
    return {
        name: {
            "description": spec.description,
            "mode": spec.mode,
            "theme": operation_theme(name),
            "parameters": deepcopy(spec.parameters),
        }
        for name, spec in operations.items()
        if spec.public
    }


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
        """Describe public operations, codecs and the project ontology."""
        ontology = {}
        if self.file.exists():
            with self.session(False):
                ontology = catalogue(self)
        return {
            "operations": public_operations(self.operations),
            "ontology": ontology,
            "codecs": sorted(self.app.entries["codec"]),
            "versions": self.app.versions(),
        }
