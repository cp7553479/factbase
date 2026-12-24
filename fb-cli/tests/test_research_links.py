"""Navigation in the project-owned research application."""

import json
from pathlib import Path

from test_web_server import get, ready, registry, serving

from factbase_cli import Factbase


def test_research_references(tmp_path, monkeypatch):
    monkeypatch.setenv("FB_ROOT", str(Path(__file__).resolve().parents[2]))
    kb = Factbase(tmp_path / "research")
    kb.init(template="research-project")
    for key in ("b", "c"):
        (kb.root / f"{key}.md").write_text(f"---\nname: Node {key}\n---\nText")
        kb.register(f"{key}.md")
    source = kb.root / "a.md"
    source.write_text("[[crite:b]] and [[crite:b]] [[crite:missing]] [regular](fb:c) [file](./c.md) ![image](fb:c) `[[crite:c]]` [site](https://example.org/a.md)")
    kb.register("a.md")
    kb.add("a", "link", "c")
    names = registry(tmp_path / "repositories.json", research="research")
    with serving(tmp_path, "--registry", str(names)) as (base, server):
        ready(base, server)

        def references(key, params=""):
            return json.loads(get(base, f"/research/api/nodes/{key}/references{params}")[2])

        first = references("a", "?limit=1")
        assert first == {"items": [{"id": "b", "rev": 1, "name": "Node b", "url": "/research/graph?center=b"}], "next_offset": 1}
        assert references("a", "?offset=1")["items"] == [{"id": "missing", "rev": None, "name": None}]
        detail = "/research/graph?center=a"
        html = get(base, detail)[2].decode()
        assert html.count('href="/research/graph?center=b" title="b#1">Node b</a>') == 3
        assert "missing（未解析）" in html and 'href="fb:c"' in html and 'href="./c.md"' in html
        assert '<img src="fb:c"' in html and "<code>[[crite:c]]</code>" in html and 'href="https://example.org/a.md"' in html
        assert references("b", "?direction=in")["items"][0]["id"] == "a"
        source.write_text("[[crite:c]]")
        kb.register("a.md")
        assert references("b", "?direction=in")["items"] == []
        assert references("c", "?direction=in")["items"][0]["id"] == "a"
        assert b'href="/research/graph?center=c" title="c#1">Node c</a>' in get(base, detail)[2]
        old = get(base, detail + "&rev=1")[2].decode()
        assert "被引用" not in old and 'href="/research/graph?center=b&amp;rev=1"' in old
