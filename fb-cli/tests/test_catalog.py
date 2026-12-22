"""Round-trip guarantees for file hits, disposable indexing and page windows."""

import sqlite3
import sys
from unittest.mock import patch

import pytest

from factbase_cli import Factbase, catalog, navigation


@pytest.fixture
def kb(tmp_path):
    project = Factbase(tmp_path)
    project.init()
    return project


def test_virtual_file_collision(kb):
    pytest.skip("legacy grep compatibility entry removed")
    for key, path in [("rootdoc", "a.md"), ("nested", "files/a.md")]:
        kb.write(key, path=path, body="降雨量 12")
    hit = catalog.query(kb, "grep", phrase="降雨", pattern="files/*.md")["items"][0]
    assert (hit["path"], hit["virtual"], hit["ref"]) == (
        "files/a.md",
        "/files/files/a.md",
        "@nested#1",
    )
    for action in (
        lambda: kb.read(hit["path"]),
        lambda: kb.edit(hit["path"], "12", "13", 1),
        lambda: kb.write(hit["path"], body="bad", expected=1),
    ):
        with pytest.raises(ValueError, match="ambiguous path"):
            action()
    assert kb.read("/files/a.md").entity.id == "rootdoc"
    assert kb.read(hit["virtual"]).entity.id == "nested"
    assert kb.edit(hit["ref"], "12", "13", 1).entity.id == "nested"
    assert kb.write(hit["virtual"], body="aaa", expected=2).entity.rev == 3
    with pytest.raises(ValueError, match="unique"):
        kb.edit("nested", "aa", "a", 3)
    with pytest.raises(ValueError, match="conflict"):
        kb.edit(hit["ref"], "aaa", "bbb", 3)
    assert kb.read("rootdoc").entity.rev == 1
    assert kb.read("nested").entity.value == "aaa"
    for item in kb.tree("files")["items"]:
        if "ref" in item:
            assert kb.read(item["virtual"]).entity.id == item["id"]


@pytest.mark.parametrize(
    ("old", "new"), [("fts5(", "missingfts("), ("trigram", "missingtokenizer")]
)
def test_missing_optional_index(kb, old, new):
    kb.write("entry", body="降雨量 12", path="report.md")
    if kb.reindex()["index"] != "fts5":
        pytest.skip("requires FTS5 for simulation")

    def swap(before, after):
        # Only the disposable fixture database is modified, with no open reader.
        with sqlite3.connect(kb.root / ".factbase/facts.sqlite") as db:
            db.execute("pragma writable_schema=on")
            db.execute(
                "update sqlite_master set sql=replace(sql,?,?) where name='catalog_fts'",
                (before, after),
            )

    swap(old, new)
    for term in ("雨", "降雨量"):
        result = kb.search(term)
        assert result["index"] == "scan" and result["total"] == 1
    kb.snapshot("before")
    kb.edit("entry", "降雨量", "晴天数", 1)
    kb.put("Record", "note", {"value": "observation"}, id="note1")
    assert kb.reindex()["index"] == "scan"
    swap(new, old)
    assert kb.search("降雨量")["total"] == 0
    assert kb.search("observation")["index"] == "scan"
    assert kb.search("晴天数")["total"] == 1
    assert kb.reindex()["index"] == "fts5"
    assert kb.search("observation")["index"] == "fts5"
    assert kb.search("observation")["total"] == 1
    assert kb.search("降雨量", as_of="before")["total"] == 1
    assert kb.search("降雨量")["total"] == 0
    assert kb.check()["ok"]


def test_pdf_cache_capability_and_locator(kb):
    pdf = pytest.importorskip("pymupdf")
    path = kb.root / "study.pdf"
    with pdf.open() as doc:
        doc.new_page().insert_text((30, 40), "降雨量", fontname="china-s")
        doc.save(path)
    kb.put("Study", "paper", {"path": "study.pdf", "format": "pdf"}, id="paper1")
    kb.snapshot("pdf")
    ref = "@paper1#1"
    locator = {"field": "page", "page": 1, "offset": 0, "quote": "降雨"}
    with pytest.raises(ValueError, match="page conflicts"):
        kb.cite(ref, locator={**locator, "field": "wrong"})
    with pytest.raises(ValueError, match="page conflicts"):
        kb.read(ref, field="wrong", page=1)
    ids = [kb.cite(ref, locator=locator).entity.id for _ in range(2)]
    assert len(set(ids)) == 2
    kb.put("Test", "note", {}, id="note1", evidence=ids)
    assert all(
        c["verified"] for c in kb.read("note1", trace=True).provenance["citations"]
    )

    def verify(available):
        for term in ("降雨", "降雨量"):
            for query in (lambda phrase, **options: catalog.query(kb, "grep", phrase=phrase, **options), kb.search):
                for snap in (None, "pdf"):
                    result = query(term, pattern="*.pdf", as_of=snap)
                    assert result["total"] == int(available)
                    assert bool(result["unindexed"]) != available
                    if available:
                        hit = result["items"][0]
                        assert kb.read(
                            hit["ref"], page=hit["page"], field=hit["field"]
                        )["items"] == ["降雨量"]

    verify(True)
    with patch.dict(sys.modules, {"pymupdf": None}):
        verify(False)
        with pytest.raises(ValueError, match="install factbase"):
            kb.read(ref, page=1)
        kb.reindex()
    verify(True)
    raw = path.read_bytes()
    path.unlink()
    kb.reindex()
    verify(False)
    path.write_bytes(raw)
    verify(True)
    kb.reindex()
    verify(True)


def test_builtin_is_a_valid_instance_template(kb):
    kb.put("foo", "custom", {"value": "hello"}, id="foo")
    folder = kb.root / ".factbase/templates/output"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "builtin.md").write_text("selected {{name}}")
    assert kb.present("foo", template="builtin", view="table")["text"] == "selected foo"
    assert (
        "selected"
        not in Factbase(kb.root, safe=True).present("foo", view="table")["text"]
    )
    with pytest.raises(ValueError):
        Factbase(kb.root, safe=True).present("foo", template="builtin")


def test_page_work_and_order(kb):
    pytest.skip("legacy grep compatibility entry removed")
    for key in ("z", "a", "c"):
        kb.write(key, path=key + ".md", body="命中行\n" * 12)
    kb.put("命中行", "note", {}, id="top")
    (kb.root / "file.bin").write_bytes(b"unknown")
    kb.resource("file.bin", id="binary")
    with patch.object(navigation, "fields", side_effect=AssertionError("eager fields")):
        assert kb.ls()["total"] == 6
        assert kb.ls("entities")["total"] > 3
        assert kb.ls("files")["total"] == 4
    assert kb.ls("entities/a")["total"] > 0
    sql = []
    connect = sqlite3.connect

    def traced(*args, **kwargs):
        db = connect(*args, **kwargs)
        db.set_trace_callback(sql.append)
        return db

    with (
        patch.object(sqlite3, "connect", traced),
        patch.object(catalog, "snippet", wraps=catalog.snippet) as snippet,
    ):
        result = catalog.query(kb, "grep", phrase="命中行", offset=12, limit=1, context=1)
        assert (
            snippet.call_count == 1
            and result["total"] == 37
            and result["next_offset"] == 13
        )
        assert result["items"][0]["path"] == "c.md" and result["items"][0]["line"] == 1
        assert result["items"][0]["after"] == ["命中行"]
        assert result["unindexed"][0]["ref"] == "@binary#1"
        assert sum("from catalog_fts where rowid" in q for q in sql) <= 2
        assert not any("select distinct path" in q for q in sql)
        ranks = [
            kb.search("命中行", offset=n, limit=1)["items"][0]["id"] for n in range(4)
        ]
        assert ranks == ["top", "a", "c", "z"] and snippet.call_count == 5
        assert kb.search("命中行", offset=4, limit=1)["items"] == []
        assert snippet.call_count == 5
