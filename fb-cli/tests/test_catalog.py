"""Round-trip guarantees for file hits, disposable indexing and page windows."""

import sqlite3
import sys
from unittest.mock import patch

import pytest

from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    project = Factbase(tmp_path)
    project.init()
    return project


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
        result = kb.full_text_search(term)
        assert result["index"] == "structured" and result["total"] == 0
    kb.snapshot("before")
    kb.edit("entry", "降雨量", "晴天数", 1)
    kb.put("Record", "note", {"value": "observation"}, id="note1")
    assert kb.reindex()["index"] == "scan"
    swap(new, old)
    assert kb.full_text_search("降雨量")["total"] == 0
    assert kb.full_text_search("observation")["index"] == "scan"
    assert kb.full_text_search("晴天数")["total"] == 1
    assert kb.reindex()["index"] == "fts5"
    assert kb.full_text_search("observation")["index"] == "fts5"
    assert kb.full_text_search("observation")["total"] == 1
    assert kb.full_text_search("降雨量", as_of="before")["total"] == 1
    assert kb.full_text_search("降雨量")["total"] == 0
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
            for query in (kb.full_text_search,):
                for snap in (None, "pdf"):
                    result = query(term, pattern="*.pdf")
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
