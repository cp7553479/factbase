"""Template export, and the reference template of database entities."""

import ast
import json
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

from factbase_cli import Factbase

ROOT = Path(__file__).resolve().parents[2]
EXPORT = ROOT / "scripts" / "export_template.py"
TEMPLATE = ROOT / "references" / "templates" / "research-project"
README = """\
---
name: Company research
description: Research plan for one listed company
type: note
keywords: [company, annual report]
template: true
---
# Apple

Fiscal 2024 revenue was 391.028 billion USD.
"""
APPLE = """\
---
id: apple
name: Apple Inc.
description: Consumer electronics company
type: company
keywords: [Apple, iPhone]
aliases: [AAPL]
listed: 1980-12-12
---
Apple Inc. is headquartered in Cupertino.
"""
REVENUE = """\
from decimal import Decimal

from helpers import db

FACTBASE_ENTITY = {
    "name": "Apple China Revenue",
    "description": "Apple revenue in China by fiscal year",
    "url": "entities/revenue.py",
    "keywords": ["Apple", "China", "revenue"],
    "parameters": {"limit": "integer"},
    "source": {"name": "financial_db", "admin": "vincent"},
    "author": "vincent",
}


def get(context, params):
    sql = "SELECT fiscal_year, revenue FROM china_revenue LIMIT ?"
    return {"sql": sql, "rows": db.query(context["project"], "sqlite", sql, (params["limit"],))}
"""
ENV = "# local settings\nexport PGHOST=db.internal\nPGPASSWORD=local-only\nSQLITE_PATH=data/knowledge.sqlite\n"
FAKE_DRIVER = """\

def connect(engine):
    # Test double: the cursor interface shared by psycopg, PyMySQL and sqlite3.
    import json
    from pathlib import Path

    class Cursor:
        description = [("table_schema",), ("table_name",)]

        def execute(self, sql, params=None):
            Path("driver.json").write_text(json.dumps([engine, sql, params]))

        def fetchall(self):
            return [("public", "revenue")]

        def close(self):
            pass

    class Connection:
        def cursor(self):
            return Cursor()

        def close(self):
            pass

    return Connection()
"""


def build(root, files):
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def export(source, destination, *args, code=0):
    run = subprocess.run(
        [sys.executable, str(EXPORT), str(source), str(destination), *args],
        capture_output=True,
        text=True,
    )
    assert run.returncode == code, run.stderr
    return json.loads(run.stdout or run.stderr)


@pytest.fixture
def project(tmp_path):
    source = tmp_path / "instance"
    build(
        source,
        {
            "README.md": README,
            "entities/apple.md": APPLE,
            "entities/revenue.py": REVENUE,
            "helpers/db.py": (TEMPLATE / "helpers" / "db.py").read_text(),
            ".env": ENV,
            ".env.example": "PGHOST=\nPGUSER=\n",
            ".env.local": "PGPASSWORD=other\n",
            "data/knowledge.sqlite": "database",
            "data/activity.jsonl": "log",
            ".factbase/activity.jsonl": "log",
            ".venv/lib/x.py": "x = 1\n",
        },
    )
    (source / "entities" / "linked.py").symlink_to(source / "entities" / "revenue.py")
    (source / "notes" / "drafts").mkdir(parents=True)
    return source


def test_export_keeps_structure_field_names_and_code_without_instance_values(project, tmp_path):
    report = export(project, tmp_path / "template", "--include", ".jsonl")
    assert report["files"] == [
        ".env.example",
        "README.md",
        "data/activity.jsonl",
        "entities/apple.md",
        "entities/revenue.py",
        "helpers/db.py",
    ]
    assert report["skipped"] == [
        ".env.local",
        ".factbase/",
        ".venv/",
        "data/knowledge.sqlite",
        "entities/linked.py",
    ]
    out = tmp_path / "template"
    assert (out / "notes" / "drafts").is_dir()
    assert (out / "README.md").read_text() == (
        "---\nname: Company research\ndescription: Research plan for one listed company\ntype: note\nkeywords: [company, annual report]\ntemplate: true\n---\n"
    )
    assert (out / "entities" / "apple.md").read_text() == (
        "---\nid: ''\nname: ''\ndescription: ''\ntype: ''\nkeywords: []\naliases: []\nlisted: ''\n---\n"
    )
    assert (out / ".env.example").read_text() == "PGHOST=\nPGPASSWORD=\nSQLITE_PATH=\nPGUSER=\n"
    assert (out / "data" / "activity.jsonl").read_text() == "log"
    assert (out / "helpers" / "db.py").read_bytes() == (TEMPLATE / "helpers" / "db.py").read_bytes()
    exported = (out / "entities" / "revenue.py").read_text()
    node = next(
        n
        for n in ast.parse(exported).body
        if isinstance(n, ast.Assign) and n.targets[0].id == "FACTBASE_ENTITY"
    )
    assert ast.literal_eval(node.value) == {
        "name": "",
        "description": "",
        "url": "entities/revenue.py",
        "keywords": [],
        "parameters": {"limit": "integer"},
        "source": {"name": "", "admin": ""},
        "author": "",
    }
    assert (
        "".join(exported.splitlines(keepends=True)[node.end_lineno :])
        == REVENUE[REVENUE.index("\n\n\ndef get") + 1 :]
    )
    assert "Apple" not in exported and "vincent" not in exported


def test_export_aborts_before_writing_on_a_credential_or_a_redacted_term(project, tmp_path):
    out = tmp_path / "template"
    report = export(project, out, "--redact", "Research", code=2)
    assert report == {
        "error": "export aborted: README.md:2 contains Research; README.md:3 contains Research"
    }
    assert not out.exists()

    helper = project / "helpers" / "db.py"
    helper.write_text('DSN = "postgresql://analyst:toorpass@db:5432/research"\n')
    report = export(project, out, code=2)
    assert report["error"] == "export aborted: helpers/db.py:1 possible credential"
    assert not out.exists()


def test_reference_template_registers_and_serves_each_engine(tmp_path, monkeypatch):
    names = {"postgres": "PostgreSQL tables", "mysql": "MySQL tables", "sqlite": "SQLite tables"}
    root = tmp_path / "research"
    shutil.copytree(TEMPLATE, root)
    project = Factbase(root)
    project.init()
    for engine, name in names.items():
        row = project.register(f"entities/{engine}_example.py")
        assert (row.entity.id, row.entity.name) == (f"{engine}_example", name)
    assert {i["url"] for i in project.search("tables", scope="python")["items"]} == {
        f"entities/{engine}_example.py" for engine in names
    }

    monkeypatch.delenv("SQLITE_PATH", raising=False)
    (root / ".env").write_text("SQLITE_PATH=data/knowledge.sqlite\n")
    with pytest.raises(RuntimeError, match="unable to open database file"):
        project.read("sqlite_example")
    (root / "data").mkdir()
    db = sqlite3.connect(root / "data" / "knowledge.sqlite")
    db.execute("CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)")
    db.commit()
    db.close()
    result = project.read("sqlite_example", params={"limit": 5})
    assert result["name"] == "SQLite tables"
    assert result["data"] == {
        "sql": "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name LIMIT ?",
        "rows": [{"name": "revenue"}],
    }

    (root / "helpers" / "db.py").write_text((root / "helpers" / "db.py").read_text() + FAKE_DRIVER)
    for engine in ("postgres", "mysql"):
        result = project.read(f"{engine}_example", params={"limit": 3})
        assert result["name"] == names[engine]
        assert result["data"]["rows"] == [{"table_schema": "public", "table_name": "revenue"}]
        sent, params = json.loads((root / "driver.json").read_text())[1:]
        assert sent == result["data"]["sql"] and "LIMIT %s" in sent and params == [3]
