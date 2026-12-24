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


def test_optional_confidence_on_entities(tmp_path):
    project = Factbase(tmp_path)
    project.put("A", "note", {"value": "x"}, id="a", confidence="0.75")
    project.put("B", "note", {"value": "y"}, id="b")
    project.add("a", "supports", "b")
    assert project.read("a").entity.confidence == "0.75"
    with pytest.raises(ValueError, match="confidence"):
        project.put("C", "note", {"value": "z"}, id="c", confidence="1.1")


def test_revision_lifecycle(p):
    first = p.put("A", "entity", {"value": "original", "path": "papers/a.md"}, id="paper", expected=0)
    assert p.update("paper", 1, {"body": "original"}) == first
    p.snapshot("initial")
    p.update("paper", 1, {"body": "edited"})
    assert p.read("paper", as_of=first.context["at"]).entity.content.value == "original"
    assert p.read("paper", as_of="initial").entity.content.value == "original"
    assert p.read("paper", rev=1).entity.content.value == "original"
    assert p.read("paper").entity.rev == 2 and p.diff("paper", 1, 2)
    p.delete("paper", expected=2)
    assert not (p.root / "papers/a.md").exists()
    with pytest.raises(ValueError):
        p.read("paper")
    assert p.log("paper")[-1]["deleted"]
    assert p.restore("paper", expected=3).entity.content.value == "edited"
    p.restore("paper", 1, expected=4)
    assert (p.root / "papers/a.md").read_text().endswith("original")
    assert [r["actor"] for r in p.log("paper")] == ["tester"] * 5
    with sqlite3.connect(p.root / ".factbase/facts.sqlite") as db:
        for sql in ["delete from revisions", "update revisions set at=0"]:
            with pytest.raises(sqlite3.IntegrityError):
                db.execute(sql)




def test_conflict_and_rollback(p, monkeypatch):
    p.put("a", "entity", {"value": "one", "path": "a.md"}, id="a")
    a = p.root / "a.md"
    original = a.read_bytes()
    a.write_text("external")
    with pytest.raises(ValueError):
        p.update("a", 1, {"body": "overwrite"})
    assert a.read_text() == "external"
    a.write_bytes(original)
    real = store.replace

    def fail(path, before, after):
        if path.name == "b.md":
            raise OSError("disk full")
        return real(path, before, after)

    monkeypatch.setattr(store, "replace", fail)
    with pytest.raises(OSError):
        p.update("a", 1, {"path": "b.md"})
    assert a.read_bytes() == original and len(p.log("a")) == 1
    assert not (p.root / ".factbase/pending.json").exists()
    with pytest.raises(ValueError):
        p.put("b", "entity", {"value": "unsafe", "path": "../b.md"}, id="b")

    def attempt(body):
        try:
            return p.update("a", 1, {"body": body}).entity.rev
        except ValueError:
            return 0

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, ["two", "three"])) == [0, 2]
    assert p.check()["ok"]


def test_graph(p):
    for key in "abc":
        p.put(key, "person", {"value": {}}, id=key)
    p.add("a", "member", "b")
    p.add("a", "member", "c")
    p.add("c", "knows", "a")
    p.snapshot("before")
    assert p.check()["ok"] and p.trace("a", limit=1)["truncated"]
    assert p.trace("a", budget=0)["truncated"]
    assert p.path("b", "c")["path"] == ["b", "a", "c"]
    assert not p.path("b", "a", direction="out")["path"]
    assert (
        len(p.trace("a", direction="out", relation="member", kind="person")["nodes"])
        == 2
    )
    p.remove(subject="a", predicate="member", object="b")
    assert not p.path("a", "b")["path"]
    assert not p.path("a", "b", as_of="before")["path"]
    p.put("doc", "entity", {"value": "[a](fb:a)", "path": "notes/doc.md"}, id="doc")
    p.put("ref", "entity", {"value": "[doc](notes/doc.md)", "path": "ref.md"}, id="ref")
    assert p.path("ref", "a", relation="link")["path"] == ["ref", "doc", "a"]
    assert len(p.query(kind="person")) == 3
    assert p.search("FB:A")["total"] == 0
    assert p.full_text_search("FB:A")["items"][0]["source_kind"] == "document_chunk"


def test_search_fuzzy_is_explicit(p):
    p.put("doc", "entity", {"value": "The observability report", "path": "notes/doc.md"}, id="doc")
    assert p.search("observabilty")["total"] == 0
    assert p.full_text_search("observabilty", fuzzy=True)["total"] == 1


def test_search_returns_compact_entity_summary(p):
    p.put("compact", "note", {"value": "long body", "value_type": "text"}, id="compact")
    item = p.search("compact")["items"][0]
    assert item["name"] == "compact"
    assert "summary" not in item
    assert "body" not in item


def test_search_filters_sorts_and_paginates(p):
    p.put("zeta", "entity", {"value": "shared term", "path": "notes/zeta.md"}, id="zeta")
    p.put("alpha", "entity", {"value": "shared term", "path": "notes/alpha.md"}, id="alpha")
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
    p.put("price", "entity", {"value": {"value": "0.10", "aliases": ["net"], "period": "Q1", "unit": "USD"}}, id="price")
    body = "```fel\ntotal = @net.value + @price#1.value\n```\n`= format(total, 2)`\n```python\n`= open(1)`\n```\n    \n    `= bad`\n"
    p.put("note", "entity", {"value": body, "path": "note.md"}, id="note")
    p.snapshot("close")
    p.put("price", "entity", {"value": {"value": "0.20", "aliases": ["net"], "period": "Q1", "unit": "USD"}}, id="price", expected=1)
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
        p.put("other", "entity", {"value": p.read("price").entity.content.value | change}, id="other", expected=rev)
        with pytest.raises(ValueError):
            p.eval("@price.value + @other.value")
    with pytest.raises(ValueError, match="ambiguous"):
        p.eval("@net.value")
    p.update("note", 1, {"body": "```fel\na=b\nb=a\n```"})
    with pytest.raises(ValueError, match="cycle"):
        p.render("note")
    assert not p.check()["ok"]


def test_markdown_formula_diagnostics_are_per_formula(p):
    p.put("doc", "entity", {"value": "`= @missing.value` and `= 1 / 0`", "path": "doc.md"}, id="doc")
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






def test_failed_commit_and_interrupted_write(p, monkeypatch):
    p.put("a", "entity", {"value": "old", "path": "a.md"}, id="a")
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
            p.update("a", 1, {"body": "new"})
    assert file.read_text() == old and len(p.log("a")) == 1
    pending = p.root / ".factbase/pending.json"
    pending.write_text(store.dump(["aborted", {"a.md": [old, "uncommitted"]}]))
    file.write_text("uncommitted")
    p.put("b", "entity", {"value": {"value": 1}}, id="b")
    assert file.read_text() == old and not pending.exists() and p.check()["ok"]


def test_dimensions_pins_and_sources(p):
    p.put("a", "entity", {"value": {"value": "0", "dimensions": {"region": "north"}}}, id="a")
    p.put("b", "entity", {"value": {"value": "0", "dimensions": {"region": "west"}}}, id="b")
    with pytest.raises(ValueError, match="dimensions"):
        p.eval("@a.value + @b.value")
    p.add("a", "prior", "b")
    p.put("b", "entity", {"value": {"value": "3"}}, id="b", expected=1)
    assert p.read("a", expand=True).entities[0].content.value["value"] == "3"
    p.remove(subject="a", predicate="prior", object="b")
    p.snapshot("dated")
    p.delete("b", expected=2)
    assert p.eval("@b#1.value")["value"] == "0"
    with pytest.raises(ValueError):
        p.eval("@b#3.value", as_of="dated")
    assert p.check()["ok"]
    for i in ["one", "two"]:
        p.put(i, "claim", {"value": {"p": "speed", "value": len(i), "aliases": ["speed"]}}, id=i)
    assert len(p.query(where={"p": "speed"})) == 2
    with pytest.raises(ValueError, match="ambiguous"):
        p.eval("@speed.value")


def test_schema_and_read_only(p):
    assert set(p.schema()) == {
        value.operation.name
        for cls in type(p).__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation") and value.operation.public
    }
    assert p.schema()["read"]["parameters"]["depth"]["default"] == 1
    p.put("a", "entity", {"value": "`= 1 + 1`", "path": "a.md"}, id="a")
    file = p.root / "a.md"
    db = p.root / ".factbase/facts.sqlite"
    before = [x.read_bytes() for x in (file, db)]
    assert p.render("a")["body"] == "2" and p.read("a").entity.content.value == "2"
    assert before == [x.read_bytes() for x in (file, db)]




