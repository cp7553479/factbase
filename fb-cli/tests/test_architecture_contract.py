"""Independent acceptance checks; these are not Factbase product features."""

from pathlib import Path

from factbase_cli.factbase import Factbase

ROOT = Path(__file__).parents[2]
EXPECTED_COMMANDS = {
    "full-text-search",
    "capture",
    "put",
    "observe",
    "derive-observation",
    "resource",
    "fetch",
    "describe",
    "vocabulary",
    "init",
    "schema",
    "write",
    "read",
    "resolve",
    "update",
    "delete",
    "recover",
    "revert",
    "history",
    "diff",
    "snapshot",
    "reindex",
    "sync",
    "relate",
    "infer",
    "link",
    "unlink",
    "path",
    "trace",
    "query",
    "connector-describe",
    "connector-query",
    "discover",
    "view-schema",
    "view-query",
    "apply",
    "present",
    "cite",
    "search",
    "glob",
    "ls",
    "tree",
    "edit",
    "eval",
    "render",
    "check",
    "import-text",
    "pdf",
    "okf-import",
    "okf-catalog",
    "okf-export",
    "rdf-export",
    "reason",
    "plugin-list",
    "plugin-register",
    "plugin-remove",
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
}


def test_cli_registry_and_skill_inventory_stay_in_parity():
    assert {
        value.operation.name
        for cls in Factbase.__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation")
    } == EXPECTED_COMMANDS
    skill = (ROOT / "SKILL.md").read_text()
    for command in EXPECTED_COMMANDS:
        assert f"`{command}`" in skill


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
