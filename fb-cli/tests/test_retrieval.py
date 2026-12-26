import json

import pytest
from factbase_cli import Factbase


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
    register(kb, "report", path="资料/公司/README.md", body="---\nrdfs:comment: 财报\n---\n# 报告")
    register(kb, "blank", path="草稿/README.md", body="# 草稿")
    kb.snapshot("first")
    kb.write({"value": "修订说明。"}, id="intro", expected=1)
    roots = kb.ls()["items"]
    assert all(item["depth"] == 1 and item["directory"] for item in roots)
    first = kb.ls("/files", limit=1)
    second = kb.ls("/files", offset=first["next_offset"], limit=1)
    assert first["total"] == 2 and not second["truncated"]
    dirs = {item["rdfs:label"]: item for item in first["items"] + second["items"]}
    assert dirs["资料"]["rdfs:comment"] == "修订说明。"
    assert "rdfs:comment" not in dirs["草稿"]
    listing = kb.ls("资料", depth=2, as_of="first")
    assert listing["rdfs:comment"] == "年度披露。"
    assert [(i["url"], i["depth"]) for i in listing["items"]] == [
        ("资料/README.md", 1),
        ("/files/资料/公司", 1),
        ("资料/公司/README.md", 2),
    ]
    assert listing["items"][1]["rdfs:comment"] == "财报"
    assert {i["id"] for i in kb.ls("entities", depth=3)["items"]} == {
        "intro",
        "report",
        "blank",
    }
    register(kb, "sibling", "草稿README.md", "private note")
    register(kb, "other", "资料/公司README.md", "---\nrdfs:comment: sibling\n---")
    assert "rdfs:comment" not in kb.ls("草稿")
    assert kb.ls("/files/资料/公司")["rdfs:comment"] == "财报"
    with pytest.raises(ValueError, match="depth"):
        kb.ls(depth=33)
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.ls("missing")


def test_find_optional_fields_chinese_filters_and_body(kb):
    kb.write({}, id="plain", rdfs_label="杭州", rdf_type="note")
    register(
        kb,
        "east",
        path="reports/east.md",
        body=("---\nrdfs:label: 浙江\nrdfs:comment: 水文月报\nkeywords: [杭州, 流量]\naliases: [运河]\nauthor: 李\neditor: 不公开\nstation: 12\n---\n首行\n正文降雨量"),
    )
    plain, east = kb.find("杭州")["items"]
    assert plain["id"] == "plain"
    assert not {"rdfs:comment", "url", "keywords", "author"}.intersection(plain)
    assert {k: east[k] for k in ("rdfs:label", "rdfs:comment", "url", "keywords", "author")} == {
        "rdfs:label": "浙江",
        "rdfs:comment": "水文月报",
        "url": "reports/east.md",
        "keywords": ["杭州", "流量"],
        "author": "李",
    }
    assert east["properties"]["editor"] == "不公开"
    assert kb.find("运河", where={"station": 12}, pattern="reports/*.md")["items"][0]["id"] == "east"
    assert not kb.find(where={"station": "12"})["items"]
    (hit,) = kb.find("降雨量")["items"]
    assert hit["line"] == 2 and hit["field"] == "body" and hit["snippet"] == "正文降雨量"
    assert kb.read(hit["ref"], line=hit["line"])["items"] == ["正文降雨量"]
    kb.write({"value": "更新"}, id="east", expected=1)
    assert kb.find("降雨量", field="body", as_of=kb.log("east")[0]["at"])["total"] == 1


def test_record_properties_follow_the_selected_revision(kb):
    first = {"value": "12.500000", "period": {"at": "2025-01-01"}}
    current = {"value": "3.250000", "period": {"at": "2025-02-01"}}
    kb.write({"value": first}, id="north", rdfs_label="North station", rdf_type="reading")
    kb.snapshot("before")
    kb.write({"value": current}, id="north", rdfs_label="North station", rdf_type="reading", expected=1)
    assert kb.read("north", as_of="before").entity.content.value == first
    (hit,) = kb.find("North station")["items"]
    assert (hit["id"], hit["rdf:type"]) == ("north", "reading")
    assert hit["properties"]["value"] == current["value"]
    assert hit["properties"]["period"] == current["period"]


def test_find_filters_ranks_and_deduplicates_before_paging(kb):
    for index in range(8):
        register(
            kb,
            f"n{index}",
            f"data/{index}.md",
            f"---\nrdfs:label: Report {8 - index}\nregion: {index % 2}\n---\nReport text\nReport text",
        )
    options = dict(where={"region": 1}, sort="rdfs:label", limit=2)
    for field in (None, "rdfs:label", "body"):
        first = kb.find("report", field=field, **options)
        assert first["truncated"] and first["total"] == 4 and first["next_offset"] == 2
        second = kb.find("report", field=field, offset=2, **options)
        assert [i["id"] for i in first["items"] + second["items"]] == [
            "n7",
            "n5",
            "n3",
            "n1",
        ]
        assert second["next_offset"] is None and not second["truncated"]
    assert kb.find("Report 1", limit=1)["items"][0]["id"] == "n7"


def test_implicit_property_does_not_hide_authored_nodes(kb):
    kb.write({"value": {"implicit": True}}, id="statement", rdfs_label="Statement", rdf_type="owl:Class")
    kb.write({"value": {"implicit": "false", "rdfs:comment": "plain record"}}, id="memo", rdfs_label="Memo", rdf_type="statement")
    kb.snapshot("saved")
    assert [item["id"] for item in kb.find(rdf_type="owl:Class")["items"]] == ["statement"]
    assert kb.find("plain", field="rdfs:comment", where={"id": "memo"})["total"] == 1
    assert kb.resolve("Memo", as_of="saved")[0]["id"] == "memo"
    assert not kb.resolve("type")


def test_vector_ties_use_registered_spelling_before_paging(kb):
    class Provider:
        model = "local"
        version = "1"

        def embed(self, texts):
            return [[1, 0] for _ in texts]

    configured = Factbase(kb.root, embedding_provider=Provider())
    register(configured, "first", "Z.md", "same")
    register(configured, "second", "a.md", "same")
    for filters in ({}, {"source_kind": "entity"}, {"pattern": "*.md"}):
        options = dict(phrase="query", field="body", limit=1, **filters)
        assert configured.find(**options, budget=1)["items"][0]["path"] == "Z.md"
        assert configured.find(**options, budget=2, offset=1)["items"][0]["path"] == "a.md"


def test_vector_recall_uses_current_filtered_refs_and_instance_configuration(kb):
    calls = []

    class Provider:
        model = "local"
        version = "1"

        def embed(self, texts):
            calls.append(texts)
            return [[1, 0] if text in ("rain", "阵雨", "小雨") else [0, 1] for text in texts]

    configured = Factbase(kb.root, embedding_provider=Provider())
    for key in "abc":
        configured.write(
            {"value": {"region": key != "a", "implicit": True, "rdfs:comment": "阵雨\n\n小雨"}}, id=key, rdfs_label=key, rdf_type="note"
        )
    calls.clear()
    for invalid in ({"limit": 0}, {"offset": -1}, {"limit": True}, {"budget": 1.5}):
        with pytest.raises(ValueError):
            configured.find("rain", **invalid)
    assert not calls
    options = dict(phrase="rain", field="rdfs:comment", where={"region": True}, limit=1, budget=2)
    first = configured.call("find", **options)
    assert first["total"] == 2 and first["items"][0]["id"] == "b"
    second = configured.find(**options, offset=first["next_offset"])
    assert second["items"][0]["id"] == "c" and second["items"][0]["score"] == 1
    assert calls == [["rain"], ["rain"]]
    assert not kb.find(**options)["items"]
    kb.snapshot("before")
    kb.write({"value": {"region": True, "rdfs:comment": "rain"}}, id="late", rdfs_label="Late", rdf_type="note")
    mixed = configured.find(**options)
    assert mixed["items"][0]["id"] == "late" and mixed["warnings"]
    assert not configured.find(**options, as_of="before")["items"]
    configured.embedding_provider.embed = lambda texts: (_ for _ in ()).throw(TimeoutError("offline"))
    assert "offline" in configured.find(**options)["warnings"][0]
    assert configured.find("b")["items"][0]["id"] == "b"


@pytest.fixture
def graph(kb):
    for key in "abcdef":
        kb.write({"value": "body " + key}, id=key, rdfs_label=key, rdf_type="note")
    for pair in ("ab", "ac", "bd", "de", "ce", "ea"):
        kb.add(pair[0], "knows", pair[1])
    kb.add("a", "cites", "c")
    return kb


def test_triples_page_matches_and_each_nodes_direct_edges(graph):
    match = graph.triples(subject="a", predicate="cites", edge_limit=1)
    assert match["items"] == [{"subject": "a", "predicate": "cites", "object": "c"}]
    assert set(match["nodes"]) == {"a", "c"}
    assert "body " not in json.dumps(match)
    edges = match["nodes"]["a"]["edges"]
    assert edges["truncated"] and edges["next_offset"] == 1
    tail = graph.triples(subject="a", predicate="cites", edge_offset=edges["next_offset"])
    tail = tail["nodes"]["a"]["edges"]
    assert not tail["truncated"]
    assert [(t["subject"], t["predicate"], t["object"]) for t in tail["items"]] == [("a", "knows", "b"), ("a", "knows", "c"), ("e", "knows", "a")]
    assert graph.triples(subject="a", distinct="predicate")["counts"]["knows"] == {"subjects": 1, "objects": 2}
    objects = graph.triples(subject="a", distinct="object", limit=1)
    assert objects["items"] == ["b"] and objects["next_offset"] == 1
    assert graph.triples(subject="a", distinct="object", limit=1, offset=1)["items"] == ["c"]
    neighbors = graph.trace("a", depth=1)
    assert {node["id"] for node in neighbors["nodes"]} == {"b", "c", "e"}
    assert len(neighbors["edges"]) == 4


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


def test_registered_code_is_searchable_without_import(kb):
    path = kb.root / "source.py"
    path.write_text("raise RuntimeError('never import')\n# 目标位置\n")
    kb.write({"path": path.name}, id="source", rdfs_label="Source", rdf_type="code")
    (hit,) = kb.find("目标位置", field="body")["items"]
    assert kb.read(hit["ref"], page=hit["page"], line=hit["line"])["items"] == ["# 目标位置"]
    path.write_text("changed")
    result = kb.find("目标位置", field="body")
    assert result["unindexed"] and not result["items"]


def test_provider_metadata_only_until_explicit_current_read(kb):
    marker = kb.root / "ran"
    source = kb.root / "provider.py"
    source.write_text(f"FACTBASE_ENTITY = {{'id':'p', 'rdf:type':'dataset', 'rdfs:label':'河流', 'keywords':['流量']}}\n"
                      f"from pathlib import Path\nPath({str(marker)!r}).touch()\ndef get(context, params):\n    return {{'rows': [params['year'], 2]}}\n")
    key = kb.register(source.name).entity.id
    kb.snapshot("stored")
    assert kb.ls("/files")["items"][0]["source_kind"] == "python"
    assert kb.find("流量", source_kind="python")["items"][0]["id"] == key
    assert not kb.find("流量", source_kind="entity")["items"]
    kb.find("流量", field="body")
    kb.triples(subject=key)
    kb.read(key, rev=1)
    kb.read(key, as_of="stored")
    kb.read(key, raw=True)
    assert kb.read(key, view="types").rows[0]["id"] == "dataset"
    with pytest.raises(ValueError, match="safe"):
        Factbase(kb.root, safe=True).read(key)
    for options in ({"max_rows": -1}, {"params": None}, {"view": "timeline"}, {"format": "bogus"}, {"raw": 0}):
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
    source.write_text("FACTBASE_ENTITY = {'id': 'x', 'aliases': ['old'], 'title': 'Declared', 'rdf:type': 'original'}\n" + body)
    kb.write({"path": "first.py"}, id="x", rdfs_label="Display", rdf_type="info")
    hit = kb.find(where={"id": "x"})["items"][0]
    assert (hit["rdfs:label"], hit["properties"]["title"]) == ("Display", "Declared")
    assert (hit["rdf:type"], hit["properties"]["rdf:type"]) == ("info", "original")
    moved = source.rename(kb.root / "second.py")
    moved.write_text("FACTBASE_ENTITY = {'id': 'x', 'aliases': ['new']}\n" + body)
    kb.register("second.py")
    assert kb.read("first.py", rev=1, raw=True).entity.id == "x"
    assert kb.read("factbase://kb/old#1", raw=True).entity.content.path == "first.py"
    for ref in ("second.py", "factbase://kb/new"):
        with pytest.raises(ValueError, match="missing"):
            kb.read(ref, rev=1, raw=True)
    kb.schema()["operations"]["read"]["parameters"]["params"]["default"]["year"] = 2026
    assert kb.read("x")["data"] == {}


def test_virtual_paths_use_the_pinned_node_and_never_live_membership(kb):
    kb.write({}, id="archive", rdfs_label="Archive", rdf_type="topic")
    kb.write({"value": {"author": "Lin"}}, id="x", rdfs_label="Draft", rdf_type="draft")
    kb.add("x", "topic", "archive")
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.read("/topics/archive/x", rev=1)
    kb.write({"value": {"editor": "Kai"}}, id="x", rdfs_label="Paper", rdf_type="paper", expected=1)
    assert kb.read("/types/draft/x/author", rev=1)["items"] == ["Lin"]
    with pytest.raises(ValueError, match="unknown virtual path"):
        kb.read("/types/paper/x", rev=1)
    with pytest.raises(ValueError, match="unknown field"):
        kb.read("/entities/x/editor", rev=1)


def test_vector_excerpt_uses_the_winning_block_and_survives_rebuild(kb):
    class Provider:
        model = "weather"
        version = "1"

        def embed(self, texts):
            return [[1, 0] if text in ("rain", "阵雨") else [0, 1] for text in texts]

    register(kb, "report", "report.md", "---\nrdfs:comment: 阵雨\n---\n" + "x" * 1100 + "\n\n阵雨")
    configured = Factbase(kb.root, embedding_provider=Provider())
    configured.rebuild_index()
    hit, = configured.find("rain", field="body", where={"id": "report"})["items"]
    assert (hit["snippet"], hit["match_start"], hit["match_end"], hit["line"]) == ("阵雨", 1102, 1104, 3)
    assert configured.read(hit["ref"], field=hit["field"], line=hit["line"])["items"] == ["阵雨"]
    configured.write(old="阵雨", new="晴", id="report", expected=1)
    assert configured.find("rain", field="body")["total"] == 0
    assert configured.find("rain", field="rdfs:comment")["items"][0]["rev"] == 2
    configured.delete("report", expected=2)
    assert configured.find("rain")["total"] == 0


def test_vector_reuse_keeps_positions_and_replaces_unavailable_hits(kb):
    class Provider:
        model = "local"
        version = "1"

        def __init__(self):
            self.calls = []

        def embed(self, texts):
            self.calls.extend(texts)
            return [[1, 0] if text in ("rain", "阵雨") else [0, 1] for text in texts]

    provider = Provider()
    configured = Factbase(kb.root, embedding_provider=provider)
    for key in "abc":
        path = kb.root / f"{key}.json"
        path.write_text("阵雨")
        configured.write({"path": path.name}, id=key, rdfs_label=key, rdf_type="note")
    provider.calls.clear()
    (kb.root / "b.json").write_text("新段落\n\n阵雨")
    configured.write({"path": "b.json"}, id="b", rdfs_label="b", rdf_type="note", expected=1)
    (kb.root / "a.json").unlink()
    page = configured.find("rain", field="body", budget=1)
    hit, = page["items"]
    assert (hit["id"], hit["line"], hit["snippet"]) == ("b", 3, "阵雨")
    assert page["unindexed"][0]["ref"] == "factbase://a#1"
    assert provider.calls == ["新段落", "rain"]
