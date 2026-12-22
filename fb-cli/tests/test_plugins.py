import json

import pytest

from factbase_cli.factbase import Factbase
from factbase_cli.integrations.plugins import validate_manifest


def manifest(id="demo"):
    return {
        "id": id,
        "kind": "mcp",
        "transport": "stdio",
        "config": {"command": "demo"},
    }


def test_manifest_validation():
    assert validate_manifest(manifest())["id"] == "demo"
    with pytest.raises(ValueError):
        validate_manifest({"id": "bad id", "kind": "mcp", "transport": "stdio"})
    with pytest.raises(ValueError):
        validate_manifest({"id": "x", "kind": "unknown", "transport": "stdio"})


def test_registration_list_removal_and_isolation(tmp_path):
    a = Factbase(tmp_path / "a")
    b = Factbase(tmp_path / "b")
    a.plugin_register(manifest=manifest())
    assert a.plugin_list() == [manifest()]
    assert b.plugin_list() == []
    with pytest.raises(ValueError, match="duplicate"):
        a.plugin_register(manifest=manifest())
    assert a.plugin_remove("demo") == {"id": "demo", "removed": True}
    assert a.plugin_list() == []


def test_register_from_local_manifest(tmp_path):
    source = tmp_path / "plugin.json"
    source.write_text(json.dumps(manifest("http-demo")))
    project = Factbase(tmp_path / "project")
    assert project.plugin_register(path=str(source))["id"] == "http-demo"
    assert (tmp_path / "project" / ".factbase" / "plugins.json").is_file()
