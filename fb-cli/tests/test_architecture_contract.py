"""Independent acceptance checks; these are not Factbase product features."""

import re
import subprocess
from pathlib import Path

import pytest
from factbase_cli import store
from factbase_cli.application import OperationSpec
from factbase_cli.cli import TYPES, build_parser
from factbase_cli.factbase import Factbase
from ruamel.yaml import YAML

ROOT = Path(__file__).parents[2]
SAMPLE = {"str": "x", "int": "3", "dict": '{"k": 1}', "list": "[1]", "float": "1.5"}


def test_skill_lists_each_public_operation(tmp_path):
    skill = (ROOT / "SKILL.md").read_text()
    for command in Factbase(tmp_path / "skill").schema()["operations"]:
        assert f"`{command}`" in skill


def test_cli_commands_mirror_public_operations(tmp_path):
    """Each public operation is one CLI command that takes every SDK parameter under its dashed name."""
    operations = Factbase(tmp_path / "cli").schema()["operations"]
    parser = build_parser(operations)
    for name, spec in operations.items():
        argv, expected = ["--project", str(tmp_path / "cli"), name, "--json"], {"command": name, "json": True}
        for key, param in spec["parameters"].items():
            option = key if param["positional"] else "--" + key.replace("_", "-")
            if param["type"] == "bool":
                expected[key] = True
                argv.append(option)
            elif param["positional"]:
                expected[key] = TYPES[param["type"]](SAMPLE[param["type"]])
                argv.append(SAMPLE[param["type"]])
            else:
                expected[key] = TYPES[param["type"]](SAMPLE[param["type"]])
                argv += [option, SAMPLE[param["type"]]]
        args = vars(parser.parse_args(argv))
        for own in ("project", "actor", "safe"):
            del args[own]
        assert args == expected, name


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


def test_private_helpers_are_not_application_commands(tmp_path):
    project = Factbase(tmp_path / "private-helpers")
    public = project.schema()["operations"]
    for spec in project._operations(project.application).values():
        if not spec.public:
            assert spec.name not in public
            with pytest.raises(ValueError, match="unknown command"):
                project.call(spec.name)


def test_init_git_is_best_effort_and_logged(tmp_path, monkeypatch):
    project = Factbase(tmp_path / "git-project")
    result = project.init(git=True)
    assert result["git"]["requested"] is True
    assert result["git"]["initialized"] is True
    assert (project.root / ".git").is_dir()
    events = (project.root / ".factbase" / "activity.jsonl").read_text()
    assert '"operation":"git-init"' in events

    project.write({"value": "kept"}, id="item", rdfs_label="item", rdf_type="note")
    assert project.read("item").entity.value == "kept"

    failed = Factbase(tmp_path / "failed-git")
    subprocess_result = subprocess.CompletedProcess(
        ["git", "init"], returncode=1, stdout="", stderr="blocked"
    )
    monkeypatch.setattr(store.subprocess, "run", lambda *args, **kwargs: subprocess_result)
    result = failed.init(git=True)
    assert result["git"]["initialized"] is False
    failed.write({"value": "kept"}, id="item", rdfs_label="item", rdf_type="note")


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
