import json
import sys

import pytest

from factbase_cli import (
    Entity,
    Factbase,
    KnowledgeResult,
    Projection,
)
from factbase_cli.cli import main

APP = '''
from pathlib import Path
from factbase_cli import Application, Registry
marker = Path(__file__).with_name('loaded')
marker.touch()
app = Application()
sensors = Registry()

@sensors.type('sensor')
def sensor(fields):
    if fields['value'] < 0:
        raise ValueError('negative sensor')

app.include(sensors)

@app.validator('range')
def upper(kind, fields):
    if kind == 'sensor' and fields['value'] > 100:
        raise ValueError('out of range')

@app.content('xyz')
def extract(raw):
    return raw.decode().upper()

@app.parser('reading')
def parse(text):
    return int(text)

@app.command('sample', write=True)
def sample(tx, key: str, text: str, expected: int = 0):
    """Parse and record a sensor reading."""
    value = tx.parse('reading', text)
    tx.put('reading', 'sensor', {'value': value}, id=key, expected=expected)
    return {'value': tx.read(key).entity.content.value}

@app.command('illegal')
def illegal(tx):
    return tx.put('reading', 'sensor', {'value': 1}, id='bad', expected=0)

@app.command('abort', write=True)
def abort(tx):
    tx.put('draft', 'note', {'path': 'draft.md', 'value': 'draft'}, id='draft', expected=0)
    return {}

@app.command('notify', write=True)
def notify(tx):
    return tx.call('sample', key='done', text='5')

@app.view('card')
def card(result):
    return [{'label': result.entity.name, 'number': result.entity.content.value}]

@app.renderer('label')
def label(projection):
    row = projection.rows[0]
    return f"{row['label']}={row['number']}"

order = []
@app.middleware('outer')
def outer(tx, name, next):
    order.append('outer')
    result = next()
    order.append('out')
    return result

@app.middleware('inner')
def inner(tx, name, next):
    order.append('inner')
    return next()

@app.before_commit('check')
def check(tx, name):
    assert order[-3:] == ['outer','inner','out']
    if name == 'abort':
        raise ValueError('aborted')

@app.after_commit('report')
def report(name, result):
    if name == 'notify':
        raise RuntimeError('offline')
'''


@pytest.fixture
def project(tmp_path):
    return Factbase(tmp_path / "lab")


def activate(p, code=APP):
    path = p.root / ".factbase/app.py"
    path.write_text(code)
    return path


def cli(p, monkeypatch, capsys, *args, code=0):
    monkeypatch.setattr(sys, "argv", ["factbase", "--project", str(p.root), *args])
    assert main() == code
    output = capsys.readouterr()
    return output.err if code else output.out


def test_local_application_and_safe_mode(project, monkeypatch, capsys):
    p = project
    marker = activate(p).with_name("loaded")
    assert "sample" not in json.loads(
        cli(p, monkeypatch, capsys, "--safe", "schema", "--json")
    )
    assert not marker.exists()
    assert "sample" in p.schema() and marker.exists()


def test_operation_spec_is_schema_and_dispatch_contract(project):
    activate(project)
    spec = project._operations(project.application)["sample"]
    schema = project.schema()["sample"]
    assert spec.name == "sample"
    assert spec.mode == "write"
    assert spec.write is True
    assert spec.parameters["key"]["required"] is True
    assert spec.handler is project.application.entries["command"]["sample"].fn
    assert schema["mode"] == spec.mode
    assert schema["parameters"] == spec.parameters
    assert project.call("sample", key="descriptor", text="7") == {"value": 7}


def test_snapshot_and_views(project, monkeypatch, capsys):
    p = project
    path = activate(p)
    p.call("sample", key="a", text="10")
    body = "## Display\n```factbase\ncard a\n```\n"
    p.put("note", "entity", {"value": body, "path": "note.md"}, id="note")
    p.snapshot("before")
    p.call("sample", key="a", text="14", expected=1)
    result = p.read("note", as_of="before", trace=True)
    assert isinstance(result, KnowledgeResult) and "10" in result.entity.content.value
    assert "14" in p.read("note").entity.content.value and p.read("note", raw=True).entity.content.value == body
    assert result.context["components"]["view:card"] == "1"
    assert (
        json.loads(
            cli(
                p,
                monkeypatch,
                capsys,
                "read",
                "note",
                "--as-of",
                "before",
                "--trace",
                "--json",
            )
        )
        == result.to_dict()
    )
    assert p.read("note", view="dependencies").rows[0]["object"] == "a"
    assert len(p.read("a", view="timeline", as_of="before").rows) == 1
    assert isinstance(p.read("a", view="table"), Projection)
    assert "seq" not in result.to_dict()["entity"]
    path.write_text(APP.replace("app.view('card')", "app.view('card', version='2')"))
    changed = Factbase(p.root)
    for key, options in [("note", {}), ("a", {"view": "card"})]:
        with pytest.raises(ValueError, match="historical component unavailable"):
            changed.read(key, as_of="before", **options)
    assert changed.read("note", raw=True, rev=1).entity.content.value == body


def test_identity_writeback_and_graph(project):
    p = project
    for key in ("a", "b"):
        p.save(Entity("same", "reading", 1, id=key))
    assert {item["id"] for item in p.resolve("same")} == {"a", "b"}
    p.add("a", "peer", "b")
    p.add("b", "peer", "a")
    assert len(p.trace("a", depth=10)["nodes"]) == 1
    assert p.read("a", expand=True, budget=0).diagnostics["truncated"]
    result = p.update(
        "b",
        1,
        {"data": {"title": "same", "type": "reading", "value": 3}},
        reason="corrected",
    )
    assert (
        result.entity.rev == 2
        and p.read("b", view="timeline").rows[-1]["reason"] == "corrected"
    )
    with pytest.raises(ValueError, match="revision conflict"):
        p.update("b", 1, {"data": {"value": 2}})
    assert p.read("a", raw=True).entity.rev == 1 and p.read("b", raw=True).entity.rev == 2
    assert {(e.id, e.rev) for e in p.read("a", expand=True).entities} == {
        ("b", 2),
    }
    with pytest.raises(ValueError, match="remove triples referencing b"):
        p.delete("b", expected=2)
    assert p.objects(subject="a")["items"] == ["b"]


def test_evidence_and_readable_output(project, monkeypatch, capsys):
    p = project
    p.put("doc", "entity", {"value": "Rain: 20 mm", "path": "doc.md"}, id="doc")
    p.put("proof", "evidence", {"value": {"source": "doc", "quote": "20", "offset": 6, "binding": {"value": 20, "unit": "mm"}}}, id="proof")
    p.put("North", "fact", {"value": {"value": 20, "unit": "mm", "evidence": ["proof"]}}, id="rain")
    p.update("doc", 1, {"body": "Rain: 30 mm"}, reason="new source")
    human = cli(p, monkeypatch, capsys, "read", "rain")
    assert "North" in human and "20 mm" in human and "sha256" not in human
    (citation,) = p.read("rain", view="evidence").rows
    assert (
        citation["source_rev"] == 1
        and citation["offset"] == 6
        and citation["quote"] == "20"
    )
    p.put("cycle", "entity", {"value": "```factbase\noverview cycle\n```", "path": "cycle.md"}, id="cycle")
    with pytest.raises(ValueError, match="cycle"):
        p.read("cycle")
    assert not p.check()["ok"]


def test_nested_failure_and_broken_application(project):
    p = project
    path = activate(
        p,
        APP
        + """
@app.command('swallow',write=True)
def swallow(tx):
    tx.call('sample',key='first',text='1')
    try:
        tx.call('sample',key='second',text='-1')
    except ValueError:
        return 'ignored'
""",
    )
    with pytest.raises(ValueError, match="nested failure"):
        p.call("swallow")
    assert not p.resolve("reading")
    p.call("sample", key="first", text="2")
    path.write_text('raise RuntimeError("broken installation")')
    with pytest.raises(RuntimeError, match="broken"):
        Factbase(p.root).schema()
    safe = Factbase(p.root, safe=True)
    assert safe.read("first", raw=True).entity.content.value == 2
    safe.put("plain", "entity", {"value": {"value": 1}}, id="plain")
    assert safe.read("plain", raw=True).entity.rev == 1
