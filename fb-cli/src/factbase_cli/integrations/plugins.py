"""Declarative, repository-local plugin declarations."""

import json
import re
from pathlib import Path

from ..records import require

KINDS = {"mcp", "http", "reasoner", "visualization"}
TRANSPORTS = {"stdio", "http"}
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")
MAX_JSON = 32768


def validate_manifest(value):
    require(isinstance(value, dict), "plugin manifest must be an object")
    require(
        set(value) >= {"id", "kind", "transport"},
        "plugin manifest needs id, kind, transport",
    )
    require(
        isinstance(value["id"], str) and ID.fullmatch(value["id"]), "invalid plugin id"
    )
    require(value["kind"] in KINDS, "invalid plugin kind")
    require(value["transport"] in TRANSPORTS, "invalid plugin transport")
    for key in ("name", "version", "source"):
        if key in value:
            require(
                isinstance(value[key], str) and value[key].strip(),
                f"invalid plugin {key}",
            )
    if "config" in value:
        require(isinstance(value["config"], dict), "plugin config must be an object")
    encoded = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    )
    require(len(encoded.encode()) <= MAX_JSON, "plugin manifest exceeds size limit")
    return value


def load_registry(root):
    path = Path(root) / ".factbase" / "plugins.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"invalid plugin registry: {exc}") from exc
    require(
        isinstance(data, dict) and isinstance(data.get("plugins"), list),
        "invalid plugin registry",
    )
    result = [validate_manifest(item) for item in data["plugins"]]
    require(len({item["id"] for item in result}) == len(result), "duplicate plugin id")
    return result


def save_registry(root, plugins):
    path = Path(root) / ".factbase" / "plugins.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps({"version": 1, "plugins": plugins}, ensure_ascii=False, indent=2)
        + "\n",
        encoding="utf8",
    )
    temp.replace(path)
    return plugins


def manifest_from_path(path):
    p = Path(path)
    require(p.is_file(), "plugin manifest not found")
    try:
        value = json.loads(p.read_text(encoding="utf8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"invalid plugin manifest: {exc}") from exc
    return validate_manifest(value)
