import sqlite3

import pytest

from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    kb = Factbase(tmp_path)
    kb.init()
    return kb


def test_file_loop(kb):
    kb.write("a", path="a.md", body="开头\n降雨量 15\n结尾")
    kb.write("b", path="notes/b.md", body="降雨量 16\n降雨量 17")
    assert kb.glob("**/*.md")["total"] == 2
    assert kb.glob("*.md")["total"] == 1
    assert kb.ls("files")["total"] == 2
    assert kb.tree("files", depth=2)["total"] == 3
    assert kb.tree(depth=0)["items"] == []
    assert kb.search("降雨")["total"] == 2
    assert kb.search("降雨量")["index"] == kb.reindex()["index"]
    assert kb.grep("降.*")["total"] == 0
    result = kb.grep("降.*", regex=True, pattern="*.md", context=1)
    hit = result["items"][0]
    assert hit["before"] == ["开头"] and hit["after"] == ["结尾"]
    assert kb.read(hit["ref"], field=hit["field"], line=hit["line"], count=1)[
        "items"
    ] == ["降雨量 15"]
    assert kb.grep("降", limit=1)["next_offset"] == 1
    assert kb.grep("降", offset=1)["total"] == 3
    with pytest.raises(ValueError):
        kb.grep("a" * 257, regex=True)
    with pytest.raises(ValueError):
        kb.edit("b", "降雨量", "雨", 1)
    with pytest.raises(ValueError):
        kb.edit("a", "不存在", "雨", 1)
    kb.snapshot("initial")
    assert kb.edit("files/a.md", "15", "99", 1).entity.rev == 2
    with pytest.raises(ValueError):
        kb.write("@a#1", body="oops", expected=2)
    assert kb.read("a.md", line=2, count=1)["items"] == ["降雨量 99"]
    assert kb.search("量 15")["total"] == 0
    assert kb.search("量 15", as_of="initial")["total"] == 1
    kb.delete("a", expected=2)
    assert kb.search("量 99")["total"] == 0
    assert kb.read("@a#1", line=2, count=1)["items"] == ["降雨量 15"]
    assert kb.reindex() == kb.reindex()
    with sqlite3.connect(kb.root / ".factbase/facts.sqlite") as db:
        if db.execute(
            "select 1 from sqlite_master where name='catalog_fts'"
        ).fetchone():
            assert not db.execute(
                "select key from catalog_fts where key='a'"
            ).fetchall()
            db.execute("drop table catalog_fts")
    assert kb.search("量 16")["index"] == "scan"
    kb.reindex()
    path = kb.root / "notes/b.md"
    path.write_text(path.read_text().replace("量 16", "量 98"))
    kb.sync()
    assert kb.search("量 16")["total"] == 0 and kb.search("量 98")["total"] == 1


def test_topics_and_structured_search(kb):
    for name in ["science", "weather", "city"]:
        kb.put(name, "topic", {}, id=name)
    kb.relate("upper", "broader", "weather", "science")
    kb.relate("alternate", "narrower", "city", "weather")
    kb.put(
        "天气",
        "report",
        {"value": {"station": "杭州北站"}},
        id="forecast",
        relations={"topic": "weather"},
    )
    kb.put("杭州北站", "station", {}, id="station1")
    kb.relate(
        "auth",
        "observed",
        "forecast",
        "station1",
        content={"value": {"method": "人工记录"}},
    )
    assert kb.search("杭州北站")["items"][0]["id"] == "station1"
    assert (
        kb.find(
            kind="report",
            where={"station": "杭州北站"},
            relation="observed",
            target="station1",
        )["total"]
        == 1
    )
    assert kb.find(kind="report", where={"station": "杭州南站"})["total"] == 0
    hit = kb.search("人工记录")["items"][0]
    assert kb.read(hit["ref"], field=hit["field"])["items"] == ["人工记录"]
    assert (
        kb.edit(hit["ref"], "人工", "自动", 1, field="method").entity.value["method"]
        == "自动记录"
    )
    for name in ["science", "city"]:
        assert (
            kb.read(f"topics/{name}/weather/forecast/station")["ref"] == "@forecast#1"
        )
    with pytest.raises(ValueError, match="cycle"):
        kb.relate("cycle", "broader", "science", "weather")
    assert kb.find(relation="broader")["total"] == 1
    kb.relate("warning", "related", "city", "city")
    assert kb.check()["warnings"]
    kb.relate("alias1", "alias", "city", "weather")
    assert "weather" in [i["id"] for i in kb.resolve("city")]
    assert kb.read("views/table/forecast").name == "table"


def test_citations(kb):
    file = kb.root / "report.txt"
    file.write_text("hearing")
    assert (
        kb.import_text(str(file), capture=True).entity.id
        != kb.import_text(str(file), capture=True).entity.id
    )
    kb.put("Court", "tribunal", {}, id="court")
    kb.put("Case", "case", {}, id="case1")
    kb.relate(
        "decision", "decided", "court", "case1", content={"value": "order granted"}
    )
    loc = {"quote": "granted", "offset": 6, "line": 1}
    one = kb.cite("@decision#1", locator=loc, metadata={"collector": "Lee"}).entity
    two = kb.cite("@decision#1", locator=loc).entity
    assert one.id != two.id
    with pytest.raises(ValueError):
        kb.cite("@decision#1", locator={**loc, "line": 2})
    with pytest.raises(ValueError):
        kb.cite("file:///secret")
    web = kb.cite("https://example.org/opinion", locator={"page": 2}).entity
    kb.put(
        "Summary", "note", {"value": "granted"}, id="note1", evidence=[one.id, web.id]
    )
    kb.relate(
        "decision",
        "decided",
        "court",
        "case1",
        content={"value": "amended"},
        expected=1,
    )
    citations = kb.read("note1", trace=True).provenance["citations"]
    assert citations[0]["verified"] and citations[0]["source_rev"] == 1
    assert not citations[1]["verified"]
    assert kb.read("entities/note1/@" + one.id).entity.id == one.id
    assert kb.check()["ok"]


def test_relation_name_and_version(kb):
    kb.put("North", "place", {}, id="n")
    kb.put("South", "place", {}, id="s")
    relation = kb.relate("route", "connects", "n", "s", name="南北通道").entity
    assert kb.save(relation).entity.name == "南北通道"
    assert kb.search("南北通道")["items"][0]["ref"] == "@route#1"


def test_templates(kb):
    templates = kb.root / ".factbase/templates"
    for channel in ("output", "context"):
        (templates / channel).mkdir(parents=True, exist_ok=True)
    payload = {"operation": "put", "params": {"name": "Work", "type": "type", "content": {"value": {}}, "id": "work", "expected": 0}}
    kb.apply(payload)
    payload = {"operation": "put", "params": {"name": "Article", "type": "type", "content": {"value": {"extends": ["work"]}}, "id": "article", "expected": 0}}
    kb.apply(payload)
    payload = {"operation": "put", "params": {"name": "A", "type": "article", "content": {"value": "draft"}, "id": "art", "expected": 0}}
    assert kb.apply(payload).entity.value == "draft"
    with pytest.raises(ValueError):
        kb.apply(payload)
    rel = {"operation": "relate", "params": {"id": "r", "type": "derived_from", "source": "art", "target": "work", "expected": 0}}
    kb.apply(rel)
    (templates / "output/default.md").write_text("default")
    (templates / "output/work.md").write_text("{{name}} {{content.value}}")
    assert kb.present("art")["text"] == "A draft"
    (templates / "output/article.md").write_text("article")
    assert kb.present("art")["text"] == "article"
    assert kb.present("art", template="work")["text"] == "A draft"
    assert kb.present("r")["text"] == "default"
    assert Factbase(kb.root, safe=True).present("art")["template"] == "builtin"
    (templates / "context/default.md").write_text("{{source.id}} → {{target.id}}")
    assert kb.present("r", channel="context")["text"] == "art → work"
    (templates / "output/unsafe.md").write_text("{{name.__class__}}")
    with pytest.raises(ValueError):
        kb.present("art", template="unsafe")
    with pytest.raises(ValueError):
        kb.present("art", template="../x")
    with pytest.raises(ValueError):
        kb.apply({"operation": "delete", "params": {"expected": 0}})


def test_investment_research_details_remain_visible_in_generic_views(kb):
    kb.put(
        "Anthropic investment conclusion",
        "investment_conclusion",
        {
            "value": {
                "conclusion": {"status": "uncertain", "text": "Monitor"},
                "business_model": {"status": "supported", "evidence": ["source-1"]},
                "competitive_advantage": {"status": "uncertain"},
                "market": {"status": "supported"},
                "capital_compute": {"status": "supported"},
                "governance_safety_regulation": {"status": "supported"},
                "risks": {"status": "supported"},
                "valuation_clues": {"status": "unavailable"},
                "private_company_disclosures": {"status": "not_applicable"},
            }
        },
        id="anthropic-conclusion",
    )

    result = kb.read("anthropic-conclusion")
    row = result.to_dict()["entity"]
    assert row["content"]["value"]["valuation_clues"]["status"] == "unavailable"
    table = kb.present("anthropic-conclusion", view="table")["text"]
    assert "unavailable" in table and "not_applicable" in table


def test_resource_history(kb):
    pdf = pytest.importorskip("pymupdf")
    path = kb.root / "study.pdf"
    with pdf.open() as doc:
        doc.new_page().insert_text((20, 30), "Measured rainfall")
        doc.new_page()
        doc.save(path)
    kb.put("Study", "paper", {"path": "study.pdf", "format": "pdf"}, id="paper1")
    kb.write("transcript", path="study.md", body="Extract")
    kb.relate("rep", "has_representation", "paper1", "transcript")
    kb.snapshot("original")
    result = kb.search("rainfall")
    hit = result["items"][0]
    assert "no text layer" in result["unindexed"][0]["reason"]
    kb.cite(hit["ref"], locator={"page": 1, "quote": "rainfall", "offset": 9})
    with pytest.raises(ValueError):
        kb.cite(hit["ref"], locator={"page": 3})
    assert kb.read(hit["ref"], page=hit["page"], line=hit["line"])["items"] == [
        "Measured rainfall"
    ]
    path.unlink()
    for snapshot in [None, "original"]:
        result = kb.search("rainfall", pattern="**/*.pdf", as_of=snapshot)
        assert not result["items"] and "unavailable" in result["unindexed"][0]["reason"]
