import json
import sys

import pytest

from factbase_cli import (
    CommittedError,
    Entity,
    Factbase,
    KnowledgeResult,
    Projection,
    fingerprint,
    trust,
    untrust,
)
from factbase_cli.cli import main

APP = '''
from pathlib import Path
from factbase_cli import Application, Registry
marker = Path(__file__).with_name('loaded')
marker.touch()
app = Application()
math = Registry()

@math.function('scale')
def scale(x):
    return x

app.include(math)

@app.function('scale', version='2', replace=True)
def adjusted(x):
    return x.combine('+', x)

@app.aggregate('total')
def total(values):
    return values[0].combine('+', values[1])

@app.type('sensor')
def sensor(fields):
    if fields['value'] < 0:
        raise ValueError('negative sensor')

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
    tx.call('write', id='draft', body='draft', path='draft.md', expected=0)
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
def project(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    project = Factbase(tmp_path / "lab")
    project.init()
    return project


def activate(p, code=APP):
    path = p.root / ".factbase/app.py"
    path.write_text(code)
    trust(p.root, fingerprint(p.root))
    return path


def cli(p, monkeypatch, capsys, *args, code=0):
    monkeypatch.setattr(sys, "argv", ["factbase", "--project", str(p.root), *args])
    assert main() == code
    output = capsys.readouterr()
    return output.err if code else output.out


def test_trust_boundary(project, monkeypatch, capsys):
    p = project
    path = p.root / ".factbase/app.py"
    marker = path.with_name("loaded")
    path.write_text(APP)
    assert "sample" not in p.schema() and not marker.exists()
    digest = cli(p, monkeypatch, capsys, "fingerprint").strip()
    cli(p, monkeypatch, capsys, "trust", digest)
    assert "sample" not in json.loads(
        cli(p, monkeypatch, capsys, "--safe", "schema", "--json")
    )
    assert not marker.exists()
    assert "sample" in p.schema() and marker.exists()
    other = Factbase(p.root.parent / "library")
    other.init()
    (other.root / ".factbase/app.py").write_text(APP)
    assert "sample" not in other.schema()
    marker.unlink()
    path.write_text(APP + "\n# new code")
    assert "sample" not in p.schema() and not marker.exists()
    with pytest.raises(ValueError, match="changed"):
        trust(p.root, digest)
    trust(p.root, fingerprint(p.root))
    assert "sample" in p.schema()
    untrust(p.root)
    assert "sample" not in p.schema()


def obsolete_test_components_and_transactions(project, monkeypatch, capsys):
    p = project
    activate(p)
    assert p.schema()["sample"]["mode"] == "write"
    assert json.loads(cli(p, monkeypatch, capsys, "sample", "a", "11", "--json")) == {
        "value": 11
    }
    assert p.call("sample", key="a", text="12", expected=1) == {"value": 12}
    for text in ("-1", "101"):
        with pytest.raises(ValueError):
            p.call("sample", key="a", text=text, expected=2)
    assert p.get("a").entity.rev == 2
    with pytest.raises(ValueError, match="read-only"):
        p.call("illegal")
    with pytest.raises(ValueError, match="aborted"):
        p.call("abort")
    assert not (p.root / "draft.md").exists() and not p.query(where={"id": "draft"})
    with pytest.raises(CommittedError, match="offline") as error:
        p.call("notify")
    assert (
        error.value.result == {"value": 5} and p.get("done").entity.content.value == 5
    )
    assert p.eval("total(scale(@a.value), @done.value)")["value"] == "29"
    (p.root / "sample.xyz").write_text("raw")
    (key,) = p.sync()["changed"]
    assert p.read(key).context["extracted"] == "RAW"
    assert (
        cli(
            p, monkeypatch, capsys, "read", "a", "--view", "card", "--format", "label"
        ).strip()
        == "reading=12"
    )
    assert Factbase(p.root, safe=True).read("a", raw=True).entity.content.value == 12


def test_operation_spec_is_schema_and_dispatch_contract(project):
    activate(project)
    spec = project._operations(project.application)["sample"]
    schema = project.schema()["sample"]
    assert spec.name == "sample"
    assert spec.mode == "write"
    assert spec.parameters["key"]["required"] is True
    assert spec.handler is project.application.entries["command"]["sample"].fn
    assert schema["mode"] == spec.mode
    assert schema["parameters"] == spec.parameters
    assert project.call("sample", key="descriptor", text="7") == {"value": 7}


def test_snapshot_and_views(project, monkeypatch, capsys):
    p = project
    path = activate(p)
    p.call("sample", key="a", text="10")
    p.put("estimated", "formula", {"expression": "scale(@a.value)"}, id="f")
    body = "## Display\n```factbase\ncard a\n```\n"
    p.write("note", path="note.md", body=body)
    p.snapshot("before")
    p.call("sample", key="a", text="14", expected=1)
    assert "10" in p.render("note", as_of="before")["body"]
    assert (
        "14" in p.render("note")["body"] and p.get("note").entity.content.value == body
    )
    result = p.read("f", as_of="before", trace=True)
    assert isinstance(result, KnowledgeResult) and result.context["value"] == "20"
    assert result.context["components"]["function:scale"].startswith("2@")
    assert (
        json.loads(
            cli(
                p,
                monkeypatch,
                capsys,
                "read",
                "f",
                "--as-of",
                "before",
                "--trace",
                "--json",
            )
        )
        == result.to_dict()
    )
    assert p.read("f", view="dependencies").rows[0]["target"] == "a"
    assert len(p.read("a", view="timeline", as_of="before").rows) == 1
    assert isinstance(p.read("a", view="table"), Projection)
    assert "seq" not in result.to_dict()["entity"]
    path.write_text(APP + "\n# changed")
    trust(p.root, fingerprint(p.root))
    for key, options in [("f", {}), ("a", {"view": "card"})]:
        with pytest.raises(ValueError, match="historical component unavailable"):
            p.read(key, as_of="before", **options)
    assert p.read("f", raw=True, rev=1).entity.content.expression == "scale(@a.value)"


def test_identity_writeback_and_graph(project):
    p = project
    for key in ("a", "b"):
        p.save(Entity("same", "reading", 1, id=key))
    assert {item["id"] for item in p.resolve("same")} == {"a", "b"}
    p.link("a", "b", "peer")
    p.link("b", "a", "peer")
    p.link("a", "b", "peer", pin=1)
    assert len(p.read("a", expand=True, depth=10).entities) == 1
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
    assert p.get("a").entity.rev == 1 and p.get("b").entity.rev == 2
    assert {(e.id, e.rev) for e in p.read("a", expand=True).entities} == {
        ("b", 1),
        ("b", 2),
    }
    p.delete("b", expected=2)
    assert p.read("a", expand=True).diagnostics["missing"]


def test_evidence_and_readable_output(project, monkeypatch, capsys):
    p = project
    p.write("doc", path="doc.md", body="Rain: 20 mm")
    p.write(
        "proof",
        data={
            "kind": "evidence",
            "source": "doc",
            "quote": "20",
            "offset": 6,
            "binding": {"value": 20, "unit": "mm"},
        },
    )
    p.write(
        "rain",
        data={
            "kind": "fact",
            "title": "North",
            "value": 20,
            "unit": "mm",
            "evidence": ["proof"],
        },
    )
    p.update("doc", 1, {"body": "Rain: 30 mm"}, reason="new source")
    human = cli(p, monkeypatch, capsys, "read", "rain")
    assert "North" in human and "20 mm" in human and "sha256" not in human
    (citation,) = p.read("rain", view="evidence").rows
    assert (
        citation["source_rev"] == 1
        and citation["offset"] == 6
        and citation["quote"] == "20"
    )
    p.write("cycle", path="cycle.md", body="```factbase\noverview cycle\n```")
    with pytest.raises(ValueError, match="cycle"):
        p.render("cycle")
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
    trust(p.root, fingerprint(p.root))
    with pytest.raises(RuntimeError, match="broken"):
        p.schema()
    safe = Factbase(p.root, safe=True)
    assert safe.read("first", raw=True).entity.content.value == 2
    safe.write("plain", data={"value": 1})
    assert safe.get("plain").entity.rev == 1
