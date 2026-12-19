import json
import sys
from pathlib import Path

import pytest

from factbase.cli import main


@pytest.fixture
def cli(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)

    def call(*args, code=0, **record):
        if record:
            args = ("put", json.dumps(record))
        monkeypatch.setattr(sys, "argv", ["factbase", *args])
        capsys.readouterr()
        if code:
            with pytest.raises(SystemExit) as error:
                main()
            assert error.value.code == code
        else:
            main()
        out = capsys.readouterr()
        return json.loads(out.err if code == 2 else out.out)

    call("init")
    return call


def test_ontology(cli):
    for i in ["organism", "sensor"]:
        cli(kind="type", id=i)
    cli(kind="type", id="hybrid", parents=["organism", "sensor"])
    cli(kind="entity", id="a", types=["hybrid", "sensor"])
    cli(kind="entity", id="b", types=["sensor"])
    rel = {
        "kind": "claim",
        "s": "a",
        "p": "observes",
        "target": "b",
        "q": {"site": "west"},
    }
    edge = cli(**rel)
    rule = {
        "kind": "predicate",
        "id": "observes",
        "domain": "organism",
        "range": "sensor",
        "required": ["site"],
    }
    cli(**rule)
    assert cli("path", "b", "a", "--reverse") == ["b", edge, "a"]
    assert cli("path", "a", "b") == ["a", edge, "b"]
    for change in [{"s": "b"}, {"q": {}}, {"value": "x"}]:
        cli(**(rel | change), code=2)
    for r, code in [("organism", 2), ("sensor", 0)]:
        Path("migration").write_text(json.dumps(rule | {"version": 2, "range": r}))
        cli("migrate", "migration", code=code)
    assert len(cli("query", "--id", "observes", "--history")) == 2


def test_two_hops_ignore_literals_and_respect_cutoff(cli):
    for name in ("a", "b", "c"):
        cli(kind="entity", id=name)
    cli(kind="claim", s="a", p="mentions", value="c")
    cli(kind="claim", s="a", p="to", target="b", id="first")
    cutoff = cli("query", "--id", "first")[0]["recorded"]
    cli(kind="claim", s="b", p="to", target="c", id="second")
    assert not cli("--as-of", cutoff, "path", "a", "c")
    route = ["a", "first", "b", "second", "c"]
    assert cli("path", "a", "c") == route
    assert cli("path", "c", "a", "--reverse") == route[::-1]


def test_recompute(cli):
    cli(id="x", kind="entity")
    for i, v in [("a", "0.1"), ("b", "0.2"), ("c", "0.31"), ("m", None), ("z", "0")]:
        cli(
            id=i,
            kind="claim",
            s="x",
            p="amount",
            value=v,
            currency="USD",
            period="2024",
            missing="undisclosed" if v is None else None,
        )

    def formula(i, a, b, op="+", version=1, code=0):
        cli(id=i, kind="formula", args=[a, b], op=op, version=version, code=code)

    formula("f", "a", "b")
    formula("g", "f", "a")
    when = cli("query", "--id", "g")[0]["recorded"]
    assert cli("verify", "f", "c", "0.01")["ok"]
    assert not cli("verify", "f", "c", "0", code=1)["ok"]
    formula("bad", "a", "m", code=2)
    formula("bad", "a", "z", "/", code=2)
    formula("f", "g", "b", version=2, code=2)
    formula("f", "b", "b", version=2)
    assert cli("calc", "g")["value"] == "0.5"
    assert cli("--as-of", when, "calc", "g")["value"] == "0.4"
    assert len(cli("diff", when, "9999-01-01")) == 1
    assert cli("trace", "b", "--reverse")["edges"][0]["id"] == "f"


def test_explicit_growth_periods(cli):
    cli(kind="entity", id="x")
    for year, value in [("2024", 8), ("2025", 9), ("2023", 0)]:
        cli(kind="claim", id=year, s="x", p="mass", unit="kg", value=value, period=year)
    pair = ["2025", "2024"]
    formula = {"kind": "formula", "op": "growth", "version": 1, "id": "g"}
    cli(**formula, args=pair, code=2)
    cli(**formula, args=pair, periods=pair[::-1], code=2)
    cli(**formula, args=["2025", "2023"], periods=["2025", "2023"], code=2)
    cli(**formula, args=pair, periods=pair)
    result = cli("calc", "g")
    assert result["value"] == "12.5" and result["period"] == "2025"
    assert result["dimensions"] == {"%": 1}


def test_sources(cli):
    cli(kind="entity", id="e")
    claim = {
        "kind": "claim",
        "s": "e",
        "p": "color",
        "start": "2020-01-01",
        "end": "2021-01-01",
        "disclosed": "2022-02-02",
    }
    for i in ("red", "blue"):
        Path("doc").write_text("color: " + i)
        cli("import", "doc", i)
        h = cli("extract", i)[0]
        assert h["offset"] == 7
        cli(**claim, id=i, value=i, evidence=[h["id"]])
        assert cli("trace", i)["edges"][0]["edges"][0]["id"] == h["source"]
    cli(kind="decision", args=["red", "blue"], actor="reviewer", reason="corrected")
    assert cli("conflicts")[0]["decision"]["args"][0] == "red"
    assert not cli("query", "--kind", "claim", "--valid", "2021-01-01")
    assert not cli("query", "--known", "2021-01-01")
    assert len(cli("query", "--known", "2023-01-01")) == 2
    cli(**claim, id="red", value="green", code=2)


def test_decision_invalidates_inputs_without_rewriting_history(cli):
    cli(kind="entity", id="org")
    item = {"kind": "claim", "s": "org", "p": "cash", "unit": "USD"}
    cli(**item, id="a", value="1")
    cli(**item, id="same", value="1.00", q={})
    assert not cli("conflicts")
    cli(**item, id="b", value="2")
    cli(**item, id="parent", value="1", q={"scope": "parent"})
    assert "scope" in cli("verify", "a", "parent", "0", code=2)["error"]
    formula = {"kind": "formula", "id": "f", "op": "+"}
    cli(**formula, args=["a", "a"], version=1)
    cli(kind="inference", id="i", s="org", p="cash", value="2", unit="USD",
        args=["f"], reason="estimate")
    when = cli("query", "--id", "i")[0]["recorded"]
    decision = {"kind": "decision", "actor": "reviewer", "reason": "revision"}
    cli(**decision, args=["b", "a"], code=2)
    cli(**decision, args=["b", "a", "same"])
    assert "rejected" in cli("calc", "f", code=2)["error"]
    cli(**formula, args=["b", "b"], version=2)
    assert cli("calc", "f")["value"] == "4"
    assert "stale" in cli("calc", "i", code=2)["error"]
    assert cli("--as-of", when, "calc", "i")["value"] == "2"
    assert not cli("--as-of", when, "trace", "b", "--reverse")["edges"]
    cli(**item, id="c", value="3")
    assert cli("conflicts")[0]["decision"] is None
    assert "stale" in cli("calc", "f", code=2)["error"]


def test_pdf_preview_review_and_trace(cli):
    pdf = pytest.importorskip("pymupdf")
    pytest.importorskip("regex")
    with pdf.open() as doc:
        doc.new_page().insert_text((30, 40), "Trial\nMass\nDry 1,200.01\nWet 0.02")
        doc.new_page().insert_text((30, 40), "Total 1,200.03\nEnd\nOther 0.03")
        doc.save("sample.pdf")
    config = Path(".factbase/mapping.yaml")
    config.write_text(r"""subject: experiment
header: Trial
tables:
  samples:
    scope: trial
    start: Mass
    stop: End
    pattern: '^(?P<label>\w+) +(?P<mass>[\d,.]+)$'
    columns:
      mass: {period: run, unit: kg}
checks:
  - {table: samples, column: mass, left: Dry, op: '+', right: Wet, expected: Total}
""")
    args = ["extract", "--pdf", "sample.pdf"]
    result = cli(*args)
    assert result["counts"] == {"samples": 3}
    assert cli("doctor")["events"] == 0
    apply = [*args, "--apply", result["digest"]]
    cli(*apply, "--source", "changed", code=2)
    assert cli("doctor")["events"] == 0
    cli(*apply)
    before = cli("doctor")
    cli(*apply)
    assert cli("doctor") == before
    assert cli(*result["checks"][0]["verify"])["ok"]
    citation = result["candidates"][-1]["citation"]
    binding = citation["binding"]
    assert binding["q"]["scope"] == "trial"
    fact = dict(kind="fact", evidence=[citation["id"]], reason="checked", **binding)
    cli(**fact)
    for change in [{"unit": "g"}, {"period": "old"}, {"q": {}}, {"value": "0"}]:
        assert "evidence" in cli(**(fact | change), code=2)["error"]
    assert citation["page"] == 2 and citation["boxes"]
    doc = cli("query", "--id", citation["source"])[0]
    assert doc["text"].startswith(citation["quote"], citation["offset"])
    assert doc["sha256"] == result["sha256"]


def test_pdf_rolls_back_invalid_claim(cli):
    pdf = pytest.importorskip("pymupdf")
    pytest.importorskip("regex")
    cli(kind="predicate", id="depth", range="decimal", min=0)
    with pdf.open() as doc:
        doc.new_page().insert_text((10, 30), "depth 1\ndepth -1")
        doc.save("values.pdf")
    Path("rules.yaml").write_text(r"""subject: lake
tables:
  survey:
    pattern: '^(?P<label>\w+) +(?P<v>-?\d+)$'
    columns:
      v: {period: sample, unit: m}
""")
    args = ["extract", "--pdf", "values.pdf", "--mapping", "rules.yaml"]
    digest = cli(*args)["digest"]
    assert "range" in cli(*args, "--apply", digest, code=2)["error"]
    assert cli("doctor")["events"] == 1


def test_bundle(cli):
    root = Path("set")
    root.mkdir()
    (root / "a.md").write_text(
        "---\ntype: Novel\nx: yes\ngenerated: {at: 2024-01-01}\nverified: {at: 2023-01-01, by: human:x}\nstale_after: invalid\n---\n[up](../bad) [local](/x%20y.md)"
    )
    (root / "leak").symlink_to("../.factbase/config.yaml")
    cli("ingest", "set", code=2)
    (root / "leak").unlink()
    cli("ingest", "set")
    x = cli("catalog", "set")[0]
    assert (
        x["meta"]["x"] == "yes"
        and x["freshness"] == "malformed"
        and x["trust"] == "unverified"
    )
    assert [l["target"] for l in x["links"]] == [None, "x y.md"]
