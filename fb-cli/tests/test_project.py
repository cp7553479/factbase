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
    for relative in ("templates/output", "templates/context"):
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
        p.update("a", 1, {"path": "b.md", "body": "[[crite:a]]"})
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
    assert not p.references("a")["items"]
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
    assert p.find(type="person")["total"] == 3
    assert p.find("FB:A")["items"][0]["field"] == "body"
    assert p.find("FB:A", field="body")["items"][0]["snippet"] == "[a](fb:a)"


def test_literal_document_matches(p):
    p.put("doc", "entity", {"value": "The observability report", "path": "notes/doc.md"}, id="doc")
    assert p.find("observabilty")["total"] == 0


def test_find_excludes_text_content(p):
    p.put("compact", "note", {"value": "long body", "value_type": "text"}, id="compact")
    item = p.find("compact")["items"][0]
    assert item["name"] == "compact"
    assert "summary" not in item
    assert "body" not in item


def test_full_text_filters_sorts_and_paginates(p):
    p.put("zeta", "entity", {"value": "shared term", "path": "notes/zeta.md"}, id="zeta")
    p.put("alpha", "entity", {"value": "shared term", "path": "notes/alpha.md"}, id="alpha")
    result = p.find("shared", field="body", limit=1, path="notes/alpha.md")
    assert result["total"] == 1
    assert result["items"][0]["id"] == "alpha"
    assert result["next_offset"] is None


def test_find_semantic_uses_registered_nodes(tmp_path):
    class Provider:
        model = "test"
        version = "1"

        def embed(self, texts):
            return [[1.0, 0.0] for _ in texts]

    project = Factbase(tmp_path, embedding_provider=Provider())
    project.put("vector", "note", {}, id="vector")
    result = project.find("query", field="name", limit=1)
    assert result["items"][0]["source_kind"] == "entity"
    assert result["items"][0]["score"] == 1.0
    with pytest.raises(ValueError, match="invalid source_kind"):
        project.find("query", source_kind="semantic")


def test_type_constraints_survive_data_replacement_and_pin_inheritance(p):
    p.put("Invoice", "type", {"value": {"fields": {"total": {"type": "decimal", "required": True}}}}, id="invoice")
    p.put("Receipt", "type", {"value": {"extends": ["invoice"]}}, id="receipt")
    p.put("Sale", "receipt", {"value": {"total": "3.50"}}, id="sale")
    with pytest.raises(ValueError, match="missing total"):
        p.update("sale", 1, {"data": {}})
    p.put("Invoice", "type", {"value": {"required": ["issuer"]}}, id="invoice", expected=1)
    p.put("Receipt", "type", {"value": {"extends": ["invoice"]}}, id="receipt", expected=1)
    p.update("sale", 1, {"data": {"issuer": "company"}})
    assert p.read("@sale#1", view="types").rows[1]["fields"]["total"]["type"] == "decimal"
    assert p.read("sale", view="types").rows[1]["required"] == ["issuer"]
    assert p.find(type="receipt", where={"issuer": "company"})["total"] == 1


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
    p.add("a", "prior", "b")
    p.put("b", "entity", {"value": {"value": "3"}}, id="b", expected=1)
    assert p.read("a", expand=True).entities[0].content.value["value"] == "3"
    p.remove(subject="a", predicate="prior", object="b")
    p.snapshot("dated")
    p.delete("b", expected=2)
    assert p.read("@b#1").entity.value["value"] == "0"
    with pytest.raises(ValueError):
        p.read("@b#3", as_of="dated")
    assert p.check()["ok"]
    for i in ["one", "two"]:
        p.put(i, "claim", {"value": {"p": "speed", "value": len(i), "aliases": ["speed"]}}, id=i)
    assert p.find(where={"p": "speed"})["total"] == 2
    assert len(p.resolve("speed")) == 2


def test_schema_and_read_only(p):
    assert set(p.schema()) == {
        value.operation.name
        for cls in type(p).__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation") and value.operation.public
    }
    assert p.schema()["read"]["parameters"]["offset"]["default"] == 0
    p.put("a", "entity", {"value": "`= 1 + 1`", "path": "a.md"}, id="a")
    file = p.root / "a.md"
    db = p.root / ".factbase/facts.sqlite"
    before = [x.read_bytes() for x in (file, db)]
    assert p.read("a").entity.content.value == "`= 1 + 1`"
    assert before == [x.read_bytes() for x in (file, db)]


def test_body_references_follow_visible_revisions(p):
    p.put("营业收入", "entity", {}, id="revenue")
    source = p.root / "a.md"
    source.write_text("[[crite:revenue]] [[crite:revenue]] [[crite:cost]]")
    p.register("a.md")
    revenue = {"id": "revenue", "name": "营业收入", "rev": 1}
    assert p.references("a", limit=1) == {"items": [revenue], "next_offset": 1}
    missing = {"id": "cost", "name": None, "rev": None}
    assert p.references("a", offset=1) == {"items": [missing], "next_offset": None}
    p.put("成本", "entity", {}, id="cost")
    p.update("revenue", 1, {"data": {"title": "收入"}})
    assert p.references("a")["items"] == [
        {"id": "revenue", "name": "收入", "rev": 2},
        {"id": "cost", "name": "成本", "rev": 1},
    ]
    source.write_text("[[crite:cost]]")
    p.register("a.md")
    kb = Factbase(p.root)
    assert not kb.references("revenue", direction="in")["items"]
    assert kb.references("revenue", direction="in", rev=2)["items"] == [{"id": "a", "name": "a", "rev": 1}]
    assert kb.references("a", rev=1)["items"] == [revenue, missing]
    assert kb.references("cost", direction="in")["items"] == [{"id": "a", "name": "a", "rev": 2}]
    kb.delete("cost", expected=1)
    assert kb.references("a")["items"] == [missing]


def test_body_references_are_separate_from_links_and_triples(p):
    for key in "bc":
        p.put(key, "entity", {"path": key + ".md", "value": key}, id=key)
    (p.root / "a.md").write_text(
        "---\nresource: fb:c\ndescription: '[[crite:c]]'\n---\n"
        "[[crite:b]] [C](fb:c) [C](c.md) [see [[crite:c]]](c.md) ![[[crite:c]]](c.md) "
        "\\[[crite:c]] `[[crite:c]]` [[cite:c]]\n```\n[[crite:c]]\n```"
    )
    p.register("a.md")
    p.add("a", "link", "c")
    assert p.references("a")["items"] == [{"id": "b", "name": "b", "rev": 1}]
    assert not p.references("c", direction="in")["items"]
    assert not p.path("a", "b")["path"]
    assert [(edge["category"], edge["object"]) for edge in p.read("a", relation="link").relations] == [
        ("semantic", "c"), ("reference", "c"),
    ]


def test_references_follow_table_cells(p):
    p.put("Target", "entity", {}, id="t")
    source = p.root / "report.md"
    header = "| Symbol | Metric |\n|---|---|\n"
    source.write_text(header + "| ` | [[crite:t]] |\n| ` | same |")
    p.register("report.md")
    assert p.references("t", direction="in")["items"][0]["id"] == "report"
    source.write_text(header + "| a | b | [[crite:t]] |")
    p.register("report.md")
    assert not p.references("report")["items"]
    assert p.references("report", rev=1)["items"][0]["id"] == "t"
