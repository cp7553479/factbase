"""Navigation in the project-owned research application."""

import json
from pathlib import Path

from factbase_cli import Factbase
from test_web_server import get, ready, registry, serving


def test_research_mentions(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="research-project")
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
        assert first == {"items": [{"id": "b", "rev": 1, "rdfs:label": "Node b", "url": "/research/graph?center=b"}], "next_offset": 1}
        assert cites("a", "?offset=1")["items"] == [{"id": "missing", "rev": None, "rdfs:label": None}]
        detail = "/research/graph?center=a"
        html = get(base, detail)[2].decode()
        assert html.count('href="/research/graph?center=b" title="b#1">Node b</a>') == 3
        assert "missing（未解析）" in html and 'href="fb:c"' in html and 'href="./c.md"' in html
        assert '<img src="fb:c"' in html and "<code>[[cite:c]]</code>" in html and 'href="https://example.org/a.md"' in html
        assert cites("b", "?direction=in")["items"][0]["id"] == "a"
        source.write_text("[[cite:c]]")
        kb.register("a.md")
        assert cites("b", "?direction=in")["items"] == []
        assert cites("c", "?direction=in")["items"][0]["id"] == "a"
        assert b'href="/research/graph?center=c" title="c#1">Node c</a>' in get(base, detail)[2]
        old = get(base, detail + "&rev=1")[2].decode()
        assert "被引用" not in old and 'href="/research/graph?center=b&amp;rev=1"' in old


def test_research_references_and_edges(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="research-project")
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

        def page(path):
            return get(base, "/research/" + path)[2].decode()

        assert "Verdict text" in page("") and 'title="source#1">Example filing</a>' in page("")
        graph = page("graph?center=verdict")
        assert "关系与依据" not in graph and "→ draws_on" in graph and "← assessed_by" in graph
        ends = page("graph?center=verdict&edge=verdict+draws_on+chapter")
        assert "关系与依据" in ends and "Node chapter" in ends and "Verdict text" not in ends
        incoming = page("graph?center=chapter")
        assert "→ link</a>" not in incoming and "← link</a>" in incoming and "← draws_on</a>" in incoming
        assert 'href="/research/graph?center=note&amp;rev=1">note#1</a>' in page("graph?center=source")
        sources = page("sources")
        assert "https://example.test/filing" in sources and "note#1" in sources and "全库 1 条证据" in sources
