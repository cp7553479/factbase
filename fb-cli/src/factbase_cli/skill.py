"""Skill resources shared by the CLI and project templates."""

import os
from pathlib import Path

from .records import require


def skill_root():
    if root := os.environ.get("FB_ROOT"):
        return Path(root)
    root = Path(__file__).resolve().parents[3]
    require((root / "SKILL.md").is_file(), "Set FB_ROOT to the Factbase Skill directory")
    return root


def local_only(path, *, export=False):
    """Keep local state out of templates. Export reads .env for variable names only."""
    name = path.name
    if path.is_symlink():
        return True
    if path.parent.name == ".factbase":
        return name != "web"
    if name.startswith("."):
        return name not in (".factbase", ".env.example") and not (export and name == ".env")
    return name.lower() in {
        "venv", "node_modules", "__pycache__", "cache", "repositories.json", "credentials.json", "secrets.json",
    } or path.suffix.lower().partition("-")[0] in {
        ".pyc", ".pyo", ".sqlite", ".sqlite3", ".db", ".pem", ".key", ".log",
    }
