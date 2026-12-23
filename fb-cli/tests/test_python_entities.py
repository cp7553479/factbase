"""Python knowledge entities: declaration, registration, live read and discovery."""

import json
import sys
import time

import pytest

from factbase_cli import Factbase
from factbase_cli.cli import main
from factbase_cli.integrations.okf import declaration

HELPER = """\
from pathlib import Path


def rows(limit):
    return [{"fy": f"FY{2026 - n}", "revenue": "66.72"} for n in range(limit)]


def touch(path):
    Path(path).write_text("executed")
"""

ENTITY = """\
from helpers import db

FACTBASE_ENTITY = {
    "name": "Apple China Revenue",
    "description": "Apple revenue in China by fiscal year",
    "url": "entities/revenue.py",
    "keywords": ["Apple", "China", "revenue"],
    "aliases": ["china-revenue"],
    "parameters": {"limit": "integer"},
}


def get(context, params):
    print("stdout noise")
    if params.get("touch"):
        db.touch(params["touch"])
    return {
        "sql": "select fiscal_year, revenue from china_revenue",
        "project": context["project"],
        "id": context["id"],
        "rows": db.rows(int(params.get("limit", 3))),
    }
"""


@pytest.fixture
def p(tmp_path):
    project = Factbase(tmp_path / "kb")
    project.init()
    for name, text in (("helpers/db.py", HELPER), ("entities/revenue.py", ENTITY)):
        write(project, name, text)
    return project


def write(project, name, text):
    path = project.root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


def entity(name, body):
    return (
        f'FACTBASE_ENTITY = {{"name": "{name}", "description": "test entity", '
        f'"url": "entities/{name}.py"}}\n' + body
    )


def cli(monkeypatch, capsys, root, *args, code=0):
    monkeypatch.setattr(sys, "argv", ["factbase", "--project", str(root), *args])
    assert main() == code
    output = capsys.readouterr()
    return output.err if code else output.out


def test_declaration_is_literal_metadata_and_never_executes():
    declared = "FACTBASE_ENTITY = {'name': 'N', 'description': 'D', 'url': 'n.py'}\n"
    assert declaration("n.py", ("raise RuntimeError('must not run')\n" + declared).encode()) == {
        "name": "N",
        "description": "D",
        "url": "n.py",
    }
    # Only a name, description or url that is a string with content counts.
    assert declaration(
        "n.py", b"FACTBASE_ENTITY = {'name': '  N  ', 'url': 7, 'description': ' '}\n"
    ) == {"name": "N"}
    # Ordinary scripts, sources Python cannot parse and nested or non-literal
    # declarations are plain resources: nothing is imported, executed or
    # rejected at scan time.
    for source in (
        b"print('ordinary script')\n",
        b"def broken(:\n",
        "x = '\xff'".encode("latin-1"),
        ("if True:\n    " + declared).encode(),
        b"FACTBASE_ENTITY = dict(name='N')\n",
    ):
        assert declaration("n.py", source) is None
    with pytest.raises(ValueError, match="FACTBASE_ENTITY must be a dict literal"):
        declaration("n.py", b"FACTBASE_ENTITY = True\n")


def test_a_bom_or_coding_cookie_does_not_hide_a_declaration(p):
    declared = "FACTBASE_ENTITY = {'name': 'N', 'description': 'D', 'url': 'entities/%s.py'}\n"
    body = "\n\ndef get(context, params):\n    return 'café'\n"
    sources = {
        "bom": ("\ufeff" + declared % "bom" + body).encode(),
        "latin": ("# -*- coding: latin-1 -*-\n" + declared % "latin" + body).encode("latin-1"),
    }
    for name, source in sources.items():
        write(p, f"entities/{name}.py", "").write_bytes(source)
        assert p.register(f"entities/{name}.py").entity.name == "N"
        assert p.read(name)["data"] == {"data": "café"}


def test_register_binds_declared_metadata_and_revisions(p, tmp_path):
    row = p.register("entities/revenue.py")
    assert (row.entity.id, row.entity.name, row.entity.type) == (
        "revenue",
        "Apple China Revenue",
        "entity",
    )
    stored = p.read("revenue", raw=True)
    assert stored.provenance["meta"]["description"] == "Apple revenue in China by fiscal year"
    assert stored.provenance["meta"]["parameters"] == {"limit": "integer"}
    assert p.read("revenue", rev=1).entity.rev == 1

    write(p, "entities/notes.py", entity("notes", "def get(context, params):\n    return {}\n"))
    typed = p.register("entities/notes.py", id="notes-2024", type="dataset")
    assert (typed.entity.id, typed.entity.type) == ("notes-2024", "dataset")

    # A declared semantic type is used like a Markdown header's; --type overrides it.
    write(p, "entities/typed.py", "FACTBASE_ENTITY = {'name': 'Typed', 'type': 'dataset'}\n")
    assert p.register("entities/typed.py").entity.type == "dataset"
    write(
        p, "entities/typed.py", "FACTBASE_ENTITY = {'name': 'Typed', 'type': 'dataset'}\n# edited\n"
    )
    assert p.register("entities/typed.py", type="table", expected=1).entity.type == "table"

    write(p, "entities/revenue.py", ENTITY + "\n# edited\n")
    with pytest.raises(ValueError, match="revision conflict"):
        p.register("entities/revenue.py")
    assert p.register("entities/revenue.py", expected=1).entity.rev == 2
    assert p.read("revenue")["ref"] == "factbase://revenue#2"


def test_register_rejects_files_that_are_not_declared_entities(p):
    write(p, "entities/tool.py", "print('an ordinary script')\n")
    with pytest.raises(ValueError, match="not a declared Python entity: entities/tool.py"):
        p.register("entities/tool.py")
    with pytest.raises(ValueError, match="missing: tool"):
        p.read("tool", raw=True)
    write(p, "entities/flag.py", "FACTBASE_ENTITY = True\n")
    with pytest.raises(ValueError, match="FACTBASE_ENTITY must be a dict literal"):
        p.register("entities/flag.py")
    write(
        p,
        "entities/other.py",
        entity("other", "").replace("entities/other.py", "entities/revenue.py"),
    )
    with pytest.raises(ValueError, match="entity url mismatch: entities/revenue.py"):
        p.register("entities/other.py")
    with pytest.raises(ValueError, match="entity name mismatch: Apple China Revenue"):
        p.put("Other", "entity", {"path": "entities/revenue.py"}, id="revenue")
    write(p, "entities/kind.py", "FACTBASE_ENTITY = {'name': 'Kinded', 'kind': 'python'}\n")
    with pytest.raises(ValueError, match="declare type, not kind"):
        p.register("entities/kind.py")


def test_missing_metadata_never_blocks_writing_reading_or_search(p):
    cases = {
        "bare": ("{}", "bare", None),
        "unnamed": ("{'description': 'Only described'}", "unnamed", "Only described"),
        "undescribed": (
            "{'name': 'Named only', 'url': 'entities/undescribed.py'}",
            "Named only",
            None,
        ),
        "unlocated": ("{'name': 'No url', 'description': 'Without url'}", "No url", "Without url"),
        "blank": ("{'name': '', 'description': '', 'url': ''}", "blank", None),
        "padded": ("{'name': '  ', 'url': '  ', 'description': '   '}", "padded", None),
        "numbered": ("{'name': 7, 'url': True, 'description': 7}", "numbered", None),
        "listed": (
            "{'name': ['a'], 'url': ['entities/listed.py'], 'description': ['a']}",
            "listed",
            None,
        ),
        "trimmed": (
            "{'name': '  Trimmed  ', 'url': ' entities/trimmed.py ', 'description': ' Padded around '}",
            "Trimmed",
            "Padded around",
        ),
        "signed": ("{'author': 'research-team'}", "signed", None),
    }
    for name, (declared, title, description) in cases.items():
        write(
            p,
            f"entities/{name}.py",
            f"FACTBASE_ENTITY = {declared}\n\n\ndef get(context, params):\n    return {name!r}\n",
        )
        assert p.register(f"entities/{name}.py").entity.name == title
        result = p.read(name)
        assert (result["name"], result["url"], result["data"]) == (
            title,
            f"entities/{name}.py",
            {"data": name},
        )
        listed = [
            p.search(name, scope="python")["items"],
            p.list("/files/entities")["items"],
        ]
        for hit in (next(i for i in items if i["id"] == name) for items in listed):
            assert (hit["name"], hit["url"]) == (title, f"entities/{name}.py")
            assert ("description" in hit) == (description is not None)
            assert hit.get("description") == description
    assert p.read("signed", raw=True).provenance["meta"] == {"author": "research-team"}
    assert p.read("blank", raw=True).provenance["meta"] == {}

    # A file without a declared name keeps the name it is written with.
    write(p, "entities/nameless.py", "FACTBASE_ENTITY = {}\n")
    assert (
        p.put("Given", "entity", {"path": "entities/nameless.py"}, id="nameless").entity.name
        == "Given"
    )
    assert p.write("nameless", expected=1).entity.name == "Given"


def test_live_read_runs_get_with_params_in_the_project(p):
    p.register("entities/revenue.py")
    result = p.read("revenue", params={"limit": 2})
    assert result["id"] == "revenue"
    assert result["ref"] == "factbase://revenue#1"
    assert (result["name"], result["type"], result["url"]) == (
        "Apple China Revenue",
        "entity",
        "entities/revenue.py",
    )
    assert result["refreshed_at"]
    assert result["data"] == {
        "sql": "select fiscal_year, revenue from china_revenue",
        "project": str(p.root.resolve()),
        "id": "revenue",
        "rows": [{"fy": "FY2026", "revenue": "66.72"}, {"fy": "FY2025", "revenue": "66.72"}],
    }
    assert len(p.read("revenue")["data"]["rows"]) == 3


def test_live_read_bounds_rows_bytes_and_waiting(p):
    p.register("entities/revenue.py")
    result = p.read("revenue", params={"limit": 5}, max_rows=2)
    assert len(result["data"]["rows"]) == 2
    assert result["data"]["truncated"] is True
    with pytest.raises(
        RuntimeError, match="provider revenue failed: ValueError: result exceeds max_bytes=200"
    ):
        p.read("revenue", max_bytes=200)
    write(
        p,
        "entities/slow.py",
        entity("slow", "import time\ndef get(context, params):\n    time.sleep(30)\n"),
    )
    p.register("entities/slow.py")
    started = time.monotonic()
    with pytest.raises(TimeoutError, match="provider slow timeout after 1s"):
        p.read("slow", timeout=1)
    assert time.monotonic() - started < 10


@pytest.mark.parametrize(
    ("body", "message"),
    [
        ("def get(context, params):\n    raise ValueError('bad query')\n", "ValueError: bad query"),
        ("def get(**params):\n    return {}\n", "TypeError"),
        ("def fetch(context, params):\n    return {}\n", "TypeError: python entity needs get"),
    ],
)
def test_live_read_failure_names_the_cause(p, body, message):
    write(p, "entities/broken.py", entity("broken", body))
    p.register("entities/broken.py")
    with pytest.raises(RuntimeError, match="provider broken failed: " + message):
        p.read("broken")


def test_live_read_encodes_database_values(p):
    source = entity(
        "values",
        "import datetime\n"
        "from decimal import Decimal\n"
        "def get(context, params):\n"
        "    return {'rows': [{'day': datetime.date(2024, 9, 28), "
        "'at': datetime.datetime(2024, 9, 28, 8, 0), 'amount': Decimal('66.72'), "
        "'ratio': 0.5}], 'list': [1, 2]}\n",
    )
    write(p, "entities/values.py", source)
    p.register("entities/values.py")
    assert p.read("values")["data"] == {
        "rows": [
            {"day": "2024-09-28", "at": "2024-09-28T08:00:00", "amount": "66.72", "ratio": 0.5}
        ],
        "list": [1, 2],
    }


def test_live_read_keeps_stdout_for_the_result(p):
    write(
        p,
        "entities/noisy.py",
        entity(
            "noisy",
            "import subprocess\n"
            "import sys\n"
            "def get(context, params):\n"
            "    subprocess.run([sys.executable, '-c', \"print('grandchild noise')\"], check=True)\n"
            "    print('entity noise')\n"
            "    return [{'n': 1}]\n",
        ),
    )
    p.register("entities/noisy.py")
    assert p.read("noisy")["data"] == {"data": [{"n": 1}]}
    with pytest.raises(ValueError, match="params must be a JSON object"):
        p.read("noisy", params=[1])


def test_only_a_live_read_executes_the_entity(p, tmp_path):
    p.register("entities/revenue.py")
    marker = tmp_path / "ran"
    options = {"params": {"touch": str(marker)}}
    p.snapshot("registered")

    assert p.read("revenue", raw=True).entity.content.path == "entities/revenue.py"
    assert p.read("revenue", rev=1).entity.id == "revenue"
    assert p.read("revenue", as_of="registered").entity.id == "revenue"
    safe = Factbase(tmp_path / "kb", safe=True)
    assert safe.read("revenue", raw=True).entity.id
    assert not marker.exists()
    for fixed in ({"raw": True}, {"rev": 1}, {"as_of": "registered"}):
        with pytest.raises(ValueError, match="params applies only to a live read"):
            p.read("revenue", **fixed, **options)
    with pytest.raises(ValueError, match="skipped by --safe"):
        safe.read("revenue", **options)
    assert not marker.exists()

    assert p.read("revenue", **options)["data"]["rows"]
    assert marker.read_text() == "executed"


def test_undeclared_drifted_and_shadowing_files_never_execute(p, tmp_path):
    marker = tmp_path / "ran"
    script = "from pathlib import Path\nPath(%r).write_text('executed')\n" % str(marker)
    write(p, "entities/tool.py", script)
    p.put("Tool", "script", {"path": "entities/tool.py"}, id="tool")
    assert p.read("tool").entity.content.path == "entities/tool.py"
    with pytest.raises(ValueError, match="entities/ghost.py"):
        p.read("entities/ghost.py")

    p.register("entities/revenue.py")
    write(p, "entities/revenue.py", ENTITY + "\n")
    with pytest.raises(ValueError, match="resource revision unavailable: revenue#1"):
        p.read("revenue", params={"touch": str(marker)})
    assert p.write("revenue", expected=1).entity.rev == 2
    assert p.read("revenue", params={"touch": str(marker)})["data"]["rows"]
    marker.unlink()

    # A project module named like a standard-library module stays untouched.
    for name in ("json.py", "types.py"):
        write(p, name, script)
    assert p.read("revenue")["data"]["rows"] and not marker.exists()

    write(p, "entities/revenue.py", script)
    assert p.write("revenue", expected=2).entity.rev == 3
    assert p.read("revenue").entity.content.path == "entities/revenue.py"
    assert p.read("revenue", raw=True).provenance["meta"] == {}
    assert not marker.exists()


def test_markdown_entities_read_as_before_next_to_a_python_entity(p):
    p.register("entities/revenue.py")
    p.write("apple", path="entities/apple.md", body=APPLE)
    note = p.read("apple")
    assert note.entity.content.value == "# Apple\n\nFacts stay in the file.\n"
    assert note.entity.content.path == "entities/apple.md"
    assert note.provenance["origin"] == "original"
    with pytest.raises(ValueError, match="params applies only to a live read"):
        p.read("apple", params={"limit": 1})
    assert p.read("apple", raw=True).provenance["meta"]["description"] == "Apple Inc. profile"
    assert p.read("apple", rev=1).entity.id == "apple"
    assert p.read("revenue")["data"]["rows"]


def test_a_provider_field_in_user_data_never_marks_an_entity(p, tmp_path):
    marker = tmp_path / "ran"
    p.write("apple", path="entities/apple.md", body=APPLE)
    p.write("apple", expected=1, data={"title": "Apple", "provider": "python"})
    p.write("record", data={"title": "Record", "provider": "python"})

    assert p.read("apple").entity.content.value == "# Apple\n\nFacts stay in the file.\n"
    assert p.read("record").entity.content.value == {"provider": "python"}
    for key in ("apple", "record"):
        with pytest.raises(ValueError, match="params applies only to a live read"):
            p.read(key, params={"touch": str(marker)})
    assert p.search("record", scope="python")["items"] == []
    assert not marker.exists()


README = (
    "---\nname: Entities\ndescription: Authored and dynamic knowledge.\n---\n# Entities\n\nBody.\n"
)
APPLE = (
    "---\nid: apple\ntype: company\ndescription: Apple Inc. profile\n"
    "keywords: [Apple, iPhone]\naliases: [AAPL]\n---\n# Apple\n\nFacts stay in the file.\n"
)


def test_search_and_list_expose_metadata_without_executing(p, tmp_path, monkeypatch):
    p.register("entities/revenue.py")
    p.write("readme", path="entities/README.md", body=README)
    p.write("apple", path="entities/apple.md", body=APPLE)
    marker = tmp_path / "ran"
    monkeypatch.setenv("FACTBASE_RAN", str(marker))
    write(
        p,
        "entities/guard.py",
        entity(
            "guard",
            "import os\nopen(os.environ['FACTBASE_RAN'], 'w').close()\ndef get(c, p):\n    return {}\n",
        ),
    )
    p.register("entities/guard.py")

    hit = next(i for i in p.search("china")["items"] if i["id"] == "revenue")
    assert (hit["name"], hit["description"], hit["url"]) == (
        "Apple China Revenue",
        "Apple revenue in China by fiscal year",
        "entities/revenue.py",
    )
    assert hit["keywords"] == ["Apple", "China", "revenue"]
    assert hit["source_kind"] == "python"
    assert "rows" not in hit
    assert [i["id"] for i in p.search("china", scope="python")["items"]] == ["revenue"]
    assert "revenue" not in {i["id"] for i in p.search("china", scope="entity")["items"]}
    note = next(i for i in p.search("iphone")["items"] if i["id"] == "apple")
    assert (note["description"], note["keywords"], note["aliases"], note["url"]) == (
        "Apple Inc. profile",
        ["Apple", "iPhone"],
        ["AAPL"],
        "entities/apple.md",
    )
    assert [r["id"] for r in p.resolve("china-revenue")] == ["revenue"]
    assert [r["id"] for r in p.resolve("AAPL")] == ["apple"]

    roots = p.list()["items"]
    assert {i["name"] for i in roots} == {
        "files",
        "entities",
        "relations",
        "types",
        "topics",
        "views",
    }
    assert all(
        i["directory"] is True and i["url"] == "/" + i["name"] and i["description"] for i in roots
    )
    (entities,) = p.list("files")["items"]
    assert (entities["name"], entities["directory"], entities["description"]) == (
        "entities",
        True,
        "Authored and dynamic knowledge.",
    )
    children = p.list("/files/entities")["items"]
    assert {(i["url"], i["name"]) for i in children} == {
        ("entities/README.md", "Entities"),
        ("entities/apple.md", "apple"),
        ("entities/guard.py", "guard"),
        ("entities/revenue.py", "Apple China Revenue"),
    }
    assert all(i["directory"] is False and i["description"] for i in children)
    p.write("sources", path="sources/README.md", body="# Sources\n\nQuarterly filings.\n")
    p.write("drafts", path="drafts/README.md", body="# Drafts\n")
    listed = {i["name"]: i for i in p.list("files")["items"]}
    assert [listed[name].get("description") for name in ("drafts", "entities", "sources")] == [
        None,
        "Authored and dynamic knowledge.",
        "Quarterly filings.",
    ]
    assert {i["id"] for i in p.list("entities")["items"]} == {
        "readme",
        "apple",
        "guard",
        "revenue",
        "sources",
        "drafts",
    }
    definitions = p.list("types")["items"]
    assert "entity" in {i["name"] for i in definitions}
    assert all(i["type"] == "type" and i["directory"] is False for i in definitions)
    assert p.read("/types/company").entity.type == "type"
    assert [i["id"] for i in p.list("/types/company")["items"]] == ["apple"]
    page = p.list("entities", limit=2)
    assert len(page["items"]) == 2 and page["truncated"] is True and page["next_offset"] == 2
    assert not marker.exists()


def test_cli_registers_and_reads_with_params(p, monkeypatch, capsys):
    out = cli(monkeypatch, capsys, p.root, "register", "entities/revenue.py", "--json")
    assert json.loads(out)["entity"]["name"] == "Apple China Revenue"
    result = json.loads(
        cli(monkeypatch, capsys, p.root, "read", "revenue", "--params", '{"limit": 1}', "--json")
    )
    assert result["data"]["rows"] == [{"fy": "FY2026", "revenue": "66.72"}]
    assert result["url"] == "entities/revenue.py"
    write(p, "entities/tool.py", "print('ordinary')\n")
    error = json.loads(
        cli(monkeypatch, capsys, p.root, "register", "entities/tool.py", "--json", code=2)
    )
    assert error["error"] == "not a declared Python entity: entities/tool.py"
