import json

import pytest

from factbase_cli import Factbase
from factbase_cli.projections.semantic import EmbeddingUnavailable


@pytest.fixture
def kb(tmp_path):
    return Factbase(tmp_path)


def register(kb, key, path, body):
    file = kb.root / path
    file.parent.mkdir(exist_ok=True, parents=True)
    file.write_text(body)
    kb.register(path, id=key)


def test_ls_direct_children_descriptions_pages_and_history(kb):
    register(kb, "intro", path="资料/README.md", body="# 资料\n\n年度披露。\n第二段")
    register(kb, "report", path="资料/公司/README.md", body="---\ndescription: 财报\n---\n# 报告")
    register(kb, "blank", path="草稿/README.md", body="# 草稿")
    kb.snapshot("first")
    kb.update("intro", 1, {"body": "修订说明。"})
    roots = kb.ls()["items"]
    assert all(item["depth"] == 1 and item["directory"] for item in roots)
    first = kb.ls("/files", limit=1)
    second = kb.ls("/files", offset=first["next_offset"], limit=1)
    assert first["total"] == 2 and not second["truncated"]
    dirs = {item["name"]: item for item in first["items"] + second["items"]}
    assert dirs["资料"]["description"] == "修订说明。"
    assert "description" not in dirs["草稿"]
    listing = kb.ls("资料", depth=2, as_of="first")
    assert listing["description"] == "年度披露。"
    assert [(i["url"], i["depth"]) for i in listing["items"]] == [
        ("资料/README.md", 1),
        ("/files/资料/公司", 1),
        ("资料/公司/README.md", 2),
    ]
    assert listing["items"][1]["description"] == "财报"
    assert {i["id"] for i in kb.ls("entities", depth=3)["items"]} == {
        "intro",
        "report",
        "blank",
    }
    register(kb, "sibling", "草稿README.md", "private note")
    register(kb, "other", "资料/公司README.md", "---\ndescription: sibling\n---")
    assert "description" not in kb.ls("草稿")
    assert kb.ls("/files/资料/公司")["description"] == "财报"
    with pytest.raises(ValueError, match="depth"):
        kb.ls(depth=33)
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.ls("missing")


def test_find_optional_fields_chinese_filters_and_fulltext(kb):
    kb.put("杭州", "note", {}, id="plain")
    register(
        kb,
        "east",
        path="reports/east.md",
        body=("---\nname: 浙江\ndescription: 水文月报\nkeywords: [杭州, 流量]\naliases: [运河]\nauthor: 李\neditor: 不公开\nstation: 12\n---\n首行\n正文降雨量"),
    )
    plain, east = kb.find("杭州")["items"]
    assert plain["id"] == "plain"
    assert not {"description", "url", "keywords", "author"}.intersection(plain)
    assert {k: east[k] for k in ("name", "description", "url", "keywords", "author")} == {
        "name": "浙江",
        "description": "水文月报",
        "url": "reports/east.md",
        "keywords": ["杭州", "流量"],
        "author": "李",
    }
    assert east["properties"]["editor"] == "不公开"
    assert kb.find("运河", where={"station": 12}, pattern="reports/*.md")["items"][0]["id"] == "east"
    assert not kb.find(where={"station": "12"})["items"]
    assert not kb.find("降雨量")["items"]
    (hit,) = kb.find("降雨量", mode="fulltext")["items"]
    assert hit["line"] == 2 and hit["field"] == "body" and "正文" not in str(hit)
    assert kb.read(hit["ref"], line=hit["line"])["items"] == ["正文降雨量"]
    kb.update("east", 1, {"body": "更新"})
    assert kb.find("降雨量", mode="fulltext", as_of=kb.log("east")[0]["at"])["total"] == 1


def test_find_filters_ranks_and_deduplicates_before_paging(kb):
    for index in range(8):
        register(
            kb,
            f"n{index}",
            f"data/{index}.md",
            f"---\nname: Report {8 - index}\nregion: {index % 2}\n---\nReport text\nReport text",
        )
    options = dict(where={"region": 1}, sort="name", limit=2)
    for mode in ("metadata", "fulltext", "hybrid"):
        first = kb.find("report", mode=mode, **options)
        assert first["truncated"] and first["total"] == 4 and first["next_offset"] == 2
        second = kb.find("report", mode=mode, offset=2, **options)
        assert [i["id"] for i in first["items"] + second["items"]] == [
            "n7",
            "n5",
            "n3",
            "n1",
        ]
        assert second["next_offset"] is None and not second["truncated"]
    assert kb.find("Reprot", fuzzy=True, limit=1)["total"] == 8
    assert kb.find("Report 1", limit=1)["items"][0]["id"] == "n7"


def test_vector_recall_uses_current_filtered_refs_and_instance_configuration(kb):
    calls = []

    class Provider:
        def embed(self, texts):
            calls.append(texts)
            return [[1, 0]]

    configured = Factbase(kb.root, embedding_provider=Provider())
    for mode in ("semantic", "hybrid"):
        for invalid in ({"limit": 0}, {"offset": -1}, {"limit": True}, {"edge_offset": False}, {"budget": 1.5}):
            with pytest.raises(ValueError):
                configured.find("b", mode=mode, **invalid)
    assert not calls
    for key in ("a", "b", "c"):
        kb.put(key, "note", {"value": {"region": key != "a"}}, id=key)
    for key in ("a#1", "b#1", "c#1", "b#2", "gone#1"):
        configured.semantic_index.upsert("factbase://" + key, "cache only", [1, 0])
    options = dict(phrase="b", where={"region": True}, limit=1, mode="hybrid")
    first = configured.call("find", **options)
    assert first["total"] == 2 and first["items"][0]["id"] == "b"
    second = configured.find(**options, offset=first["next_offset"])
    assert second["items"][0]["id"] == "c" and second["items"][0]["semantic_score"] == 1
    assert configured.find("x", mode="semantic", where={"id": "c"}, limit=1)["total"] == 1
    with pytest.raises(EmbeddingUnavailable, match="configure"):
        kb.find("b", mode="semantic")
    assert kb.find(**options)["warnings"]
    kb.snapshot("before")
    assert "historical" in configured.find(**options, as_of="before")["warnings"][0]
    configured.embedding_provider.embed = lambda texts: (_ for _ in ()).throw(TimeoutError("offline"))
    assert "offline" in configured.find(**options)["warnings"][0]
    assert configured.find("b")["items"][0]["id"] == "b"


@pytest.fixture
def graph(kb):
    for key in "abcdef":
        kb.put(key, "note", {"value": "body " + key}, id=key)
    for pair in ("ab", "ac", "bd", "de", "ce", "ea"):
        kb.add(pair[0], "knows", pair[1])
    kb.add("a", "cites", "c")
    return kb


def test_direct_edges_are_separate_from_matches_and_page_by_node(graph):
    match = graph.triples(subject="a", predicate="cites", edge_limit=1)
    assert match["items"] == [{"subject": "a", "predicate": "cites", "object": "c"}]
    assert set(match["nodes"]) == {"a", "c"}
    assert "body " not in json.dumps(match)
    edges = match["nodes"]["a"]["edges"]
    assert edges["truncated"] and edges["next_offset"] == 1
    tail = graph.find(where={"id": "a"}, edge_offset=edges["next_offset"])["items"][0]["edges"]
    assert not tail["truncated"]
    assert [(t["subject"], t["predicate"], t["object"]) for t in tail["items"]] == [("a", "knows", "b"), ("a", "knows", "c"), ("e", "knows", "a")]
    assert graph.predicates(subject="a")["counts"]["knows"] == {"subjects": 1, "objects": 2}
    assert graph.objects(subject="a", limit=1, offset=1)["items"] == ["b"]
    result = graph.read("a", limit=2)
    assert result.entity.content.value == "body a" and not result.entities
    assert len(result.relations) == 2 and result.diagnostics["truncated"]
    assert graph.read("a", offset=result.diagnostics["next_offset"]).relations[-1]["direction"] == "in"
    assert {e.id for e in graph.read("a", expand=True).entities} == {"b", "c", "e"}


def test_bounded_shortest_path_reverse_cycle_and_no_path(graph):
    options = dict(relation="knows", depth=5, direction="out")
    result = graph.path("a", "e", **options)
    assert result["path"] == ["a", "c", "e"]
    assert len(result["edges"]) == 2
    assert graph.path("a", "e", direction="both")["path"] == ["a", "e"]
    assert graph.path("a", "a", **options)["path"] == ["a"]
    cycle = graph.trace("a", **options)
    assert len(cycle["edges"]) == 6 and len(cycle["nodes"]) == 4 and not cycle["truncated"]
    reverse = graph.trace("e", relation="knows", direction="in", depth=2)
    assert {e["subject"] + e["object"] for e in reverse["edges"]} == {"ce", "de", "ac", "bd"}
    absent = graph.path("a", "f", **options)
    assert absent["path"] == absent["edges"] == [] and not absent["truncated"]
    short = graph.path("a", "e", budget=1, **options)
    assert short["path"] == [] and short["truncated"]
    assert graph.trace("a", limit=1, **options)["truncated"]
    graph.snapshot("connected")
    graph.remove(subject="c", predicate="knows", object="e")
    assert graph.path("a", "e", **options)["path"] == ["a", "b", "d", "e"]
    assert graph.path("a", "e", as_of="connected", **options)["path"] == []


def test_pinned_dependency_follows_its_own_history(kb):
    for key in "cd":
        kb.put(key, "number", {"value": 1}, id=key)
    kb.put("old", "formula", {"expression": "@c.value"}, id="b")
    kb.put("new", "formula", {"expression": "@d.value"}, id="b", expected=1)
    kb.put("start", "formula", {"expression": "@b#1.value"}, id="a")
    kb.add("b", "current", "d")
    options = dict(direction="out", relation="depends", depth=3)
    result = kb.path("a", "c", **options)
    assert result["path"] == ["a", "b", "c"]
    assert result["edges"][0]["object_rev"] == result["edges"][1]["subject_rev"] == 1
    assert result["nodes"][0]["edges"]["items"] == []
    assert not kb.path("a", "d", **options)["path"]


def test_registered_code_is_searchable_without_import(kb):
    path = kb.root / "source.py"
    path.write_text("raise RuntimeError('never import')\n# 目标位置\n")
    kb.put("Source", "code", {"path": path.name}, id="source")
    (hit,) = kb.find("目标位置", mode="fulltext")["items"]
    assert kb.read(hit["ref"], page=hit["page"], line=hit["line"])["items"] == ["# 目标位置"]
    path.write_text("changed")
    result = kb.find("目标位置", mode="fulltext")
    assert result["unindexed"] and not result["items"]


def test_provider_metadata_only_until_explicit_current_read(kb):
    marker = kb.root / "ran"
    source = kb.root / "provider.py"
    source.write_text(f"FACTBASE_ENTITY = {{'id':'p', 'type':'dataset', 'name':'河流', 'keywords':['流量']}}\nfrom pathlib import Path\nPath({str(marker)!r}).touch()\ndef get(context, params):\n    return {{'rows': [params['year'], 2]}}\n")
    key = kb.register(source.name).entity.id
    kb.snapshot("stored")
    assert kb.ls("/files")["items"][0]["source_kind"] == "python"
    assert kb.find("流量", source_kind="python")["items"][0]["id"] == key
    assert not kb.find("流量", source_kind="entity")["items"]
    kb.find("流量", mode="hybrid")
    kb.triples(subject=key)
    kb.read(key, rev=1)
    kb.read(key, as_of="stored")
    kb.read(key, raw=True)
    with pytest.raises(ValueError, match="safe"):
        Factbase(kb.root, safe=True).read(key)
    for options in ({"max_rows": -1}, {"params": None}, {"view": "timeline"}, {"format": "bogus"}, {"relation": "invalid ID"}, {"limit": True}, {"raw": 0}):
        with pytest.raises(ValueError):
            kb.read(key, **options)
    for ref in ("factbase://p#", "factbase://p?rev=1", "/views/timeline/p"):
        with pytest.raises(ValueError):
            kb.read(ref)
    assert not marker.exists()
    live = kb.read(key, params={"year": 2026}, max_rows=1)
    assert marker.exists() and live["data"] == {"rows": [2026], "truncated": True}
    source.write_text("raise RuntimeError('unregistered edit')")
    with pytest.raises(ValueError, match="resource revision unavailable"):
        kb.read(key)


def test_pinned_file_and_alias_resolve_at_the_requested_revision(kb):
    source = kb.root / "first.py"
    body = "def get(context, params): return params\n"
    source.write_text("FACTBASE_ENTITY = {'id': 'x', 'aliases': ['old'], 'title': 'Declared', 'type': 'original'}\n" + body)
    kb.put("Display", "info", {"path": "first.py"}, id="x")
    hit = kb.find(where={"id": "x"})["items"][0]
    assert (hit["name"], hit["properties"]["title"]) == ("Display", "Declared")
    assert (hit["type"], hit["properties"]["type"]) == ("info", "original")
    moved = source.rename(kb.root / "second.py")
    moved.write_text("FACTBASE_ENTITY = {'id': 'x', 'aliases': ['new']}\n" + body)
    kb.register("second.py")
    assert kb.read("first.py", rev=1, raw=True).entity.id == "x"
    assert kb.read("factbase://kb/old#1", raw=True).entity.content.path == "first.py"
    for ref in ("second.py", "factbase://kb/new"):
        with pytest.raises(ValueError, match="missing"):
            kb.read(ref, rev=1, raw=True)
    kb.schema()["read"]["parameters"]["params"]["default"]["year"] = 2026
    assert kb.read("x")["data"] == {}


def test_virtual_paths_use_the_pinned_node_and_never_live_membership(kb):
    kb.put("Archive", "topic", {}, id="archive")
    kb.put("Draft", "draft", {"value": {"author": "Lin"}}, id="x")
    kb.add("x", "topic", "archive")
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.read("/topics/archive/x", rev=1)
    kb.put("Paper", "paper", {"value": {"editor": "Kai"}}, id="x", expected=1)
    assert kb.read("/types/draft/x/author", rev=1)["items"] == ["Lin"]
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.read("/types/paper/x", rev=1)
    with pytest.raises(ValueError, match="unknown field"):
        kb.read("/entities/x/editor", rev=1)
