"""Template export and independent database examples."""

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
EXAMPLES = ROOT / "references" / "entities"
HELPER = EXAMPLES / "db.py"
README = """\
---
rdfs:label: Company research
rdfs:comment: Research plan for one listed company
rdf:type: note
keywords: [company, annual report]
template: true
---
# Apple

Fiscal 2024 revenue was 391.028 billion USD.
"""
APPLE = """\
---
id: apple
rdfs:label: Apple Inc.
rdfs:comment: Consumer electronics company
rdf:type: company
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
    "rdfs:label": "Apple China Revenue",
    "rdfs:comment": "Apple revenue in China by fiscal year",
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
BOM = """\
FACTBASE_ENTITY = {"rdfs:label": "Bom", "url": "entities/bom.py"}


def get(context, params):
    return {"value": "kept"}
"""
METRICS = '''\
from helpers import db


def by_period(project, engine, table, periods):
    """Amounts of TABLE for the given periods, in period order; no period selects no row."""
    if not periods:
        return []
    marks = "?" if engine == "sqlite" else "%s"
    sql = f"SELECT period, amount FROM {table} WHERE period IN ({', '.join([marks] * len(periods))}) ORDER BY period"
    return db.query(project, engine, sql, tuple(periods))
'''
POSTGRES_PERIODS = """\
from helpers import metrics

FACTBASE_ENTITY = {"rdfs:label": "Net sales on PostgreSQL", "url": "entities/postgres_periods.py"}


def get(context, params):
    return {"rows": metrics.by_period(context["project"], "postgres", "net_sales", params["periods"])}
"""
NET_SALES = """\
from helpers import metrics

FACTBASE_ENTITY = {
    "rdfs:label": "Apple Net Sales",
    "rdfs:comment": "Apple total net sales by fiscal quarter",
    "url": "entities/net_sales.py",
    "keywords": ["Apple", "net sales"],
    "parameters": {"periods": "fiscal quarters to return, such as ['FY2024Q1', 'FY2024Q2']"},
    "source": {"name": "financial_db"},
}


def get(context, params):
    return {"rows": metrics.by_period(context["project"], "sqlite", "net_sales", params["periods"])}
"""
ENV = "# local settings\nexport PGHOST=db.internal\nPGPASSWORD=local-only\nSQLITE_PATH=data/knowledge.sqlite\n"
MAIN = """\
from pathlib import Path

from fastapi import FastAPI

from .routes import router

app = FastAPI()
app.include_router(router)
"""
INDEX = "<a href=\"{{ url_for('index') }}\">home</a>\n"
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


def query(name, engine, sql, params=""):
    """A Python entity that returns the rows of one query through the helper."""
    return f'from helpers import db\n\nFACTBASE_ENTITY = {{"rdfs:label": "Query", "url": "entities/{name}.py"}}\n\n\ndef get(context, params):\n    return {{"rows": db.query(context["project"], {engine!r}, {sql!r}{params})}}\n'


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
            "helpers/db.py": HELPER.read_text(),
            ".env": ENV,
            ".env.example": "PGHOST=\nPGUSER=\n",
            ".env.local": "PGPASSWORD=other\n",
            "data/knowledge.sqlite": "database",
            "data/activity.jsonl": "log",
            ".factbase/activity.jsonl": "log",
            ".factbase/facts.sqlite": "database",
            ".factbase/web/app/main.py": MAIN,
            ".factbase/web/app/templates/index.html": INDEX,
            ".factbase/web/app/static/app.css": "body {\r\n  color: red;\r\n}\r\n",
            ".factbase/web/app/__pycache__/main.cpython-311.pyc": "bytecode",
            ".factbase/web/app/.DS_Store": "finder",
            ".venv/lib/x.py": "x = 1\n",
        },
    )
    (source / "entities" / "linked.py").symlink_to(source / "entities" / "revenue.py")
    (source / "notes" / "drafts").mkdir(parents=True)
    web = source / ".factbase" / "web" / "app"
    (web / "static" / "logo.bin").write_bytes(b"\x89PNG\r\n\x1a\n\xff")
    (web / "templates" / "linked.html").symlink_to(web / "templates" / "index.html")
    return source


def test_export_keeps_structure_field_names_and_code_without_instance_values(project, tmp_path):
    report = export(project, tmp_path / "template", "--include", ".jsonl")
    assert report["files"] == [
        ".env.example",
        ".factbase/web/app/main.py",
        ".factbase/web/app/static/app.css",
        ".factbase/web/app/static/logo.bin",
        ".factbase/web/app/templates/index.html",
        "README.md",
        "data/activity.jsonl",
        "entities/apple.md",
        "entities/revenue.py",
        "helpers/db.py",
    ]
    assert report["skipped"] == [
        ".env.local",
        ".factbase/activity.jsonl",
        ".factbase/facts.sqlite",
        ".factbase/web/app/.DS_Store",
        ".factbase/web/app/__pycache__/",
        ".factbase/web/app/templates/linked.html",
        ".venv/",
        "data/knowledge.sqlite",
        "entities/linked.py",
    ]
    out = tmp_path / "template"
    assert (out / "notes" / "drafts").is_dir()
    for name in ("main.py", "static/app.css", "static/logo.bin", "templates/index.html"):
        assert (out / ".factbase" / "web" / "app" / name).read_bytes() == (project / ".factbase" / "web" / "app" / name).read_bytes()
    assert (out / "README.md").read_text() == ("---\nrdfs:label: Company research\nrdfs:comment: Research plan for one listed company\nrdf:type: note\nkeywords:\n  - company\n  - annual report\ntemplate: true\n---\n")
    assert (out / "entities" / "apple.md").read_text() == ("---\nrdfs:label: ''\nrdfs:comment: ''\nkeywords: []\naliases: []\nlisted: ''\n---\n")
    assert (out / ".env.example").read_text() == "PGHOST=\nPGPASSWORD=\nSQLITE_PATH=\nPGUSER=\n"
    assert (out / "data" / "activity.jsonl").read_text() == "log"
    assert (out / "helpers" / "db.py").read_bytes() == HELPER.read_bytes()
    exported = (out / "entities" / "revenue.py").read_text()
    node = next(n for n in ast.parse(exported).body if isinstance(n, ast.Assign) and n.targets[0].id == "FACTBASE_ENTITY")
    assert ast.literal_eval(node.value) == {
        "rdfs:label": "",
        "rdfs:comment": "",
        "url": "entities/revenue.py",
        "keywords": [],
        "parameters": {"limit": "integer"},
        "source": {"name": "", "admin": ""},
        "author": "",
    }
    assert "".join(exported.splitlines(keepends=True)[node.end_lineno :]) == REVENUE[REVENUE.index("\n\n\ndef get") + 1 :]
    assert "Apple" not in exported and "vincent" not in exported


def test_export_aborts_before_writing_on_a_credential_or_a_redacted_term(project, tmp_path):
    out = tmp_path / "template"
    report = export(project, out, "--redact", "Research", code=2)
    assert report == {"error": "export aborted: README.md:2 contains Research; README.md:3 contains Research"}
    assert not out.exists()

    page = project / ".factbase" / "web" / "app" / "main.py"
    page.write_text('token = "abcdefgh"\n')
    report = export(project, out, code=2)
    assert report["error"] == "export aborted: .factbase/web/app/main.py:1 possible credential"
    assert not out.exists()
    page.write_text(MAIN)

    helper = project / "helpers" / "db.py"
    helper.write_text('DSN = "postgresql://analyst:toorpass@db:5432/research"\n')
    report = export(project, out, code=2)
    assert report["error"] == "export aborted: helpers/db.py:1 possible credential"
    assert not out.exists()


def test_init_fills_a_project_from_a_template_without_touching_what_exists(tmp_path, monkeypatch):
    demo = tmp_path / "skill" / "templates" / "demo"
    build(
        demo,
        {
            "README.md": "# Demo\n",
            ".env.example": "TOKEN=\n",
            ".env": "TOKEN=local\n",
            ".venv/lib/x.py": "x = 1\n",
            ".factbase/facts.sqlite": "database",
            ".factbase/web/app/main.py": MAIN,
            ".factbase/web/app/__pycache__/main.cpython-311.pyc": "bytecode",
        },
    )
    (demo / ".factbase" / "web" / "app" / "static").mkdir(parents=True)
    (demo / ".factbase" / "web" / "app" / "static" / "logo.bin").write_bytes(b"\x89PNG\r\n\x1a\n\xff")
    project = Factbase(tmp_path / "project")
    monkeypatch.setenv("FB_ROOT", str(tmp_path / "skill"))
    kept = [".env.example", ".factbase/web/app/main.py", ".factbase/web/app/static/logo.bin", "README.md"]

    assert project.init(template="demo") == {"folder": str(project.root / ".factbase"), "added": kept}
    for name in kept:
        assert (project.root / name).read_bytes() == (demo / name).read_bytes()
    assert not (project.root / ".env").exists()
    assert not (project.root / ".venv").exists()
    assert not (project.root / ".factbase" / "web" / "app" / "__pycache__").exists()

    project.write({"value": "kept"}, id="item", rdfs_label="item", rdf_type="note")
    page = project.root / ".factbase" / "web" / "app" / "main.py"
    page.write_text("app = None\n")
    (page.parent / "routes.py").write_text("router = None\n")
    assert project.init(template="demo") == {"folder": str(project.root / ".factbase"), "added": []}
    assert page.read_text() == "app = None\n"
    assert (page.parent / "routes.py").exists()
    assert project.read("item").entity.content.value == "kept"

    for name in ("absent", ".", "..", "demo/app"):
        with pytest.raises(ValueError, match="unknown template: " + name):
            project.init(template=name)


def test_database_examples_register_and_serve_each_engine(tmp_path, monkeypatch):
    names = {"postgres": "PostgreSQL tables", "mysql": "MySQL tables", "sqlite": "SQLite tables"}
    root = tmp_path / "research"
    build(root, {"helpers/db.py": HELPER.read_text()})
    build(root, {f"entities/{engine}_example.py": (EXAMPLES / f"{engine}_example.py").read_text() for engine in names})
    project = Factbase(root)
    project.init()
    for engine, name in names.items():
        row = project.register(f"entities/{engine}_example.py")
        assert (row.entity.id, row.entity.rdfs_label) == (f"{engine}_example", name)
    assert {i["url"] for i in project.find("tables", source_kind="python")["items"]} == {f"entities/{engine}_example.py" for engine in names}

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
    assert result["rdfs:label"] == "SQLite tables"
    assert result["data"] == {
        "sql": "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name LIMIT ?",
        "rows": [{"name": "revenue"}],
    }

    (root / "helpers" / "db.py").write_text((root / "helpers" / "db.py").read_text() + FAKE_DRIVER)
    for engine in ("postgres", "mysql"):
        result = project.read(f"{engine}_example", params={"limit": 3})
        assert result["rdfs:label"] == names[engine]
        assert result["data"]["rows"] == [{"table_schema": "public", "table_name": "revenue"}]
        sent, params = json.loads((root / "driver.json").read_text())[1:]
        assert sent == result["data"]["sql"] and "LIMIT %s" in sent and params == [3]


def test_export_removes_comments_and_checks_names_for_a_redacted_term(tmp_path):
    source = tmp_path / "instance"
    build(
        source,
        {
            "ConfidentialCo/ConfidentialCo.md": ("---\n# CustomerAccountA\nrdfs:label: ConfidentialCo  # CustomerAccountB\nrdf:type: company\n---\nBody.\n"),
            "CustomerAccountC/entities/revenue.py": REVENUE,
            ".env": "PGHOST=db.internal\n",
        },
    )
    out = tmp_path / "template"
    for term, names in (
        ("ConfidentialCo", ["ConfidentialCo", "ConfidentialCo/ConfidentialCo.md"]),
        (
            "customeraccountc",
            [
                "CustomerAccountC",
                "CustomerAccountC/entities",
                "CustomerAccountC/entities/revenue.py",
            ],
        ),
        (".env.example", [".env.example"]),
    ):
        problems = "; ".join(f"{name} contains {term}" for name in names)
        assert export(source, out, "--redact", term, code=2) == {"error": "export aborted: " + problems}
        assert not out.exists()

    export(source, out)
    assert (out / "ConfidentialCo" / "ConfidentialCo.md").read_text() == "---\nrdfs:label: ''\n---\n"


def test_an_exported_template_registers_again(tmp_path):
    source = tmp_path / "instance"
    typed = REVENUE.replace(
        '"source": {"name": "financial_db", "admin": "vincent"},',
        '"source": {"name": "financial_db", "admin": "vincent", "rdf:type": "internal"},\n    "rdf:type": "dataset",',
    )
    build(
        source,
        {
            "helpers/db.py": HELPER.read_text(),
            "entities/revenue.py": typed,
            "entities/bom.py": "\ufeff" + BOM,
            "entities/apple.md": APPLE,
        },
    )
    template = tmp_path / "template"
    export(source, template)
    exported = (template / "entities" / "revenue.py").read_text()
    node = next(n for n in ast.parse(exported).body if isinstance(n, ast.Assign))
    assert ast.literal_eval(node.value) == {
        "rdfs:label": "",
        "rdfs:comment": "",
        "url": "entities/revenue.py",
        "keywords": [],
        "parameters": {"limit": "integer"},
        "source": {"name": "", "admin": "", "rdf:type": ""},
        "author": "",
    }
    assert (template / "entities" / "bom.py").read_bytes().startswith(b"\xef\xbb\xbf")

    root = tmp_path / "research"
    shutil.copytree(template, root, ignore=shutil.ignore_patterns("*.md"))
    database = sqlite3.connect(root / "knowledge.sqlite")
    database.execute("CREATE TABLE china_revenue(fiscal_year TEXT, revenue TEXT)")
    database.execute("INSERT INTO china_revenue VALUES ('FY2024', '66952.00')")
    database.commit()
    database.close()
    project = Factbase(root)
    project.init()
    assert project.register("entities/revenue.py").entity.rdf_type == "entity"
    assert project.read("revenue", params={"limit": 1})["data"]["rows"] == [{"fiscal_year": "FY2024", "revenue": "66952.00"}]
    assert project.register("entities/bom.py").entity.rdfs_label == "bom"
    assert project.read("bom")["data"] == {"value": "kept"}
    shutil.copyfile(template / "entities" / "apple.md", root / "entities" / "apple.md")
    project.register("entities/apple.md")
    assert (
        project.read("apple", raw=True).entity.rdfs_label,
        project.read("apple", raw=True).entity.rdf_type,
    ) == ("apple", "entity")


def test_helper_runs_a_query_with_or_without_parameters(tmp_path, monkeypatch):
    root = tmp_path / "research"
    project = Factbase(root)
    project.init()
    build(root, {"helpers/db.py": HELPER.read_text()})
    monkeypatch.delenv("SQLITE_PATH", raising=False)
    database = sqlite3.connect(root / "knowledge.sqlite")
    database.execute("CREATE TABLE revenue(fiscal_year TEXT, amount TEXT)")
    database.execute("INSERT INTO revenue VALUES ('FY2024', '66952.00')")
    database.commit()
    database.close()
    sql = "SELECT amount FROM revenue WHERE fiscal_year = ?"
    build(
        root,
        {
            "entities/constant.py": query("constant", "sqlite", "SELECT 1 AS value"),
            "entities/rows.py": query("rows", "sqlite", sql, ', ("FY2024",)'),
        },
    )
    project.register("entities/constant.py")
    project.register("entities/rows.py")
    assert project.read("constant")["data"] == {"rows": [{"value": 1}]}
    assert project.read("rows")["data"] == {"rows": [{"amount": "66952.00"}]}

    (root / "helpers" / "db.py").write_text((root / "helpers" / "db.py").read_text() + FAKE_DRIVER)
    build(root, {"entities/fake.py": query("fake", "postgres", "SELECT 1 AS value")})
    project.register("entities/fake.py")
    assert project.read("fake")["data"]["rows"] == [{"table_schema": "public", "table_name": "revenue"}]
    assert json.loads((root / "driver.json").read_text()) == ["postgres", "SELECT 1 AS value", None]


def test_export_handles_a_header_without_fields_or_mapping(tmp_path):
    source = tmp_path / "instance"
    build(source, {"empty.md": "---\n\n---\nBody.\n", "comment.md": "---\n# plan\n---\nBody.\n"})
    export(source, tmp_path / "template")
    assert (tmp_path / "template" / "empty.md").read_text() == ""
    assert (tmp_path / "template" / "comment.md").read_text() == ""

    build(source, {"list.md": "---\n- a\n---\nBody.\n"})
    report = export(source, tmp_path / "list", code=2)
    assert report == {"error": "list.md: expected YAML mapping"}
    build(source, {"broken.md": "---\na: [unclosed\n---\nBody.\n"})
    report = export(source, tmp_path / "broken", code=2)
    assert report["error"].startswith("broken.md: invalid YAML header: ")


def test_one_entity_per_metric_shares_a_fetch_function_and_reads_several_periods(tmp_path, monkeypatch):
    root = tmp_path / "research"
    project = Factbase(root)
    project.init()
    build(root, {"helpers/db.py": HELPER.read_text()})
    monkeypatch.delenv("SQLITE_PATH", raising=False)
    amounts = {
        "net_sales": [
            ("FY2024Q1", "120000.00"),
            ("FY2024Q2", "90000.00"),
            ("FY2024Q3", "85000.00"),
        ],
        "greater_china_sales": [
            ("FY2024Q1", "20000.00"),
            ("FY2024Q2", "16000.00"),
            ("FY2024Q3", "15000.00"),
        ],
    }
    database = sqlite3.connect(root / "knowledge.sqlite")
    for table, rows in amounts.items():
        database.execute(f"CREATE TABLE {table}(period TEXT PRIMARY KEY, amount TEXT)")
        database.executemany(f"INSERT INTO {table} VALUES (?, ?)", rows)
    database.commit()
    database.close()
    region = (
        NET_SALES.replace("Apple Net Sales", "Apple Greater China Sales")
        .replace("Apple total net sales", "Apple Greater China net sales")
        .replace(
            '"keywords": ["Apple", "net sales"]',
            '"keywords": ["Apple", "Greater China", "net sales"]',
        )
        .replace("net_sales", "greater_china_sales")
    )
    build(
        root,
        {
            "helpers/metrics.py": METRICS,
            "entities/net_sales.py": NET_SALES,
            "entities/greater_china_sales.py": region,
        },
    )
    for name in amounts:
        project.register(f"entities/{name}.py")

    # Each metric is found on its own, through the description it declares.
    hits = {hit["id"]: hit for hit in project.find("net sales", source_kind="python")["items"]}
    assert set(hits) == set(amounts)
    assert hits["greater_china_sales"]["rdfs:comment"] == "Apple Greater China net sales by fiscal quarter"
    # and read for the periods a model needs, in period order.
    rows = project.read("net_sales", params={"periods": ["FY2024Q2", "FY2024Q1"]})["data"]["rows"]
    assert rows == [
        {"period": "FY2024Q1", "amount": "120000.00"},
        {"period": "FY2024Q2", "amount": "90000.00"},
    ]
    # No period selects no row, and no statement reaches the database: PostgreSQL
    # and MySQL reject an empty IN ().
    assert project.read("net_sales", params={"periods": []})["data"] == {"rows": []}
    (root / "helpers" / "db.py").write_text((root / "helpers" / "db.py").read_text() + FAKE_DRIVER)
    build(root, {"entities/postgres_periods.py": POSTGRES_PERIODS})
    project.register("entities/postgres_periods.py")
    assert project.read("postgres_periods", params={"periods": []})["data"] == {"rows": []}
    assert not (root / "driver.json").exists()
    project.read("postgres_periods", params={"periods": ["FY2024Q2", "FY2024Q1"]})
    assert json.loads((root / "driver.json").read_text()) == [
        "postgres",
        "SELECT period, amount FROM net_sales WHERE period IN (%s, %s) ORDER BY period",
        ["FY2024Q2", "FY2024Q1"],
    ]
