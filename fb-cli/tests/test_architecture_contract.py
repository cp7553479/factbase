"""Independent acceptance checks; these are not Factbase product features."""

import re
import subprocess
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from factbase_cli import store
from factbase_cli.application import OperationSpec
from factbase_cli.factbase import Factbase

ROOT = Path(__file__).parents[2]
EXPECTED_COMMANDS = {
    "full-text-search",
    "put",
    "observe",
    "derive-observation",
    "describe",
    "vocabulary",
    "init",
    "schema",
    "read",
    "resolve",
    "update",
    "delete",
    "log",
    "add",
    "remove",
    "triples",
    "subjects",
    "predicates",
    "objects",
    "path",
    "trace",
    "query",
    "connector-describe",
    "connector-query",
    "discover",
    "view-schema",
    "view-query",
    "apply",
    "cite",
    "find",
    "edit",
    "eval",
    "render",
    "check",
    "type-define",
    "type-list",
    "type-describe",
    "property-define",
    "property-list",
    "property-describe",
    "relation-define",
    "relation-list",
    "relation-describe",
    "validate",
    "register",
    "ls",
}


def test_cli_registry_and_skill_inventory_stay_in_parity():
    assert {
        value.operation.name
        for cls in Factbase.__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation") and value.operation.public
    } == EXPECTED_COMMANDS
    skill = (ROOT / "SKILL.md").read_text()
    for command in EXPECTED_COMMANDS:
        assert f"`{command}`" in skill


def test_an_operation_is_a_write_when_its_mode_says_so():
    def handler(store, key: str):
        return {}

    written = OperationSpec.from_handler("trial", handler, mode="write", write=True)
    assert (written.mode, written.write, written.commit) == ("write", True, None)
    assert OperationSpec.from_handler("trial", handler).write is False


@pytest.mark.parametrize("skill", [ROOT / "SKILL.md", ROOT / ".agents" / "skills" / "docs-writer" / "SKILL.md"])
def test_skill_frontmatter_meets_the_standard_skill_checks(skill):
    _, frontmatter, _ = skill.read_text().split("---\n", 2)
    meta = YAML(typ="safe").load(frontmatter)
    assert set(meta) <= {"name", "description", "license", "allowed-tools", "metadata"}
    assert re.fullmatch(r"[a-z0-9-]{1,64}", meta["name"])
    assert isinstance(meta["description"], str) and meta["description"]
    assert len(meta["description"]) <= 1024
    assert "<" not in meta["description"] and ">" not in meta["description"]


def test_private_revision_helpers_are_not_application_commands(tmp_path):
    project = Factbase(tmp_path / "private-helpers")
    for command in ("write", "link", "relate", "unlink", "list", "search"):
        assert not hasattr(project, command)
        assert command not in project._operations(project.application)
    for command in ("diff", "present", "restore", "snapshot", "write", "link", "relate", "unlink"):
        with pytest.raises(ValueError, match="unknown command"):
            project.call(command)


def test_init_git_is_best_effort_and_logged(tmp_path, monkeypatch):
    project = Factbase(tmp_path / "git-project")
    result = project.init(git=True)
    assert result["git"]["requested"] is True
    assert result["git"]["initialized"] is True
    assert (project.root / ".git").is_dir()
    events = (project.root / ".factbase" / "activity.jsonl").read_text()
    assert '"operation":"git-init"' in events

    project.put("item", "note", {"value": "kept"}, id="item")
    assert project.read("item").entity.content.value == "kept"

    failed = Factbase(tmp_path / "failed-git")
    subprocess_result = subprocess.CompletedProcess(
        ["git", "init"], returncode=1, stdout="", stderr="blocked"
    )
    monkeypatch.setattr(store.subprocess, "run", lambda *args, **kwargs: subprocess_result)
    result = failed.init(git=True)
    assert result["git"]["initialized"] is False
    failed.put("item", "note", {"value": "kept"}, id="item")


def test_architecture_contract_names_all_adapters_and_boundaries():
    contract = (ROOT / "docs/semantic-contract.md").read_text()
    for term in (
        "Application Service",
        "CLI",
        "SDK",
        "HTTP API",
        "MCP",
        "Store",
        "Entity/Relation",
        "Ontology/RDF/OWL",
        "Vector candidate index",
        "Connector",
        "OKF providers",
        "渐进式披露",
        "budget",
    ):
        assert term in contract


def test_acceptance_infrastructure_is_separate_from_product_core():
    assert (ROOT / "tests").is_dir()
    assert (ROOT / "tests/fixtures").is_dir()
    assert (ROOT / "tests/docs").is_dir()
    assert "acceptance" in (ROOT / "tests/docs/README.md").read_text()
