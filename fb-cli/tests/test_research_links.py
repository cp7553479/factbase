"""Navigation in the project-owned research application."""

import json
from pathlib import Path

from test_web_server import get, ready, registry, serving

from factbase_cli import Factbase


def test_research_links(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="research-project")
    for key in ("b", "c"):
        (kb.root / f"{key}.md").write_text(f"---\nname: Node {key}\n---\nText")
        kb.register(f"{key}.md")
    source = kb.root / "a.md"
    source.write_text("[Concept](fb:b) and [again](./b.md) ![image](fb:c) `[code](fb:c)` [site](https://example.org/a.md)")
    kb.register("a.md")
    kb.add("a", "link", "c")
    names = registry(tmp_path / "repositories.json", research="research")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)

        def links(key, params=""):
            return json.loads(get(base, f"/research/api/nodes/{key}/links{params}")[2])

        first = links("a", "?limit=1")
        assert first == {"items": [], "next_offset": 1}
        assert links("a", "?offset=1")["items"] == [{"id": "b", "rev": 1, "name": "Node b", "url": "/research/graph?center=b"}]
        detail = "/research/graph?center=a"
        html = get(base, detail)[2].decode()
        assert '<a href="/research/graph?center=b">Concept</a>' in html
        assert '<a href="/research/graph?center=b">again</a>' in html
        assert '<img src="fb:c"' in html and "<code>[code](fb:c)</code>" in html and 'href="https://example.org/a.md"' in html
        assert links("b", "?direction=in")["items"][0]["id"] == "a"
        source.write_text("[Changed](fb:c)")
        kb.register("a.md")
        assert links("b", "?direction=in")["items"] == []
        assert links("c", "?direction=in")["items"][0]["id"] == "a"
        assert b'<a href="/research/graph?center=c">Changed</a>' in get(base, detail)[2]
        old = get(base, detail + "&rev=1")[2].decode()
        assert "本文引用" not in old and "被引用" not in old and 'href="/research/graph?center=b"' not in old
