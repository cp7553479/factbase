import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from factbase_cli import Factbase, store


@pytest.fixture
def p(tmp_path):
    project = Factbase(tmp_path, actor="tester")
    project.init()
    return project


def test_project_constructs_before_init(tmp_path):
    project = Factbase(tmp_path / "kb")

    assert project.root == tmp_path / "kb"
    assert (project.root / ".factbase" / "facts.sqlite").exists()
    assert (project.root / ".factbase" / "semantic.sqlite").exists()
    for relative in ("templates/input", "templates/output", "templates/context"):
        assert (project.root / ".factbase" / relative).is_dir()


def test_optional_confidence_on_entities_and_relations(tmp_path):
    project = Factbase(tmp_path)
    project.put("A", "note", {"value": "x"}, id="a", confidence="0.75")
    project.put("B", "note", {"value": "y"}, id="b")
    project.relate("r", "supports", "a", "b", confidence="1")
    assert project.read("a").entity.confidence == "0.75"
    assert project.read("r").entity.confidence == "1"
    with pytest.raises(ValueError, match="confidence"):
        project.put("C", "note", {"value": "z"}, id="c", confidence="1.1")


def test_revision_lifecycle(p):
    first = p.write(
        "paper", path="papers/a.md", body="original", data={"title": "A"}, expected=0
    )
    assert p.write("paper", body="original", expected=1) == first
    p.snapshot("initial")
    p.write("paper", body="edited", expected=1)
    assert p.read("paper", as_of=first.context["at"]).entity.content.value == "original"
    assert p.read("paper", as_of="initial").entity.content.value == "original"
    assert p.read("paper", rev=1).entity.content.value == "original"
    assert p.read("paper").entity.rev == 2 and p.diff("paper", 1, 2)
    p.delete("paper", expected=2)
    assert not (p.root / "papers/a.md").exists()
    with pytest.raises(ValueError):
        p.read("paper")
    assert p.history("paper")[-1]["deleted"]
    assert p.recover("paper", expected=3).entity.content.value == "edited"
    p.revert("paper", 1, expected=4)
    assert (p.root / "papers/a.md").read_text().endswith("original")
    assert [r["actor"] for r in p.history("paper")] == ["tester"] * 5
    with sqlite3.connect(p.root / ".factbase/facts.sqlite") as db:
        for sql in ["delete from revisions", "update revisions set at=0"]:
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(sql)


def test_sync(p):
    a = p.root / "α.md"
    a.write_text("first")
    (key,) = p.sync()["changed"]
    assert p.sync()["changed"] == []
    b = p.root / "β.md"
    a.rename(b)
    b.write_text(b.read_text() + " second")
    assert p.sync()["changed"] == [key] and p.read(key).entity.content.path == "β.md"
    a.write_bytes(b.read_bytes())
    c = p.root / "c.md"
    c.write_text("pending")
    with pytest.raises(ValueError, match="duplicate"):
        p.sync()
    assert c.read_text() == "pending"
    a.unlink()
    b.unlink()
    assert p.sync()["missing"] == ["β.md"]
    assert p.read(key).entity.content.value == "first second"
    assert not p.check()["ok"]


def test_conflict_and_rollback(p, monkeypatch):
    p.write("a", path="a.md", body="one")
    a = p.root / "a.md"
    original = a.read_bytes()
    a.write_text("external")
    with pytest.raises(ValueError):
        p.write("a", body="overwrite", expected=1)
    assert a.read_text() == "external"
    a.write_bytes(original)
    real = store.replace

    def fail(path, before, after):
        if path.name == "b.md":
            raise OSError("disk full")
        return real(path, before, after)

    monkeypatch.setattr(store, "replace", fail)
    with pytest.raises(OSError):
        p.write("a", path="b.md", expected=1)
    assert a.read_bytes() == original and len(p.history("a")) == 1
    assert not (p.root / ".factbase/pending.json").exists()
    with pytest.raises(ValueError):
        p.write("b", path="../b.md", body="unsafe")

    def attempt(body):
        try:
            return p.write("a", body=body, expected=1).entity.rev
        except ValueError:
            return 0

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, ["two", "three"])) == [0, 2]
    assert p.check()["ok"]


def test_graph(p):
    for key in "abc":
        p.write(key, data={"kind": "person"})
    p.link("a", "b", "member")
    p.link("a", "c", "member")
    p.link("c", "a", "knows")
    p.snapshot("before")
    assert p.check()["ok"] and p.trace("a", limit=1)["truncated"]
    assert p.trace("a", budget=0)["truncated"]
    assert p.path("b", "c")["path"] == ["b", "a", "c"]
    assert not p.path("b", "a", direction="out")["path"]
    assert (
        len(p.trace("a", direction="out", relation="member", kind="person")["nodes"])
        == 2
    )
    p.unlink("a", "b", "member", expected=1)
    assert not p.path("a", "b")["path"]
    assert p.path("a", "b", as_of="before")["path"] == ["a", "b"]
    p.write("doc", body="[a](fb:a)", path="notes/doc.md")
    p.write("ref", body="[doc](notes/doc.md)", path="ref.md")
    assert p.path("ref", "a", relation="link")["path"] == ["ref", "doc", "a"]
    assert len(p.query(where={"kind": "person"})) == 3
    assert p.search("FB:A")["total"] == 0
    assert p.full_text_search("FB:A")["items"][0]["source_kind"] == "document_chunk"


def test_search_fuzzy_is_explicit(p):
    p.write("doc", body="The observability report", path="notes/doc.md")
    assert p.search("observabilty")["total"] == 0
    assert p.full_text_search("observabilty", fuzzy=True)["total"] == 1


def test_search_returns_compact_entity_summary(p):
    p.put("compact", "note", {"value": "long body", "value_type": "text"}, id="compact")
    item = p.search("compact")["items"][0]
    assert item["name"] == "compact"
    assert "summary" not in item
    assert "body" not in item


def test_search_filters_sorts_and_paginates(p):
    p.write("zeta", path="notes/zeta.md", body="shared term")
    p.write("alpha", path="notes/alpha.md", body="shared term")
    result = p.full_text_search("shared", limit=1, path="notes/alpha.md")
    assert result["total"] == 1
    assert result["items"][0]["id"] == "alpha"
    assert result["next_offset"] is None


def test_search_semantic_scope_merges_vector_hits_and_checks_conflicts(tmp_path):
    class Provider:
        model = "test"
        version = "1"

        def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

    project = Factbase(tmp_path, embedding_provider=Provider())
    project.semantic_index.upsert(
        "factbase://vector#1",
        "vector text",
        name="vector",
        kind="note",
        vector=[1.0, 0.0],
        model="test",
        version="1",
    )
    result = project.search("query", scope="semantic", limit=1)
    assert result["items"][0]["source_kind"] == "semantic"
    assert result["items"][0]["semantic_score"] == 1.0
    with pytest.raises(ValueError, match="conflicting source_kind and scope"):
        project.search("query", scope="semantic", source_kind="entity")


def test_lightweight_ontology_operations(p):
    created = p.type_define("Invoice", id="invoice")
    assert created["id"] == "invoice"
    p.property_define(
        "total", domain="Invoice", value_type="decimal", id="invoice_total"
    )
    p.relation_define(
        "issued_by", domain="Invoice", range="Company", id="invoice_issued_by"
    )
    assert p.type_list()[0]["name"] == "Invoice"
    assert p.property_describe("invoice_total")["id"] == "invoice_total"
    assert p.relation_list()[0]["name"] == "issued_by"
    assert p.validate("invoice", kind="TypeDefinition")["valid"]
    invalid = p.validate("invoice", kind="PropertyDefinition")
    assert invalid["valid"] is False and invalid["errors"][0]["field"] == "kind"


def test_formulas(p):
    p.write(
        "price",
        data={"value": "0.10", "aliases": ["net"], "period": "Q1", "unit": "USD"},
    )
    body = "```fel\ntotal = @net.value + @price#1.value\n```\n`= format(total, 2)`\n```python\n`= open(1)`\n```\n    \n    `= bad`\n"
    p.write("note", path="note.md", body=body)
    p.snapshot("close")
    p.write(
        "price",
        expected=1,
        data={"value": "0.20", "aliases": ["net"], "period": "Q1", "unit": "USD"},
    )
    assert p.read("note", raw=True).entity.content.value == body
    out = p.read("note", trace=True)
    assert "0.30" in out.entity.content.value and "`= bad`" in out.entity.content.value
    assert {t["rev"] for t in out.provenance["trace"] if t["id"] == "price"} == {1, 2}
    assert p.eval("@note.total", as_of="close")["value"] == "0.20"
    assert p.trace("price", direction="in")["nodes"][0]["id"] == "note"
    assert p.eval("round(1.005,2)")["value"] == "1.01"
    assert p.eval("sum(1, 2*3, abs(-1)) / 2")["value"] == "4"
    assert p.eval("9007199254740993.01 + 0.02")["value"] == "9007199254740993.03"
    for rev, change in enumerate([{"unit": "kg"}, {"period": "Q2"}, {"value": None}]):
        p.write(
            "other", data=p.read("price").entity.content.value | change, expected=rev
        )
        with pytest.raises(ValueError):
            p.eval("@price.value + @other.value")
    with pytest.raises(ValueError, match="ambiguous"):
        p.eval("@net.value")
    p.write("note", body="```fel\na=b\nb=a\n```", expected=1)
    with pytest.raises(ValueError, match="cycle"):
        p.render("note")
    assert not p.check()["ok"]


def test_markdown_formula_diagnostics_are_per_formula(p):
    p.write("doc", path="doc.md", body="`= @missing.value` and `= 1 / 0`")
    result = p.read("doc")
    assert "[missing_field]" in result.entity.content.value
    assert "[division_by_zero]" in result.entity.content.value
    assert [d["code"] for d in result.diagnostics["formulas"]] == [
        "missing_field",
        "division_by_zero",
    ]
    with pytest.raises((ValueError, ArithmeticError)):
        p.render("doc")


@pytest.mark.parametrize(
    "expr",
    [
        '__import__("os")',
        'open("file")',
        "SELECT 1",
        "@missing.value",
        "1 / 0",
        "(1).__class__",
        "2**10",
        "exec(1)",
        "1; DROP TABLE revisions",
    ],
)
def test_closed_language(p, expr):
    with pytest.raises((ValueError, ArithmeticError)):
        p.eval(expr)
    assert p.query() == []


def test_provenance_and_plugins(p):
    src = p.root / "source.txt"
    src.write_text("Rain: 20 mm")
    key = p.import_text(str(src)).entity.id
    data = {
        "kind": "evidence",
        "source": key,
        "quote": "20",
        "url": src.as_uri(),
        "offset": 6,
        "binding": {"value": 20, "unit": "mm"},
    }
    with pytest.raises(ValueError):
        p.write("proof", data=data | {"offset": 1})
    p.write("proof", data=data)
    fact = {"kind": "fact", "value": 20, "unit": "mm", "evidence": ["proof"]}
    p.write("rain", data=fact)
    with pytest.raises(ValueError):
        p.write("rain", data=fact | {"unit": "cm"}, expected=1)
    assert p.eval("@rain.value")["trace"][0]["evidence"] == ["proof"]
    config = p.root / ".factbase/plugins.toml"
    rule = '[validation]\nkind="reading"\nrequired=["unit"]'
    config.write_text(rule)
    p.write("x", data={"kind": "reading"})
    config.write_text('enabled=["validation"]\n' + rule)
    with pytest.raises(ValueError):
        p.write("y", data={"kind": "reading"})


def test_okf(p):
    pytest.importorskip("ruamel.yaml")
    root = p.root / "bundle"
    root.mkdir()
    (root / "index.md").write_bytes(b'---\r\nokf_version: "0.3"\r\n---\r\n# Welcome')
    (root / "asset").write_bytes(bytes(range(256)))
    assert len(p.okf_import(str(root))) == 2
    out = p.root / "export"
    assert p.okf_export(str(out), bundle="bundle") == 2
    for f in root.iterdir():
        assert f.read_bytes() == (out / f.name).read_bytes()
    assert p.okf_export(str(p.root / "publish")) == 3


def test_pdf(p):
    pdf = pytest.importorskip("pymupdf")
    pytest.importorskip("regex")
    pytest.importorskip("ruamel.yaml")
    src = p.root / "samples.pdf"
    with pdf.open() as doc:
        doc.new_page().insert_text((30, 40), "Dry 1,200.01\nWet 0.02\nTotal 1,200.03")
        doc.save(src)
    (p.root / ".factbase/mapping.yaml").write_text(r"""subject: experiment
tables:
  samples:
    pattern: '^(?P<label>\w+) +(?P<mass>[\d,.]+)$'
    columns:
      mass: {period: run, unit: kg}
checks:
  - {table: samples, column: mass, left: Dry, op: '+', right: Wet, expected: Total}
""")
    result = p.pdf(str(src))
    assert result["counts"] == {"samples": 3} and p.query() == []
    with pytest.raises(ValueError):
        p.pdf(str(src), apply="wrong")
    p.pdf(str(src), apply=result["digest"])
    assert len(p.query(kind="claim")) == 3 and p.check()["ok"]


def test_failed_commit_and_interrupted_write(p, monkeypatch):
    p.write("a", body="old", path="a.md")
    file = p.root / "a.md"
    old = file.read_text()

    class FailedCommit(sqlite3.Connection):
        def commit(self):
            raise sqlite3.OperationalError("injected commit failure")

    connect = sqlite3.connect
    with monkeypatch.context() as m:
        m.setattr(
            sqlite3,
            "connect",
            lambda *args, **kwargs: connect(*args, factory=FailedCommit, **kwargs),
        )
        with pytest.raises(sqlite3.OperationalError):
            p.write("a", body="new", expected=1)
    assert file.read_text() == old and len(p.history("a")) == 1
    pending = p.root / ".factbase/pending.json"
    pending.write_text(store.dump(["aborted", {"a.md": [old, "uncommitted"]}]))
    file.write_text("uncommitted")
    p.write("b", data={"value": 1})
    assert file.read_text() == old and not pending.exists() and p.check()["ok"]


def test_dimensions_pins_and_sources(p):
    p.write("a", data={"value": "0", "dimensions": {"region": "north"}})
    p.write("b", data={"value": "0", "dimensions": {"region": "west"}})
    with pytest.raises(ValueError, match="dimensions"):
        p.eval("@a.value + @b.value")
    p.link("a", "b", "prior", pin=1)
    p.write("b", data={"value": "3"}, expected=1)
    assert p.read("a", expand=True).entities[0].content.value["value"] == "0"
    p.snapshot("dated")
    p.delete("b", expected=2)
    assert p.eval("@b#1.value")["value"] == "0"
    with pytest.raises(ValueError):
        p.eval("@b#3.value", as_of="dated")
    assert p.check()["ok"]
    for i in ["one", "two"]:
        p.write(
            i,
            data={"kind": "claim", "p": "speed", "value": len(i), "aliases": ["speed"]},
        )
    assert len(p.query(where={"p": "speed"})) == 2
    with pytest.raises(ValueError, match="ambiguous"):
        p.eval("@speed.value")


def test_schema_and_read_only(p):
    assert set(p.schema()) == {
        value.operation.name
        for cls in type(p).__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation")
    }
    assert p.schema()["read"]["parameters"]["depth"]["default"] == 1
    p.write("a", path="a.md", body="`= 1 + 1`")
    file = p.root / "a.md"
    db = p.root / ".factbase/facts.sqlite"
    before = [x.read_bytes() for x in (file, db)]
    assert p.render("a")["body"] == "2" and p.read("a").entity.content.value == "2"
    assert before == [x.read_bytes() for x in (file, db)]


def test_native_okf_ontology_and_independent_facts(p):
    p.write("asset", data={"kind": "type", "required": ["title"]})
    p.write("station", data={"kind": "type", "extends": ["asset"]})
    p.write(
        "observes", data={"kind": "predicate", "domain": "report", "range": "station"}
    )
    p.write(
        "rain",
        data={
            "kind": "predicate",
            "domain": "station",
            "range": "decimal",
            "min": "0",
            "unit": "mm",
        },
    )
    station = p.root / "station.md"
    station.write_text("---\nid: north\ntype: station\ntitle: North\n---\n# North\n")
    report = p.root / "report.md"
    original = (
        (
            "---\nid: daily\ntype: report\ntitle: Daily\nsources:\n  - resource: station.md\nrelations:\n  observes: [north]\nx-lab: {instrument: A01} # keep\n---\n# Daily\n[North](station.md)\n`= @sample.value` vs `= @sample#1.value`\n"
        )
        .replace("\n", "\r\n")
        .encode()
    )
    report.write_bytes(original)
    p.sync()
    assert report.read_bytes() == original
    assert p.query(kind="station")[0]["id"] == "north"
    assert p.read("daily", raw=True).provenance["meta"]["x-lab"] == {
        "instrument": "A01"
    }
    assert p.path("daily", "north", direction="out", relation="observes")["path"] == [
        "daily",
        "north",
    ]
    with pytest.raises(ValueError, match="domain"):
        p.link("north", "daily", "observes")
    with pytest.raises(ValueError, match="missing title"):
        p.write("broken", data={"type": "station"})
    with pytest.raises(ValueError):
        p.write("asset", data={"kind": "type", "extends": ["station"]}, expected=1)
    src = p.root / "log.txt"
    src.write_text("10 and 20")
    source = p.import_text(str(src)).entity.id
    for n, value in enumerate(["10", "20"]):
        binding = {
            "s": "north",
            "p": "rain",
            "q": {"scope": "field"},
            "value": value,
            "unit": "mm",
            "period": "day",
        }
        proof = f"proof{n}"
        p.write(
            proof,
            data={
                "kind": "evidence",
                "source": source,
                "url": src.as_uri(),
                "offset": n * 7,
                "quote": value,
                "binding": binding,
            },
        )
        p.write(
            "sample", data={"kind": "fact", "evidence": [proof], **binding}, expected=n
        )
        if n == 0:
            p.snapshot("first")
    with pytest.raises(ValueError, match="unit mismatch"):
        p.write("wrong", data={**binding, "unit": "kg"})
    assert (
        "20 vs 10" in p.read("daily").entity.content.value
        and "10 vs 10" in p.read("daily", as_of="first").entity.content.value
    )
    assert {e["category"] for e in p.read("daily", expand=True).relations} == {
        "semantic",
        "reference",
        "dependency",
    }
    assert (
        p.trace("sample", direction="in", relation="depends")["nodes"][0]["id"]
        == "daily"
    )
    assert p.path("sample", "north", direction="out")["path"] == ["sample", "north"]
    before = p.history("sample")
    assert p.reindex()["documents"] == 2 and p.sync()["changed"] == []
    assert p.history("sample") == before and p.check()["ok"]
    p.write("daily", body="changed", expected=1)
    p.revert("daily", 1, expected=2)
    assert report.read_bytes() == original
    out = p.root / "published"
    p.okf_export(str(out))
    assert (out / "report.md").read_bytes() == original
    p.okf_import(str(out))
    again = p.root / "again"
    p.okf_export(str(again), bundle="published")
    assert (again / "report.md").read_bytes() == original


def test_header_without_id_and_broken_yaml(p):
    f = p.root / "free.md"
    f.write_text("---\ntype: note\nx-custom: 1 # comment\n---\ncontent")
    (key,) = p.sync()["changed"]
    assert (
        f.read_text().startswith("---\nid:")
        and "x-custom: 1 # comment" in f.read_text()
    )
    assert (
        p.read(key, raw=True).provenance["meta"]["type"] == "note"
        and p.sync()["changed"] == []
    )
    f.write_text("---\nid: [\n---\ncontent")
    with pytest.raises(ValueError):
        p.sync()
    assert len(p.history(key)) == 1
