
import pytest

from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    kb = Factbase(tmp_path)
    kb.init()
    return kb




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
    hit = kb.search("人工记录")["items"][0]
    assert hit["source_kind"] == "entity"
    assert True
    for name in ["science", "city"]:
        assert (
            kb.read(f"topics/{name}/weather/forecast/station")["ref"] == "@forecast#1"
        )
    with pytest.raises(ValueError, match="cycle"):
        kb.relate("cycle", "broader", "science", "weather")
    kb.relate("warning", "related", "city", "city")
    assert kb.check()["warnings"]
    kb.relate("alias1", "alias", "city", "weather")
    assert "weather" in [i["id"] for i in kb.resolve("city")]
    assert kb.read("views/table/forecast").name == "table"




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
    payload = {
        "operation": "put",
        "params": {
            "name": "Work",
            "type": "type",
            "content": {"value": {}},
            "id": "work",
            "expected": 0,
        },
    }
    kb.apply(payload)
    payload = {
        "operation": "put",
        "params": {
            "name": "Article",
            "type": "type",
            "content": {"value": {"extends": ["work"]}},
            "id": "article",
            "expected": 0,
        },
    }
    kb.apply(payload)
    payload = {
        "operation": "put",
        "params": {
            "name": "A",
            "type": "article",
            "content": {"value": "draft"},
            "id": "art",
            "expected": 0,
        },
    }
    assert kb.apply(payload).entity.value == "draft"
    with pytest.raises(ValueError):
        kb.apply(payload)
    rel = {
        "operation": "relate",
        "params": {
            "id": "r",
            "type": "derived_from",
            "source": "art",
            "target": "work",
            "expected": 0,
        },
    }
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
    result = kb.full_text_search("rainfall")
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
        result = kb.full_text_search("rainfall", pattern="**/*.pdf")
        assert not result["items"] and "unavailable" in result["unindexed"][0]["reason"]
