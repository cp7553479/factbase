import pytest
from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    kb = Factbase(tmp_path)
    kb.init()
    return kb


def test_topics_and_structured_search(kb):
    for name in ["science", "weather", "city"]:
        kb.write({}, id=name, name=name, type="topic")
    kb.add("weather", "broader", "science")
    kb.add("city", "narrower", "weather")
    kb.write({"value": {"station": "杭州北站", "method": "人工记录"}}, id="forecast", name="天气", type="report")
    kb.write({}, id="station1", name="杭州北站", type="station")
    kb.add("forecast", "topic", "weather")
    kb.add("forecast", "observed", "station1")
    assert kb.find("杭州北站")["items"][0]["id"] == "station1"
    hit = kb.find("人工记录")["items"][0]
    assert hit["source_kind"] == "entity"
    for name in ["science", "city"]:
        assert kb.read(f"topics/{name}/weather/forecast/station")["ref"] == "@forecast#1"
    with pytest.raises(ValueError, match="cycle"):
        kb.add("science", "broader", "weather")
    kb.add("city", "related", "city")
    assert kb.check()["warnings"]
    kb.add("city", "alias", "weather")
    assert "weather" in [i["id"] for i in kb.resolve("city")]
    assert kb.read("views/table/forecast").name == "table"


def test_triple_uses_stable_ids_when_an_endpoint_is_renamed(kb):
    kb.write({}, id="n", name="North", type="place")
    kb.write({}, id="s", name="South", type="place")
    kb.add("n", "connects", "s")
    kb.write({}, id="n", name="North station", type="place", expected=1)
    assert kb.triples(predicate="connects", object="s", distinct="subject")["items"] == ["n"]


def test_templates(kb):
    templates = kb.root / ".factbase/templates"
    for channel in ("output", "context"):
        (templates / channel).mkdir(parents=True, exist_ok=True)
    kb.write({}, id="work", name="Work", type="type")
    kb.write({"value": {"extends": ["work"]}}, id="article", name="Article", type="type")
    kb.write({"value": "draft"}, id="art", name="A", type="article")
    kb.write({"value": "summary"}, id="r", name="Report", type="note")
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


def test_investment_research_details_remain_visible_in_generic_views(kb):
    kb.write(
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
        name="Anthropic investment conclusion",
        type="investment_conclusion",
    )

    result = kb.read("anthropic-conclusion")
    row = result.to_dict()["entity"]
    assert row["content"]["value"]["valuation_clues"]["status"] == "unavailable"
    assert kb.read("/views/timeline/anthropic-conclusion").rows[0]["value"] == row["content"]["value"]
    table = kb.present("anthropic-conclusion", view="table")["text"]
    assert "unavailable" in table and "not_applicable" in table


def test_resource_history(kb):
    pdf = pytest.importorskip("pymupdf")
    path = kb.root / "study.pdf"
    with pdf.open() as doc:
        doc.new_page().insert_text((20, 30), "Measured rainfall")
        doc.new_page()
        doc.save(path)
    kb.write({"path": "study.pdf", "format": "pdf"}, id="paper1", name="Study", type="paper")
    kb.write({"value": "Extract", "path": "study.md"}, id="transcript", name="transcript", type="entity")
    kb.add("paper1", "has_representation", "transcript")
    kb.snapshot("original")
    result = kb.find("rainfall", field="body")
    hit = result["items"][0]
    assert "no text layer" in result["unindexed"][0]["reason"]
    assert kb.read(hit["ref"], page=hit["page"], line=hit["line"])["items"] == ["Measured rainfall"]
    locator = {"page": hit["page"], "quote": "rainfall", "offset": 9}
    kb.write({}, id="quote", name="quote", type="citation", references=[{"id": hit["ref"], "locator": locator}])
    assert kb.references("quote")["items"] == [{"id": "paper1", "rev": 1, "name": "Study", "locator": locator}]
    assert kb.references("paper1", direction="in")["items"] == [{"id": "quote", "rev": 1, "name": "quote"}]
    path.unlink()
    for snapshot in [None, "original"]:
        result = kb.find("rainfall", field="body", pattern="**/*.pdf")
        assert not result["items"] and "unavailable" in result["unindexed"][0]["reason"]
