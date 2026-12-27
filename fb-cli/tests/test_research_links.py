"""Navigation in Normal."""

import json
from pathlib import Path

from factbase_cli import Factbase
from test_web_server import get, ready, registry, serving


def test_research_mentions(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="Normal")
    for key in ("b", "c"):
        (kb.root / f"{key}.md").write_text(f"---\nrdfs:label: Node {key}\n---\nText")
        kb.register(f"{key}.md")
    source = kb.root / "a.md"
    source.write_text("[[cite:b]] and [[cite:b]] [[cite:missing]] [regular](fb:c) [file](./c.md) ![image](fb:c) `[[cite:c]]` [site](https://example.org/a.md)")
    kb.register("a.md")
    kb.add("a", "link", "c")
    names = registry(tmp_path / "repositories.json", research="research")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)

        def cites(key, params=""):
            return json.loads(get(base, f"/research/api/nodes/{key}/cite{params}")[2])

        first = cites("a", "?limit=1")
        assert first == {"items": [{"id": "b", "rev": 1, "rdfs:label": "Node b", "href": "b.md"}], "next_offset": 1}
        assert cites("a", "?offset=1")["items"] == [{"id": "missing", "rev": None, "rdfs:label": None, "href": "@missing"}]
        detail = "/research/api/nodes/a"
        html = json.loads(get(base, detail)[2])["html"]
        assert html.count('href="/research/b.md"') == 2
        assert 'href="/research/@missing"' in html and 'href="fb:c"' in html and 'href="./c.md"' in html
        assert '<img' not in html and "<code>[[cite:c]]</code>" in html and 'href="https://example.org/a.md"' in html
        assert cites("b", "?direction=in")["items"][0]["id"] == "a"
        source.write_text("[[cite:c]]")
        kb.register("a.md")
        assert cites("b", "?direction=in")["items"] == []
        assert cites("c", "?direction=in")["items"][0]["id"] == "a"
        assert 'href="/research/c.md"' in json.loads(get(base, detail)[2])["html"]
        old = json.loads(get(base, detail + "?rev=1")[2])
        assert 'href="/research/b.md"' in old["html"] and 'href="/research/c.md"' not in old["html"]


def test_research_references_and_edges(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="Normal")
    for key, text in (("chapter", "Chapter text"), ("note", "Note text")):
        (kb.root / f"{key}.md").write_text(f"---\nrdfs:label: Node {key}\n---\n{text}")
        kb.register(f"{key}.md")
    kb.write({"value": {"url": "https://example.test/filing"}}, id="source", rdf_type="evidence", rdfs_label="Example filing", dcterms_references=[{"id": "note", "rev": 1}])
    kb.write({"value": {"conclusion": {"status": "hold", "text": "Verdict text"}}}, id="verdict", rdf_type="investment_conclusion", rdfs_label="Verdict", dcterms_references=[{"id": "source", "rev": 1, "locator": {"page": 3}}])
    kb.write({"value": {}}, id="issuer", rdf_type="company", rdfs_label="Example Co")
    kb.add("issuer", "assessed_by", "verdict")
    kb.add("verdict", "draws_on", "chapter")
    kb.add("note", "link", "chapter")
    names = registry(tmp_path / "repositories.json", research="research")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)

        def node(path):
            return json.loads(get(base, "/research/api/nodes/" + path)[2])

        verdict = node("verdict")
        source = verdict["dcterms:references"][0]
        assert verdict["properties"]["conclusion"]["text"] == "Verdict text" and source["rdfs:label"] == "Example filing"
        outgoing = node("verdict/neighbors")
        assert outgoing["items"] == [{"subject": "verdict", "predicate": "draws_on", "object": "chapter"}]
        assert outgoing["nodes"]["chapter"]["rdfs:label"] == "Node chapter"
        incoming = node("chapter/neighbors?direction=in")
        assert {item["predicate"] for item in incoming["items"]} == {"link", "draws_on"}
        note = source["dcterms:references"][0]
        assert (verdict["links"][note["id"]], note["rev"]) == ("note.md", 1)
        assert source["properties"]["url"] == "https://example.test/filing" and source["locator"] == {"page": 3}
