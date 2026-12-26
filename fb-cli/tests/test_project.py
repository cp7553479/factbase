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
    project.write({"value": "x"}, id="a", name="A", type="note", confidence="0.75")
    project.write({"value": "y"}, id="b", name="B", type="note")
    project.add("a", "supports", "b")
    assert project.read("a").entity.confidence == "0.75"
    with pytest.raises(ValueError, match="confidence"):
        project.write({"value": "z"}, id="c", name="C", type="note", confidence="1.1")
        project.write({"value": "z"}, id="c", name="C", type="note", confidence="maybe")


def test_revision_lifecycle(p):
    first = p.write({"value": "original", "path": "papers/a.md"}, id="paper", name="A", type="entity")
    assert p.write({"value": "original"}, id="paper", expected=1) == first
    p.snapshot("initial")
    p.write({"value": "edited"}, id="paper", expected=1)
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
    p.write({"value": "one", "path": "a.md"}, id="a", name="a", type="entity")
    a = p.root / "a.md"
    original = a.read_bytes()
    a.write_text("external")
    with pytest.raises(ValueError):
        p.write({"value": "overwrite"}, id="a", expected=1)
    assert a.read_text() == "external"
    a.write_bytes(original)
    real = store.replace

    def fail(path, before, after):
        if path.name == "b.md":
            raise OSError("disk full")
        return real(path, before, after)

    monkeypatch.setattr(store, "replace", fail)
    with pytest.raises(OSError):
        p.write({"value": "[[crite:a]]", "path": "b.md"}, id="a", expected=1)
    assert a.read_bytes() == original and len(p.log("a")) == 1
    assert not (p.root / ".factbase/pending.json").exists()
    with pytest.raises(ValueError):
        p.write({"value": "unsafe", "path": "../b.md"}, id="b", name="b", type="entity")

    def attempt(body):
        try:
            return p.write({"value": body}, id="a", expected=1).entity.rev
        except ValueError:
            return 0

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt, ["two", "three"])) == [0, 2]
    assert not p.references("a")["items"]
    assert p.check()["ok"]


def test_graph(p):
    for key in "abc":
        p.write({"value": {}}, id=key, name=key, type="person")
    p.add("a", "member", "b")
    p.add("a", "member", "c")
    p.add("c", "knows", "a")
    p.snapshot("before")
    assert p.check()["ok"] and p.trace("a", limit=1)["truncated"]
    assert p.trace("a", budget=0)["truncated"]
    assert p.path("b", "c")["path"] == ["b", "a", "c"]
    assert not p.path("b", "a", direction="out")["path"]
    assert len(p.trace("a", direction="out", relation="member", kind="person")["nodes"]) == 2
    p.remove(subject="a", predicate="member", object="b")
    assert not p.path("a", "b")["path"]
    assert not p.path("a", "b", as_of="before")["path"]
    p.write({"value": "[a](fb:a)", "path": "notes/doc.md"}, id="doc", name="doc", type="entity")
    p.write({"value": "[doc](notes/doc.md)", "path": "ref.md"}, id="ref", name="ref", type="entity")
    assert p.path("ref", "a", relation="link")["path"] == ["ref", "doc", "a"]
    assert p.find(type="person")["total"] == 3
    assert p.find("FB:A")["items"][0]["field"] == "body"
    assert p.find("FB:A", field="body")["items"][0]["snippet"] == "[a](fb:a)"


def test_literal_document_matches(p):
    p.write({"value": "The observability report", "path": "notes/doc.md"}, id="doc", name="doc", type="entity")
    assert p.find("observabilty")["total"] == 0


def test_find_excludes_text_content(p):
    p.write({"value": "long body", "value_type": "text"}, id="compact", name="compact", type="note")
    item = p.find("compact")["items"][0]
    assert item["name"] == "compact"
    assert "summary" not in item
    assert "body" not in item


def test_full_text_filters_sorts_and_paginates(p):
    p.write({"value": "shared term", "path": "notes/zeta.md"}, id="zeta", name="zeta", type="entity")
    p.write({"value": "shared term", "path": "notes/alpha.md"}, id="alpha", name="alpha", type="entity")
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
    project.write({}, id="vector", name="vector", type="note")
    result = project.find("query", field="name", limit=1)
    assert result["items"][0]["source_kind"] == "entity"
    assert result["items"][0]["score"] == 1.0
    with pytest.raises(ValueError, match="invalid source_kind"):
        project.find("query", source_kind="semantic")


def test_type_constraints_survive_data_replacement_and_pin_inheritance(p):
    p.write({"value": {"fields": {"total": {"type": "decimal", "required": True}}}}, id="invoice", name="Invoice", type="type")
    p.write({"value": {"extends": ["invoice"]}}, id="receipt", name="Receipt", type="type")
    p.write({"value": {"total": "3.50"}}, id="sale", name="Sale", type="receipt")
    with pytest.raises(ValueError, match="missing total"):
        p.write({"value": {}}, id="sale", expected=1)
    p.write({"value": {"required": ["issuer"]}}, id="invoice", name="Invoice", type="type", expected=1)
    p.write({"value": {"extends": ["invoice"]}}, id="receipt", name="Receipt", type="type", expected=1)
    p.write({"value": {"issuer": "company"}}, id="sale", expected=1)
    assert p.read("@sale#1", view="types").rows[1]["fields"]["total"]["type"] == "decimal"
    assert p.read("sale", view="types").rows[1]["required"] == ["issuer"]
    assert p.find(type="receipt", where={"issuer": "company"})["total"] == 1


def test_failed_commit_and_interrupted_write(p, monkeypatch):
    p.write({"value": "old", "path": "a.md"}, id="a", name="a", type="entity")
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
            p.write({"value": "new"}, id="a", expected=1)
    assert file.read_text() == old and len(p.log("a")) == 1
    pending = p.root / ".factbase/pending.json"
    pending.write_text(store.dump(["aborted", {"a.md": [old, "uncommitted"]}]))
    file.write_text("uncommitted")
    p.write({"value": {"value": 1}}, id="b", name="b", type="entity")
    assert file.read_text() == old and not pending.exists() and p.check()["ok"]


def test_dimensions_and_revision_pins(p):
    p.write({"value": {"value": "0", "dimensions": {"region": "north"}}}, id="a", name="a", type="entity")
    p.write({"value": {"value": "0", "dimensions": {"region": "west"}}}, id="b", name="b", type="entity")
    p.add("a", "prior", "b")
    p.write({"value": {"value": "3"}}, id="b", expected=1)
    assert [(node["id"], node["rev"]) for node in p.trace("a", direction="out", depth=1)["nodes"]] == [("b", 2)]
    assert p.read("b").entity.value == {"value": "3"}
    p.remove(subject="a", predicate="prior", object="b")
    p.snapshot("dated")
    p.delete("b", expected=2)
    assert p.read("@b#1").entity.value["value"] == "0"
    with pytest.raises(ValueError):
        p.read("@b#3", as_of="dated")
    assert p.check()["ok"]
    for i in ["one", "two"]:
        p.write({"value": {"p": "speed", "value": len(i), "aliases": ["speed"]}}, id=i, name=i, type="claim")
    assert p.find(where={"p": "speed"})["total"] == 2
    assert len(p.resolve("speed")) == 2


def test_schema_and_read_only(p):
    assert set(p.schema()["operations"]) == {
        value.operation.name
        for cls in type(p).__mro__
        for value in vars(cls).values()
        if hasattr(value, "operation") and value.operation.public
    }
    assert p.schema()["operations"]["triples"]["parameters"]["offset"]["default"] == 0
    p.write({"value": "`= 1 + 1`", "path": "a.md"}, id="a", name="a", type="entity")
    file = p.root / "a.md"
    db = p.root / ".factbase/facts.sqlite"
    before = [x.read_bytes() for x in (file, db)]
    assert p.read("a").entity.content.value == "`= 1 + 1`"
    assert before == [x.read_bytes() for x in (file, db)]


def test_cites_follow_visible_revisions(p):
    p.write({}, id="revenue", name="营业收入", type="entity")
    source = p.root / "a.md"
    source.write_text("[[crite:revenue]] [[crite:revenue]] [[crite:cost]]")
    p.register("a.md")
    revenue = {"id": "revenue", "name": "营业收入", "rev": 1}
    assert p.cite("a", limit=1) == {"items": [revenue], "next_offset": 1}
    missing = {"id": "cost", "name": None, "rev": None}
    assert p.cite("a", offset=1) == {"items": [missing], "next_offset": None}
    p.write({}, id="cost", name="成本", type="entity")
    p.write({}, id="revenue", name="收入", expected=1)
    assert p.cite("a")["items"] == [
        {"id": "revenue", "name": "收入", "rev": 2},
        {"id": "cost", "name": "成本", "rev": 1},
    ]
    source.write_text("[[crite:cost]]")
    p.register("a.md")
    kb = Factbase(p.root)
    assert not kb.cite("revenue", direction="in")["items"]
    assert kb.cite("revenue", direction="in", rev=2)["items"] == [{"id": "a", "name": "a", "rev": 1}]
    assert kb.cite("a", rev=1)["items"] == [revenue, missing]
    assert kb.cite("cost", direction="in")["items"] == [{"id": "a", "name": "a", "rev": 2}]
    kb.delete("cost", expected=1)
    assert kb.cite("a")["items"] == [missing]


def test_cites_are_separate_from_links_and_triples(p):
    for key in "bc":
        p.write({"path": key + ".md", "value": key}, id=key, name=key, type="entity")
    (p.root / "a.md").write_text(
        "---\nresource: fb:c\ndescription: '[[crite:c]]'\n---\n"
        "[[crite:b]] [C](fb:c) [C](c.md) [see [[crite:c]]](c.md) ![[[crite:c]]](c.md) "
        "\\[[crite:c]] `[[crite:c]]` [[cite:c]]\n```\n[[crite:c]]\n```"
    )
    p.register("a.md")
    p.add("a", "link", "c")
    assert p.cite("a")["items"] == [{"id": "b", "name": "b", "rev": 1}]
    assert not p.cite("c", direction="in")["items"]
    assert not p.path("a", "b")["path"]
    assert sorted((edge["category"], edge["object"]) for edge in p.trace("a", relation="link", direction="out", depth=1)["edges"]) == [
        ("reference", "c"),
        ("semantic", "c"),
    ]


def test_cites_follow_table_cells(p):
    p.write({}, id="t", name="Target", type="entity")
    source = p.root / "report.md"
    header = "| Symbol | Metric |\n|---|---|\n"
    source.write_text(header + "| ` | [[crite:t]] |\n| ` | same |")
    p.register("report.md")
    assert p.cite("t", direction="in")["items"][0]["id"] == "report"
    source.write_text(header + "| a | b | [[crite:t]] |")
    p.register("report.md")
    assert not p.cite("report")["items"]
    assert p.cite("report", rev=1)["items"][0]["id"] == "t"
