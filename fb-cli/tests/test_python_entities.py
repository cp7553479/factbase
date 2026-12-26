"""Python knowledge entities: declaration, registration, live read and discovery."""

import json
import sqlite3
import sys
import time

import pytest
from factbase_cli import Factbase
from factbase_cli.cli import main
from factbase_cli.contracts import PolicyHooks
from factbase_cli.integrations.okf import declaration
from factbase_cli.store import Store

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
    "rdfs:label": "Apple China Revenue",
    "rdfs:comment": "Apple revenue in China by fiscal year",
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
    return f'FACTBASE_ENTITY = {{"rdfs:label": "{name}", "rdfs:comment": "test entity", "url": "entities/{name}.py"}}\n' + body


def cli(monkeypatch, capsys, root, *args, code=0):
    monkeypatch.setattr(sys, "argv", ["factbase", "--project", str(root), *args])
    assert main() == code
    output = capsys.readouterr()
    return output.err if code else output.out


def test_declaration_is_literal_metadata_and_never_executes():
    declared = "FACTBASE_ENTITY = {'rdfs:label': 'N', 'rdfs:comment': 'D', 'url': 'n.py'}\n"
    assert declaration("n.py", ("raise RuntimeError('must not run')\n" + declared).encode()) == {
        "rdfs:label": "N",
        "rdfs:comment": "D",
        "url": "n.py",
    }
    # Only a name, description or url that is a string with content counts.
    assert declaration("n.py", b"FACTBASE_ENTITY = {'rdfs:label': '  N  ', 'url': 7, 'rdfs:comment': ' '}\n") == {"rdfs:label": "N"}
    # Ordinary scripts, sources Python cannot parse and nested or non-literal
    # declarations are plain resources: nothing is imported, executed or
    # rejected at scan time.
    for source in (
        b"print('ordinary script')\n",
        b"def broken(:\n",
        "x = '\xff'".encode("latin-1"),
        ("if True:\n    " + declared).encode(),
        b"FACTBASE_ENTITY = dict(rdfs_label='N')\n",
    ):
        assert declaration("n.py", source) is None
    with pytest.raises(ValueError, match="FACTBASE_ENTITY must be a dict literal"):
        declaration("n.py", b"FACTBASE_ENTITY = True\n")


def test_a_bom_or_coding_cookie_does_not_hide_a_declaration(p):
    declared = "FACTBASE_ENTITY = {'rdfs:label': 'N', 'rdfs:comment': 'D', 'url': 'entities/%s.py'}\n"
    body = "\n\ndef get(context, params):\n    return 'café'\n"
    sources = {
        "bom": ("\ufeff" + declared % "bom" + body).encode(),
        "latin": ("# -*- coding: latin-1 -*-\n" + declared % "latin" + body).encode("latin-1"),
    }
    for name, source in sources.items():
        write(p, f"entities/{name}.py", "").write_bytes(source)
        assert p.register(f"entities/{name}.py").entity.rdfs_label == "N"
        assert p.read(name)["data"] == {"data": "café"}


def test_register_binds_declared_metadata_and_revisions(p, tmp_path):
    row = p.register("entities/revenue.py")
    assert (row.entity.id, row.entity.rdfs_label, row.entity.rdf_type) == (
        "revenue",
        "Apple China Revenue",
        "entity",
    )
    stored = p.read("revenue", raw=True)
    assert stored.provenance["meta"]["rdfs:comment"] == "Apple revenue in China by fiscal year"
    assert stored.provenance["meta"]["parameters"] == {"limit": "integer"}
    assert p.read("revenue", rev=1).entity.rev == 1

    write(p, "entities/notes.py", entity("notes", "def get(context, params):\n    return {}\n"))
    typed = p.register("entities/notes.py", id="notes-2024", rdf_type="dataset")
    assert (typed.entity.id, typed.entity.rdf_type) == ("notes-2024", "dataset")

    # A declared semantic type is used like a Markdown header's; --rdf-type overrides it.
    write(p, "entities/typed.py", "FACTBASE_ENTITY = {'rdfs:label': 'Typed', 'rdf:type': 'dataset'}\n")
    assert p.register("entities/typed.py").entity.rdf_type == "dataset"
    write(p, "entities/typed.py", "FACTBASE_ENTITY = {'rdfs:label': 'Typed', 'rdf:type': 'dataset'}\n# edited\n")
    assert p.register("entities/typed.py", rdf_type="table", expected=1).entity.rdf_type == "table"

    write(p, "entities/revenue.py", ENTITY + "\n# edited\n")
    with pytest.raises(ValueError, match="revision conflict"):
        p.register("entities/revenue.py", expected=0)
    assert p.register("entities/revenue.py", expected=1).entity.rev == 2
    assert p.read("revenue")["ref"] == "factbase://revenue#2"

    # The bytes of the first revision are gone: only the raw form still shows its registration.
    with pytest.raises(ValueError, match="resource revision unavailable: revenue#1"):
        p.read("revenue", rev=1)
    assert p.read("revenue", rev=1, raw=True).entity.rev == 1
    assert p.read("revenue", rev=2).entity.rev == 2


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
        p.write({"path": "entities/revenue.py"}, id="revenue", rdfs_label="Other", rdf_type="entity")
    write(p, "entities/kind.py", "FACTBASE_ENTITY = {'rdfs:label': 'Kinded', 'kind': 'python'}\n")
    with pytest.raises(ValueError, match="declare rdf:type, not kind"):
        p.register("entities/kind.py")


def test_register_accepts_only_a_canonical_path_inside_the_project(p, tmp_path):
    p.register("entities/revenue.py")
    outside = tmp_path / "outside" / "outside.py"
    outside.parent.mkdir()
    outside.write_text(entity("outside", "def get(context, params):\n    return {}\n"))
    (p.root / "link").symlink_to(outside.parent, target_is_directory=True)
    (p.root / "entities" / "linked.py").symlink_to(p.root / "entities" / "revenue.py")
    rejected = {
        str(outside): "unsafe path",
        "../outside/outside.py": "unsafe path",
        "link/outside.py": "unsafe symlink",
        "entities/linked.py": "unsafe symlink",
        "": "unsafe path",
        "./entities/revenue.py": "invalid resource path",
        "entities//revenue.py": "invalid resource path",
    }
    for path, error in rejected.items():
        with pytest.raises(ValueError, match=error):
            p.register(path)
    with pytest.raises(ValueError, match="missing: outside"):
        p.read("outside", raw=True)
    assert {i["id"] for i in p.ls("/files/entities")["items"]} == {"revenue"}


def recorder(root, calls, **options):
    """A facade on ROOT whose extension records every callback it receives in CALLS."""
    (root / ".factbase" / "app.py").write_text(
        "import json\n"
        "from pathlib import Path\n"
        "from factbase_cli import Application\n"
        "app = Application()\n"
        f"CALLS = Path({str(calls)!r})\n"
        "VETO = CALLS.with_name('veto')\n"
        "NESTED = CALLS.with_name('nested.json')\n"
        "RETURN = CALLS.with_name('return.json')\n"
        "\n\n"
        "def note(*parts):\n"
        '    with CALLS.open("a") as handle:\n'
        '        handle.write(json.dumps(parts) + "\\n")\n'
        "\n\n"
        '@app.middleware("log")\n'
        "def middleware(tx, name, next):\n"
        '    note("middleware", name)\n'
        "    if VETO.exists():\n"
        '        raise ValueError("vetoed")\n'
        '    if name == "register" and NESTED.exists():\n'
        "        spec = json.loads(NESTED.read_text())\n"
        '        tx.call(spec["rdfs:label"], **spec["args"])\n'
        "    return next()\n"
        "\n\n"
        '@app.content("py")\n'
        "def extract(raw):\n"
        '    note("extract")\n'
        "    if RETURN.exists():\n"
        "        return json.loads(RETURN.read_text())\n"
        '    return {"len": len(raw)}\n'
        "\n\n"
        '@app.type("dataset")\n'
        "def dataset(fields):\n"
        '    note("type", "dataset")\n'
        "\n\n"
        '@app.validator("inspect")\n'
        "def inspect(kind, fields):\n"
        '    note("validator", kind)\n'
        "\n\n"
        '@app.before_commit("log")\n'
        "def before(tx, name):\n"
        '    note("before_commit", name)\n'
        "\n\n"
        '@app.after_commit("log")\n'
        "def after(name, result):\n"
        '    note("after_commit", name)\n'
    )
    return Factbase(root, **options)


@pytest.fixture
def recorded(p, tmp_path):
    """A project whose extension records every callback it receives."""
    return recorder(p.root, tmp_path / "calls.jsonl")


def notes(calls):
    """The callbacks an extension recorded in CALLS since the last read."""
    lines = calls.read_text().splitlines() if calls.exists() else []
    calls.write_text("")
    return [json.loads(line) for line in lines]


class Policy(PolicyHooks):
    """A policy that notes each boundary it is asked for."""

    def __init__(self, notes):
        self.notes = notes

    def before(self, operation):
        self.notes.append("before")
        return operation

    def after(self, operation, result):
        self.notes.append("after")
        return result


def test_an_empty_project_refuses_the_root_type_id_before_any_extension_runs(tmp_path, monkeypatch, capsys):
    root = tmp_path / "empty"
    Factbase(root).init()
    calls, policy = tmp_path / "calls.jsonl", []
    kb = recorder(root, calls, policy_hooks=Policy(policy))
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    for name in ("owl:Class", "ok"):
        write(kb, f"entities/{name}.py", "FACTBASE_ENTITY = {}\n" + body)

    def state():
        """The project files outside the index and the rows the index holds."""
        with sqlite3.connect(root / ".factbase" / "facts.sqlite") as db:
            rows = [db.execute(f"select count(*) from {table}").fetchone()[0] for table in ("revisions", "entities", "commits", "snapshots", "catalog_fts")]
        files = {str(path.relative_to(root)): path.read_bytes() for path in root.rglob("*") if path.is_file() and ".factbase" not in path.parts}
        return files, rows

    def noted():
        return [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []

    # The first registration would create the root type under the same ID.
    untouched = state()
    for refused in (
        lambda: kb.register("entities/owl:Class.py"),
        lambda: kb.register("entities/ok.py", id="owl:Class"),
        lambda: kb.register("entities/ok.py", id="owl:Class", rdf_type="dataset"),
    ):
        with pytest.raises(ValueError, match="reserved ID: owl:Class"):
            refused()
        assert (noted(), policy) == ([], [])
        assert state() == untouched
    for args in (
        ("register", "entities/owl:Class.py"),
        ("register", "entities/ok.py", "--id", "owl:Class", "--rdf-type", "dataset"),
    ):
        assert json.loads(cli(monkeypatch, capsys, root, *args, code=2)) == {"error": "reserved ID: owl:Class"}
        assert (noted(), policy, state()) == ([], [], untouched)

    # A registration that does not take the root type's ID then goes on as usual.
    assert kb.register("entities/ok.py").entity.rdfs_label == "ok"
    assert noted() == [
        ["middleware", "register"],
        ["extract"],
        ["validator", "owl:Class"],
        ["validator", "owl:Class"],
        ["validator", "entity"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]
    assert policy == ["before", "after"]
    assert state()[1] == [3, 3, 0, 0, 3]


def test_a_registration_settles_its_input_before_any_extension_runs(recorded, p, tmp_path):
    kb = recorded
    calls = tmp_path / "calls.jsonl"

    # A registration that succeeds reaches every extension, in order.
    kb.register("entities/revenue.py")
    assert notes(calls) == [
        ["middleware", "register"],
        ["extract"],
        ["validator", "owl:Class"],
        ["validator", "owl:Class"],
        ["validator", "entity"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    for name, meta in (
        ("url", '{"rdfs:label": "Moved", "url": "entities/other.py"}'),
        ("kinded", "{'rdfs:label': 'Kinded', 'kind': 'python'}"),
        ("blank", '{"rdfs:label": "Blank", "rdf:type": ""}'),
        ("typed", '{"rdfs:label": "Typed", "rdf:type": "dataset"}'),
        ("selftype", '{"rdfs:label": "Self", "rdf:type": "selftype"}'),
        ("entitytype", '{"rdfs:label": "Named", "rdf:type": "revenue"}'),
        ("bad.id", '{"rdfs:label": "Dotted"}'),
        ("deletedtype", '{"rdfs:label": "Deleted", "rdf:type": "gone"}'),
        ("relations", '{"rdfs:label": "Linked", "relations": 13}'),
        ("malformed", '{"rdfs:label": "Rule", "rdf:type": "owl:Class", "fields": "bad"}'),
        ("lacks", '{"rdfs:label": "Lacks", "rdf:type": "needed"}'),
    ):
        write(p, f"entities/{name}.py", f"FACTBASE_ENTITY = {meta}\n" + body)
    write(p, "entities/plain.py", "print('an ordinary script')\n")
    write(p, "entities/switch.py", entity("switch", ""))
    (tmp_path / "outside.py").write_text(entity("outside", ""))
    (p.root / "entities" / "linked.py").symlink_to(tmp_path / "outside.py")
    kb.register("entities/switch.py")
    kb.write({"value": {}}, id="gone", rdfs_label="Gone", rdf_type="owl:Class")
    kb.delete("gone", expected=1)
    kb.write({"value": "1"}, id="target", rdfs_label="Target", rdf_type="entity")
    kb.add("revenue", "supports", "target")
    kb.write({"value": {"required": ["amount"]}}, id="needed", rdfs_label="needed", rdf_type="owl:Class")
    notes(calls)

    # Each refusal is settled first: no middleware, handler, validator or commit hook runs.
    for refused, error in (
        (lambda: kb.register("entities/plain.py"), "not a declared Python entity"),
        (lambda: kb.register("entities/url.py"), "entity url mismatch"),
        (lambda: kb.register("entities/linked.py"), "unsafe symlink"),
        (lambda: kb.register(str(tmp_path / "outside.py")), "unsafe path"),
        (lambda: kb.register("entities/kinded.py"), "declare rdf:type, not kind"),
        (lambda: kb.register("entities/relations.py"), "inline relations"),
        (lambda: kb.register("entities/malformed.py"), "invalid fields"),
        (lambda: kb.register("entities/lacks.py"), "lacks: missing amount"),
        (lambda: kb.register("entities/revenue.py", expected=0), "revision conflict"),
        (lambda: kb.register("entities/revenue.py", expected=-1), "expected revision required"),
        (lambda: kb.register("entities/typed.py", rdf_type="a b"), "invalid type"),
        # An explicit empty value is a value: it does not mean the option was left out.
        (lambda: kb.register("entities/typed.py", rdf_type=""), "invalid type"),
        (lambda: kb.register("entities/typed.py", id=""), "invalid object ID"),
        (lambda: kb.register("entities/blank.py"), "invalid type"),
        (lambda: kb.register("entities/selftype.py"), "expected type: selftype"),
        (lambda: kb.register("entities/entitytype.py"), "expected type: revenue"),
        (lambda: kb.register("entities/bad.id.py"), "invalid object ID"),
        (lambda: kb.register("entities/deletedtype.py", id="bad.id"), "invalid object ID"),
        (
            lambda: kb.register("entities/switch.py", expected=1, rdf_type="owl:Class"),
            "type identity conflict",
        ),
        (lambda: kb.register("entities/deletedtype.py"), "deleted: gone"),
        (lambda: kb.register("entities/switch.py", id="target"), "path collision"),
        (lambda: kb.register("entities/deletedtype.py", id="target"), "resource ID collision"),
    ):
        with pytest.raises(ValueError, match=error):
            refused()
        assert notes(calls) == []

    # The middleware still sees a registration it can refuse, and nothing is written then.
    veto = tmp_path / "veto"
    veto.write_text("")
    with pytest.raises(ValueError, match="vetoed"):
        kb.register("entities/typed.py", id="vetoed")
    veto.unlink()
    assert notes(calls) == [["middleware", "register"]]
    assert "dataset" not in {item["rdfs:label"] for item in kb.ls("/types")["items"]}
    notes(calls)

    # A definition that follows the rules and an entity that satisfies it register as before.
    write(
        p,
        "entities/defn.py",
        'FACTBASE_ENTITY = {"rdfs:label": "Rule", "rdf:type": "owl:Class", "required": ["amount"]}\n' + body,
    )
    write(
        p,
        "entities/priced.py",
        'FACTBASE_ENTITY = {"rdfs:label": "Priced", "rdf:type": "defn", "amount": "1.5"}\n' + body,
    )
    kb.register("entities/defn.py")
    kb.register("entities/priced.py")
    assert [kb.read(key, raw=True).entity.rdf_type for key in ("defn", "priced")] == ["owl:Class", "defn"]
    notes(calls)

    # An ordinary write settles its input inside the middleware.
    with pytest.raises(ValueError, match="short: missing amount"):
        kb.write({"value": "1"}, id="short", rdfs_label="Short", rdf_type="needed")
    assert notes(calls) == [["middleware", "write"]]
    kb.write({"path": "entities/plain.py"}, id="tool", rdfs_label="Tool", rdf_type="script")
    assert notes(calls) == [
        ["middleware", "write"],
        ["extract"],
        ["validator", "owl:Class"],
        ["validator", "script"],
        ["before_commit", "write"],
        ["after_commit", "write"],
    ]
    write(p, "entities/switch.py", entity("switch", "") + "# revised\n")
    kb.write({"path": "entities/switch.py"}, id="switch", expected=1)
    assert notes(calls) == [
        ["middleware", "write"],
        ["extract"],
        ["validator", "entity"],
        ["before_commit", "write"],
        ["after_commit", "write"],
    ]
    with pytest.raises(ValueError, match="revision conflict"):
        kb.write({"path": "entities/plain.py"}, id="tool", rdfs_label="Tool", rdf_type="script")
    assert notes(calls) == [["middleware", "write"]]
    # An operation without a `commit` hook still runs the middleware before
    # it refuses a negative expected revision.
    with pytest.raises(ValueError, match="expected revision required"):
        kb.write({"value": "1"}, id="late", rdfs_label="Late", rdf_type="entity", expected=-1)
    assert notes(calls) == [["middleware", "write"]]


def test_the_root_type_is_held_to_its_own_definition(recorded, p, tmp_path):
    kb = recorded
    calls = tmp_path / "calls.jsonl"
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    write(
        p,
        "entities/owl:Class.py",
        'FACTBASE_ENTITY = {"rdf:type": "owl:Class", "required": ["amount"]}\n' + body,
    )

    # A definition that would not satisfy itself is refused where it is written.
    with pytest.raises(ValueError, match="owl:Class: missing amount"):
        kb.write({"value": {"required": ["amount"]}}, id="owl:Class", rdfs_label="type", rdf_type="owl:Class")
    with pytest.raises(ValueError, match="owl:Class: missing amount"):
        kb.register("entities/owl:Class.py")
    # Only the operation without a `commit` hook reached the middleware.
    assert notes(calls) == [["middleware", "write"]]

    kb.write({"value": {"required": ["amount"], "amount": 42}}, id="owl:Class", rdfs_label="type", rdf_type="owl:Class")
    notes(calls)
    # An implicit type is held to the root as well, so it cannot satisfy such a root.
    write(p, "entities/acme.py", 'FACTBASE_ENTITY = {"rdfs:label": "Acme", "rdf:type": "company"}\n' + body)
    with pytest.raises(ValueError, match="company: missing amount"):
        kb.register("entities/acme.py")
    assert notes(calls) == []
    for key in ("acme", "company"):
        with pytest.raises(ValueError, match="missing: " + key):
            kb.read(key, raw=True)


def test_check_reports_each_violation_while_a_write_stops_at_the_first(p):
    p.write({}, id="a", rdfs_label="Firm", rdf_type="Issuer")
    p.write({}, id="t", rdfs_label="Paper", rdf_type="Report")
    p.write({"value": {"rdfs:domain": "Issuer", "rdfs:range": "Report"}}, id="files", rdfs_label="files", rdf_type="owl:ObjectProperty")
    p.add("a", "files", "t")
    p.add("a", "related", "a")

    (p.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <files> ; sh:property [ sh:path <files> ; sh:class <Report> ] .
""")
    with pytest.raises(ValueError, match="ClassConstraint"):
        p.write(rdf_type="Issuer", id="t", expected=1)
    assert p.check() == {"ok": True, "errors": [], "warnings": ["self related: a"]}

    # Exercise the full audit against inconsistent stored data, outside dispatch.
    store = Store(p.root, p.actor)
    store.app, store.reason = p.application, None
    with store.session(True):
        store.append("t", {"rdf:type": "Issuer"}, expected=1)
        store.graph.add(store.terms.pattern("a", "related", "missing"))
    result = p.check()
    assert not result["ok"] and "missing: missing" in result["errors"]
    assert any("ClassConstraint" in error for error in result["errors"])
    assert result["warnings"] == ["self related: a"]


def test_a_refused_registration_preserves_the_validated_revision(p):
    source = write(p, "entities/fiscal.py", 'FACTBASE_ENTITY = {"rdf:type": "Issuer"}\n')
    p.register("entities/fiscal.py")
    p.write({"value": {"rdfs:domain": "Issuer", "rdfs:range": "Report"}}, id="files", rdfs_label="files", rdf_type="owl:ObjectProperty")
    for n in range(5):
        p.write({}, id=f"doc{n}", rdfs_label="Document", rdf_type="Report")
        p.add("fiscal", "files", f"doc{n}")

    source.write_text('FACTBASE_ENTITY = {"rdf:type": "Report"}\n')
    (p.root / "shapes.ttl").write_text("""@prefix sh: <http://www.w3.org/ns/shacl#> .
[] a sh:NodeShape ; sh:targetSubjectsOf <files> ; sh:class <Issuer> .
""")
    with pytest.raises(ValueError, match="ClassConstraint"):
        p.register("entities/fiscal.py", expected=1)
    assert p.read("fiscal", raw=True).entity.rev == 1
    source.write_text('FACTBASE_ENTITY = {"rdf:type": "Issuer"}\n')
    assert p.check()["ok"]


def test_a_field_the_content_handler_supplies_is_held_to_its_type_when_it_exists(recorded, p, tmp_path):
    kb = recorded
    calls = tmp_path / "calls.jsonl"
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    source = 'FACTBASE_ENTITY = {"rdfs:label": "Thing", "rdf:type": "typed"}\n' + body
    write(p, "entities/thing.py", source)

    # A return value its type does not accept refuses the write and rolls it back.
    kb.write({"value": {"fields": {"extracted": {"type": "text"}}}}, id="typed", rdfs_label="typed", rdf_type="owl:Class")
    notes(calls)
    with pytest.raises(ValueError, match="thing: invalid extracted"):
        kb.register("entities/thing.py")
    assert notes(calls) == [["middleware", "register"], ["extract"]]
    with pytest.raises(ValueError, match="missing: thing"):
        kb.read("thing", raw=True)
    assert kb.check()["ok"]

    # A required field is present once the handler has produced a valid value.
    kb.write(
        {"value": {"required": ["extracted"], "fields": {"extracted": {"type": "record"}}}}, id="typed", rdfs_label="typed", rdf_type="owl:Class", expected=1
    )
    notes(calls)
    kb.register("entities/thing.py")
    assert notes(calls) == [
        ["middleware", "register"],
        ["extract"],
        ["validator", "typed"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]
    extracted = kb.read("thing", raw=True, field="extracted")["items"]
    assert [json.loads(item) for item in extracted] == [{"len": len(source.encode())}]

    # Without the handler, changed bytes no longer carry the value extracted from
    # the old ones.
    write(p, "entities/thing.py", source.replace("Thing", "Changed"))
    with pytest.raises(ValueError, match="thing: missing extracted"):
        Factbase(p.root, safe=True).register("entities/thing.py", expected=1)


def test_a_required_extracted_field_holds_the_value_the_handler_returns(recorded, p, tmp_path):
    kb = recorded
    calls, returned = tmp_path / "calls.jsonl", tmp_path / "return.json"
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    for name in ("voiced", "silent", "steady"):
        write(
            p,
            f"entities/{name}.py",
            f'FACTBASE_ENTITY = {{"rdfs:label": "{name.capitalize()}", "rdf:type": "strict"}}\n' + body,
        )
    spec = {"extracted": {"type": "text"}}
    kb.write({"value": {"required": ["extracted"], "fields": spec}}, id="strict", rdfs_label="strict", rdf_type="owl:Class")
    notes(calls)

    # A top-level `required` holds the handler's value to the field's type and
    # to its presence; either refusal rolls the registration back.
    with pytest.raises(ValueError, match="voiced: invalid extracted"):
        kb.register("entities/voiced.py")
    returned.write_text("null")
    with pytest.raises(ValueError, match="silent: missing extracted"):
        kb.register("entities/silent.py")
    assert notes(calls) == [["middleware", "register"], ["extract"]] * 2
    for key in ("voiced", "silent"):
        with pytest.raises(ValueError, match="missing: " + key):
            kb.read(key, raw=True)
    assert kb.check()["ok"]

    # The same without a field definition, and a valid value commits.
    kb.write({"value": {"required": ["extracted"]}}, id="strict", rdfs_label="strict", rdf_type="owl:Class", expected=1)
    with pytest.raises(ValueError, match="silent: missing extracted"):
        kb.register("entities/silent.py")
    returned.write_text('"steady"')
    kb.register("entities/steady.py")
    assert kb.read("steady", raw=True, field="extracted")["items"] == ["steady"]
    assert kb.check()["ok"]


def test_writes_nested_in_the_middleware_share_the_plan_of_the_outer_registration(recorded, p, tmp_path):
    kb = recorded
    calls, nested = tmp_path / "calls.jsonl", tmp_path / "nested.json"
    body = "\n\n\ndef get(context, params):\n    return {}\n"

    def nest(operation, **args):
        """Have the middleware run one operation inside the next registration."""
        nested.write_text(json.dumps({"rdfs:label": operation, "args": args}))

    def ids(path):
        """The IDs listed at PATH; ls reaches the middleware, so its notes are dropped."""
        notes(calls)
        found = {item["id"] for item in kb.ls(path)["items"]}
        notes(calls)
        return found

    # A nested write and the planned registration are one transaction: each type
    # and the root are created once.
    write(p, "entities/sales.py", 'FACTBASE_ENTITY = {"rdfs:label": "Sale", "rdf:type": "market"}\n' + body)
    nest("write", content={"value": "1"}, id="other", rdfs_label="Other", rdf_type="entity", expected=0)
    kb.register("entities/sales.py")
    assert notes(calls) == [
        ["middleware", "register"],
        ["validator", "owl:Class"],
        ["validator", "owl:Class"],
        ["validator", "entity"],
        ["extract"],
        ["validator", "owl:Class"],
        ["validator", "market"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]
    types = {item["rdfs:label"]: item["rev"] for item in kb.ls("types")["items"]}
    assert types == {"entity": 1, "market": 1, "owl:Class": 1}
    assert ids("entities") == {"other", "sales"}

    # The path a planned registration holds belongs to it inside the transaction.
    write(p, "entities/deals.py", 'FACTBASE_ENTITY = {"rdfs:label": "Deal"}\n' + body)
    nest("write", content={"path": "entities/deals.py"}, id="taker", rdfs_label="Taker", rdf_type="entity", expected=0)
    with pytest.raises(ValueError, match="path collision: entities/deals.py"):
        kb.register("entities/deals.py")
    assert notes(calls) == [["middleware", "register"]]
    assert ids("entities") == {"other", "sales"}

    # A nested write that revises the planned object leaves the plan stale.
    nest("write", content={"value": "1"}, id="deals", rdfs_label="Taken", rdf_type="entity", expected=0)
    with pytest.raises(ValueError, match="revision conflict"):
        kb.register("entities/deals.py")
    assert notes(calls) == [["middleware", "register"], ["validator", "entity"], ["extract"]]
    assert ids("entities") == {"other", "sales"}

    # The value the handler supplies is held to a type a nested write creates.
    write(p, "entities/fair.py", 'FACTBASE_ENTITY = {"rdfs:label": "Fair", "rdf:type": "bazaar"}\n' + body)
    nest("write", id="bazaar", rdfs_label="Bazaar", rdf_type="owl:Class", content={"value": {"fields": {"extracted": {"type": "text"}}}}, expected=0)
    with pytest.raises(ValueError, match="fair: invalid extracted"):
        kb.register("entities/fair.py")
    assert notes(calls) == [["middleware", "register"], ["validator", "owl:Class"], ["extract"]]

    # The type a nested write defines is the one the planned entity is held to.
    write(p, "entities/fair.py", 'FACTBASE_ENTITY = {"rdfs:label": "Fair", "rdf:type": "bazaar"}\n' + body)
    nest("write", id="bazaar", rdfs_label="Bazaar", rdf_type="owl:Class", content={"value": {"required": ["amount"]}}, expected=0)
    with pytest.raises(ValueError, match="fair: missing amount"):
        kb.register("entities/fair.py")
    assert notes(calls) == [["middleware", "register"], ["validator", "owl:Class"], ["extract"]]
    assert ids("types") == {"entity", "market", "owl:Class"}

    write(
        p,
        "entities/fair.py",
        'FACTBASE_ENTITY = {"rdfs:label": "Fair", "rdf:type": "bazaar", "amount": 3}\n' + body,
    )
    kb.register("entities/fair.py")
    assert notes(calls) == [
        ["middleware", "register"],
        ["validator", "owl:Class"],
        ["extract"],
        ["validator", "bazaar"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]

    # A registration nested in another is planned on the same session.
    write(p, "entities/extra.py", 'FACTBASE_ENTITY = {"rdfs:label": "Extra"}\n' + body)
    nest("register", path="entities/extra.py")
    kb.register("entities/deals.py")
    assert notes(calls) == [
        ["middleware", "register"],
        ["extract"],
        ["validator", "entity"],
        ["extract"],
        ["validator", "entity"],
        ["before_commit", "register"],
        ["after_commit", "register"],
    ]
    assert ids("files/entities") == {"deals", "extra", "fair", "sales"}
    assert kb.read("fair", raw=True).entity.rdf_type == "bazaar"


def test_the_explicit_type_wins_over_the_declared_one_in_one_place(p):
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    for name, meta in (
        ("overridden", '{"rdfs:label": "Overridden", "rdf:type": "dataset"}'),
        ("blank", '{"rdfs:label": "Blank", "rdf:type": ""}'),
        ("rejected", '{"rdfs:label": "Rejected", "rdf:type": "dataset"}'),
    ):
        write(p, f"entities/{name}.py", f"FACTBASE_ENTITY = {meta}\n" + body)
    p.register("entities/overridden.py", rdf_type="entity")

    # A blank declared type needs the explicit one, and the Store refuses an invalid one.
    with pytest.raises(ValueError, match="invalid type"):
        p.register("entities/blank.py")
    with pytest.raises(ValueError, match="invalid type"):
        p.register("entities/rejected.py", rdf_type="a b")
    p.register("entities/blank.py", rdf_type="dataset")
    p.register("entities/rejected.py", rdf_type="entity")
    assert (
        p.read("overridden", raw=True).entity.rdf_type,
        p.read("blank", raw=True).entity.rdf_type,
    ) == ("entity", "dataset")
    assert [item["id"] for item in p.ls("/types/dataset")["items"]] == ["blank"]


def test_the_declared_name_is_the_display_name_and_the_id_is_the_fallback(p):
    body = "\n\n\ndef get(context, params):\n    return {}\n"
    write(
        p,
        "entities/both.py",
        'FACTBASE_ENTITY = {"rdfs:label": "Correct", "title": "Conflicting title"}\n' + body,
    )
    write(p, "entities/onlytitle.py", "FACTBASE_ENTITY = {'title': 'Only title'}\n" + body)
    write(p, "entities/given.py", "FACTBASE_ENTITY = {}\n" + body)
    p.register("entities/both.py")
    p.register("entities/onlytitle.py")

    # A declared `title` never names the entity: the declared `name` does, else the ID.
    listed = {item["id"]: item["rdfs:label"] for item in p.ls("/files/entities")["items"]}
    assert (listed["both"], listed["onlytitle"]) == ("Correct", "onlytitle")
    assert p.read("onlytitle", raw=True).entity.rdfs_label == "onlytitle"

    # A name given while the file had none yields to the name the file declares later.
    p.write({"path": "entities/given.py"}, id="given", rdfs_label="Chosen", rdf_type="entity")
    assert p.read("given", raw=True).entity.rdfs_label == "Chosen"
    write(p, "entities/given.py", 'FACTBASE_ENTITY = {"rdfs:label": "DeclaredLater"}\n' + body)
    p.register("entities/given.py", expected=1)
    assert p.read("given", raw=True).entity.rdfs_label == "DeclaredLater"
    write(p, "entities/given.py", "FACTBASE_ENTITY = {}\n" + body)
    p.register("entities/given.py", expected=2)
    assert p.read("given", raw=True).entity.rdfs_label == "given"

    # Explicit data may not name a declared entity differently from its file.
    with pytest.raises(ValueError, match="entity name mismatch: Correct"):
        p.write({}, id="both", rdfs_label="Other", expected=1)

    # A Markdown file keeps its rule: the name given to `put`, then a `name`
    # field, then the header's `name`. A `title` in the header never names it.
    header = "---\nid: {id}\nrdfs:label: Header Name\ntitle: Header Title\n---\nBody.\n"
    p.write(
        {"path": "entities/apple.md", "value": header.format(id="apple")},
        id="apple",
        rdfs_label="Command Name",
        rdf_type="company",
    )
    write(p, "entities/field.md", header.format(id="field"))
    p.register("entities/field.md", id="field")
    p.write({}, id="field", rdfs_label="Field Name", expected=1)
    write(p, "entities/blank.md", header.format(id="blank"))
    p.register("entities/blank.md", id="blank")
    # Removing the name a write gave falls back to the header's.
    p.write({}, id="blank", rdfs_label="", expected=1)
    assert [p.read(key, raw=True).entity.rdfs_label for key in ("apple", "field", "blank")] == [
        "Command Name",
        "Field Name",
        "Header Name",
    ]

    # A name that is not text with content is no name: the ID is used, whatever else the
    # header or the record says.
    titled = "---\ntitle: %s\nrdfs:label: %s\n---\nText\n"
    for name, body in (
        ("numbered", titled % ("SafeTitle", 42)),
        ("headtitle", "---\ntitle: Only Title\n---\nText\n"),
        ("padded", titled % ("Padded", "'  '")),
    ):
        write(p, f"entities/{name}.md", body)
        p.register(f"entities/{name}.md", id=name)
        assert p.read(name, raw=True).entity.rdfs_label == name
    p.write({}, id="seven", rdf_type="entity")
    with pytest.raises(ValueError, match="invalid rdfs_label"):
        p.write({}, id="seven", rdfs_label=7, expected=1)
    assert p.read("seven", raw=True).entity.rdfs_label == "seven"
    assert {"numbered", "headtitle", "padded"} <= {item["id"] for item in p.find("Text", field="body")["items"]}


def test_missing_metadata_never_blocks_writing_reading_or_search(p):
    cases = {
        "bare": ("{}", "bare", None),
        "unnamed": ("{'rdfs:comment': 'Only described'}", "unnamed", "Only described"),
        "undescribed": (
            "{'rdfs:label': 'Named only', 'url': 'entities/undescribed.py'}",
            "Named only",
            None,
        ),
        "unlocated": ("{'rdfs:label': 'No url', 'rdfs:comment': 'Without url'}", "No url", "Without url"),
        "blank": ("{'rdfs:label': '', 'rdfs:comment': '', 'url': ''}", "blank", None),
        "padded": ("{'rdfs:label': '  ', 'url': '  ', 'rdfs:comment': '   '}", "padded", None),
        "numbered": ("{'rdfs:label': 7, 'url': True, 'rdfs:comment': 7}", "numbered", None),
        "listed": (
            "{'rdfs:label': ['a'], 'url': ['entities/listed.py'], 'rdfs:comment': ['a']}",
            "listed",
            None,
        ),
        "trimmed": (
            "{'rdfs:label': '  Trimmed  ', 'url': ' entities/trimmed.py ', 'rdfs:comment': ' Padded around '}",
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
        assert p.register(f"entities/{name}.py").entity.rdfs_label == title
        result = p.read(name)
        assert (result["rdfs:label"], result["url"], result["data"]) == (
            title,
            f"entities/{name}.py",
            {"data": name},
        )
        listed = [
            p.find(name, source_kind="python")["items"],
            p.ls("/files/entities")["items"],
        ]
        for hit in (next(i for i in items if i["id"] == name) for items in listed):
            assert (hit["rdfs:label"], hit["url"]) == (title, f"entities/{name}.py")
            assert ("rdfs:comment" in hit) == (description is not None)
            assert hit.get("rdfs:comment") == description
    assert p.read("signed", raw=True).provenance["meta"] == {"author": "research-team"}
    assert p.read("blank", raw=True).provenance["meta"] == {}

    # A file without a declared name keeps the name it is written with.
    write(p, "entities/nameless.py", "FACTBASE_ENTITY = {}\n")
    written = p.write({"path": "entities/nameless.py"}, id="nameless", rdfs_label="Given", rdf_type="entity")
    assert written.entity.rdfs_label == "Given"
    assert p.register("entities/nameless.py", expected=1).entity.rdfs_label == "Given"


def test_live_read_runs_get_with_params_in_the_project(p):
    p.register("entities/revenue.py")
    result = p.read("revenue", params={"limit": 2})
    assert result["id"] == "revenue"
    assert result["ref"] == "factbase://revenue#1"
    assert (result["rdfs:label"], result["rdf:type"], result["url"]) == (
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
    with pytest.raises(RuntimeError, match="provider revenue failed: ValueError: result exceeds max_bytes=200"):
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
        "rows": [{"day": "2024-09-28", "at": "2024-09-28T08:00:00", "amount": "66.72", "ratio": 0.5}],
        "list": [1, 2],
    }


def test_live_read_keeps_stdout_for_the_result(p):
    write(
        p,
        "entities/noisy.py",
        entity(
            "noisy",
            "import subprocess\nimport sys\ndef get(context, params):\n    subprocess.run([sys.executable, '-c', \"print('grandchild noise')\"], check=True)\n    print('entity noise')\n    return [{'n': 1}]\n",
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
    p.write({"path": "entities/tool.py"}, id="tool", rdfs_label="Tool", rdf_type="script")
    assert p.read("tool").entity.content.path == "entities/tool.py"
    with pytest.raises(ValueError, match="entities/ghost.py"):
        p.read("entities/ghost.py")

    p.register("entities/revenue.py")
    write(p, "entities/revenue.py", ENTITY + "\n")
    with pytest.raises(ValueError, match="resource revision unavailable: revenue#1"):
        p.read("revenue", params={"touch": str(marker)})
    assert p.register("entities/revenue.py", expected=1).entity.rev == 2
    assert p.read("revenue", params={"touch": str(marker)})["data"]["rows"]
    marker.unlink()

    # A project module named like a standard-library module stays untouched.
    for name in ("json.py", "types.py"):
        write(p, name, script)
    assert p.read("revenue")["data"]["rows"] and not marker.exists()

    # A bound Python entity is never rebound as a plain file, by either entry point.
    write(p, "entities/revenue.py", script)
    for bind in (lambda: p.register("entities/revenue.py", expected=2), lambda: p.write({"path": "entities/revenue.py"}, id="revenue", expected=2)):
        with pytest.raises(ValueError, match="not a declared Python entity: entities/revenue.py"):
            bind()
    assert len(p.log("revenue")) == 2 and p.read("revenue", raw=True).provenance["meta"]
    assert not marker.exists()


def test_markdown_entities_read_as_before_next_to_a_python_entity(p):
    p.register("entities/revenue.py")
    write(p, "entities/apple.md", APPLE)
    p.register("entities/apple.md", id="apple")
    note = p.read("apple")
    assert note.entity.content.value == "# Apple\n\nFacts stay in the file.\n"
    assert note.entity.content.path == "entities/apple.md"
    assert note.provenance["origin"] == "original"
    with pytest.raises(ValueError, match="params applies only to a live read"):
        p.read("apple", params={"limit": 1})
    assert p.read("apple", raw=True).provenance["meta"]["rdfs:comment"] == "Apple Inc. profile"
    assert p.read("apple", rev=1).entity.id == "apple"
    assert p.read("revenue")["data"]["rows"]


def test_a_provider_field_in_user_data_never_marks_an_entity(p, tmp_path):
    marker = tmp_path / "ran"
    write(p, "entities/apple.md", APPLE)
    p.register("entities/apple.md", id="apple")
    p.write({"value": APPLE.replace("---\n", "---\nprovider: python\n", 1)}, id="apple", expected=1, rdfs_label="Apple")
    p.write({"value": {"provider": "python"}}, id="record", rdfs_label="Record", rdf_type="entity")

    assert p.read("apple").entity.content.value == "# Apple\n\nFacts stay in the file.\n"
    assert p.read("record").entity.content.value == {"provider": "python"}
    for key in ("apple", "record"):
        with pytest.raises(ValueError, match="params applies only to a live read"):
            p.read(key, params={"touch": str(marker)})
    assert p.find("record", source_kind="python")["items"] == []
    assert p.find("apple", source_kind="python")["items"] == []
    assert not marker.exists()


def test_aliases_that_are_not_a_list_of_names_never_break_resolution(p):
    p.register("entities/revenue.py")
    p.write(
        {"value": {"value": "0.10", "aliases": ["net"], "period": "Q1", "unit": "USD"}}, id="price", rdfs_label="price", rdf_type="entity"
    )
    values = [
        ("None", "null"),
        ("'china-revenue'", "AAPL"),
        ("7", "7"),
        ("{'a': 1}", "{a: b}"),
        ("[None, ' ', 3]", '[null, " ", 7]'),
        ("['net', ' ', None, 3]", '[net, " ", null, 7]'),
    ]
    for number, (literal, yaml) in enumerate(values):
        write(
            p,
            f"entities/bad{number}.py",
            f"FACTBASE_ENTITY = {{'rdfs:label': 'Bad', 'aliases': {literal}}}\n\n\ndef get(context, params):\n    return {{}}\n",
        )
        p.register(f"entities/bad{number}.py")
        write(p, f"entities/note{number}.md", f"---\nid: note{number}\nrdfs:label: Note\naliases: {yaml}\n---\nBody.\n")
        p.register(f"entities/note{number}.md", id=f"note{number}")

    # Resolution by alias and by name keeps working for every other entity.
    assert [r["id"] for r in p.resolve("china-revenue")] == ["revenue"]
    assert [r["id"] for r in p.resolve("net")] == ["price"]
    assert p.read("factbase://kb/china-revenue")["id"] == "revenue"
    # Such a value declares no alias at all: it is never matched as a substring.
    assert p.resolve("AAPL") == [] and p.resolve("china") == []
    listed = {i["id"]: i for i in p.ls("/files/entities")["items"]}
    for number in range(len(values)):
        assert "aliases" not in listed[f"bad{number}"] and "aliases" not in listed[f"note{number}"]
    assert listed["revenue"]["aliases"] == ["china-revenue"]

    # A name that two entities really share stays ambiguous: neither is dropped or chosen.
    p.write({"value": {"value": "1", "aliases": ["china-revenue"]}}, id="other", rdfs_label="other", rdf_type="entity")
    assert sorted(r["id"] for r in p.resolve("china-revenue")) == ["other", "revenue"]
    with pytest.raises(ValueError, match="china-revenue"):
        p.read("factbase://kb/china-revenue")


README = "---\nrdfs:label: Entities\nrdfs:comment: Authored and dynamic knowledge.\n---\n# Entities\n\nBody.\n"
APPLE = "---\nid: apple\nrdf:type: company\nrdfs:comment: Apple Inc. profile\nkeywords: [Apple, iPhone]\naliases: [AAPL]\n---\n# Apple\n\nFacts stay in the file.\n"


def test_find_and_ls_expose_metadata_without_executing(p, tmp_path, monkeypatch):
    p.register("entities/revenue.py")
    write(p, "entities/README.md", README)
    p.register("entities/README.md", id="readme")
    write(p, "entities/apple.md", APPLE)
    p.register("entities/apple.md", id="apple")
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

    hit = next(i for i in p.find("china")["items"] if i["id"] == "revenue")
    assert (hit["rdfs:label"], hit["rdfs:comment"], hit["url"]) == (
        "Apple China Revenue",
        "Apple revenue in China by fiscal year",
        "entities/revenue.py",
    )
    assert hit["keywords"] == ["Apple", "China", "revenue"]
    assert hit["source_kind"] == "python"
    assert "rows" not in hit
    assert [i["id"] for i in p.find("china", source_kind="python")["items"]] == ["revenue"]
    assert "revenue" not in {i["id"] for i in p.find("china", source_kind="entity")["items"]}
    note = next(i for i in p.find("iphone")["items"] if i["id"] == "apple")
    assert (note["rdfs:comment"], note["keywords"], note["aliases"], note["url"]) == (
        "Apple Inc. profile",
        ["Apple", "iPhone"],
        ["AAPL"],
        "entities/apple.md",
    )
    assert [r["id"] for r in p.resolve("china-revenue")] == ["revenue"]
    assert [r["id"] for r in p.resolve("AAPL")] == ["apple"]

    roots = p.ls()["items"]
    assert {i["rdfs:label"] for i in roots} == {
        "files",
        "entities",
        "types",
        "topics",
        "views",
    }
    assert all(i["directory"] is True and i["url"] == "/" + i["rdfs:label"] and i["rdfs:comment"] for i in roots)
    (entities,) = p.ls("files")["items"]
    assert (entities["rdfs:label"], entities["directory"], entities["rdfs:comment"]) == (
        "entities",
        True,
        "Authored and dynamic knowledge.",
    )
    children = p.ls("/files/entities")["items"]
    assert {(i["url"], i["rdfs:label"]) for i in children} == {
        ("entities/README.md", "Entities"),
        ("entities/apple.md", "apple"),
        ("entities/guard.py", "guard"),
        ("entities/revenue.py", "Apple China Revenue"),
    }
    assert all(i["directory"] is False and i["rdfs:comment"] for i in children)
    write(p, "sources/README.md", "# Sources\n\nQuarterly filings.\n")
    p.register("sources/README.md", id="sources")
    write(p, "drafts/README.md", "# Drafts\n")
    p.register("drafts/README.md", id="drafts")
    listed = {i["rdfs:label"]: i for i in p.ls("files")["items"]}
    assert [listed[name].get("rdfs:comment") for name in ("drafts", "entities", "sources")] == [
        None,
        "Authored and dynamic knowledge.",
        "Quarterly filings.",
    ]
    assert {i["id"] for i in p.ls("entities")["items"]} == {
        "readme",
        "apple",
        "guard",
        "revenue",
        "sources",
        "drafts",
    }
    definitions = p.ls("types")["items"]
    assert "entity" in {i["rdfs:label"] for i in definitions}
    assert all(i["rdf:type"] == "owl:Class" and i["directory"] is False for i in definitions)
    assert p.read("/types/company").entity.rdf_type == "owl:Class"
    assert [i["id"] for i in p.ls("/types/company")["items"]] == ["apple"]
    page = p.ls("entities", limit=2)
    assert len(page["items"]) == 2 and page["truncated"] is True and page["next_offset"] == 2
    assert not marker.exists()


def test_cli_registers_and_reads_with_params(p, monkeypatch, capsys):
    out = cli(monkeypatch, capsys, p.root, "register", "entities/revenue.py", "--json")
    assert json.loads(out)["entity"]["rdfs:label"] == "Apple China Revenue"
    result = json.loads(cli(monkeypatch, capsys, p.root, "read", "revenue", "--params", '{"limit": 1}', "--json"))
    assert result["data"]["rows"] == [{"fy": "FY2026", "revenue": "66.72"}]
    assert result["url"] == "entities/revenue.py"
    write(p, "entities/tool.py", "print('ordinary')\n")
    error = json.loads(cli(monkeypatch, capsys, p.root, "register", "entities/tool.py", "--json", code=2))
    assert error["error"] == "not a declared Python entity: entities/tool.py"
