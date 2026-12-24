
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
    kb.add("weather", "broader", "science")
    kb.add("city", "narrower", "weather")
    kb.put(
        "天气",
        "report",
        {"value": {"station": "杭州北站", "method": "人工记录"}},
        id="forecast",
    )
    kb.put("杭州北站", "station", {}, id="station1")
    kb.add("forecast", "topic", "weather")
    kb.add("forecast", "observed", "station1")
    assert kb.search("杭州北站")["items"][0]["id"] == "station1"
    hit = kb.search("人工记录")["items"][0]
    assert hit["source_kind"] == "entity"
    for name in ["science", "city"]:
        assert (
            kb.read(f"topics/{name}/weather/forecast/station")["ref"] == "@forecast#1"
        )
    with pytest.raises(ValueError, match="cycle"):
        kb.add("science", "broader", "weather")
    kb.add("city", "related", "city")
    assert kb.check()["warnings"]
    kb.add("city", "alias", "weather")
    assert "weather" in [i["id"] for i in kb.resolve("city")]
    assert kb.read("views/table/forecast").name == "table"




def test_triple_uses_stable_ids_when_an_endpoint_is_renamed(kb):
    kb.put("North", "place", {}, id="n")
    kb.put("South", "place", {}, id="s")
    kb.add("n", "connects", "s")
    kb.put("North station", "place", {}, id="n", expected=1)
    assert kb.subjects(predicate="connects", object="s")["items"] == ["n"]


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
    kb.put("Report", "note", {"value": "summary"}, id="r")
    kb.add("art", "derived_from", "work")
    (templates / "output/default.md").write_text("default")
    (templates / "output/work.md").write_text("{{name}} {{content.value}}")
    assert kb.present("art")["text"] == "A draft"
    (templates / "output/article.md").write_text("article")
    assert kb.present("art")["text"] == "article"
    assert kb.present("art", template="work")["text"] == "A draft"
    assert kb.present("r")["text"] == "default"
    assert Factbase(kb.root, safe=True).present("art")["template"] == "builtin"
    (templates / "context/default.md").write_text("{{name}} → {{content.value}}")
    assert kb.present("r", channel="context")["text"] == "Report → summary"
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
    kb.put("transcript", "entity", {"value": "Extract", "path": "study.md"}, id="transcript")
    kb.add("paper1", "has_representation", "transcript")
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
