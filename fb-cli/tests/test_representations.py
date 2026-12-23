import base64
import hashlib

import pytest

from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    project = Factbase(tmp_path / "one")
    project.init()
    return project


def obsolete_test_multimodal_representation_metadata_and_fetch(kb):
    fixtures = {
        "report.pdf": b"%PDF-1.7\n" + b"report-body",
        "photo.png": b"\x89PNG\r\nimage-body",
        "blob.bin": b"opaque-binary-body",
    }
    for name, raw in fixtures.items():
        (kb.root / name).write_bytes(raw)

    pdf = kb.resource(
        "report.pdf",
        id="report",
        media_type="application/pdf",
        representation_kind="pdf",
        locator={"page": 2, "offset": 7},
    )
    image = kb.resource(
        "photo.png",
        id="photo",
        media_type="image/png",
        representation_kind="image",
        derived_from="report#1",
        locator={"region": [1, 2, 3, 4]},
    )
    binary = kb.resource("blob.bin", id="blob", representation_kind="binary")

    for result, name in (
        (pdf, "report.pdf"),
        (image, "photo.png"),
        (binary, "blob.bin"),
    ):
        raw = fixtures[name]
        entity = result.entity
        fetched = kb.fetch(entity.id)
        assert fetched["sha256"] == hashlib.sha256(raw).hexdigest()
        assert fetched["representation_kind"] in {"pdf", "image", "binary"}

    fetched = kb.fetch("photo")
    assert fetched["media_type"] == "image/png"
    assert fetched["derived_from"] == "report#1"
    assert fetched["locator"] == {"region": [1, 2, 3, 4]}
    assert base64.b64decode(fetched["base64"]) == fixtures["photo.png"]
    assert fetched["sha256"] == hashlib.sha256(fixtures["photo.png"]).hexdigest()
    with pytest.raises(ValueError, match="fetch budget exceeded"):
        kb.fetch("report", max_bytes=1)
    with pytest.raises(ValueError, match="max_bytes must be non-negative"):
        kb.fetch("report", max_bytes=-1)
    (kb.root / "invalid.bin").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="invalid MIME type"):
        kb.resource("invalid.bin", id="bad", media_type="not-a-mime")


def obsolete_test_search_is_summary_only_and_read_fetch_are_deep_reads(kb):
    raw = ("secret attachment正文" * 10).encode()
    (kb.root / "secret.bin").write_bytes(raw)
    kb.resource("secret.bin", id="secret", media_type="application/octet-stream")

    result = kb.search("secret")
    assert result["items"]
    assert raw.decode() not in str(result["items"])
    assert "base64" not in str(result["items"])
    assert kb.read("secret").entity.content.path == "secret.bin"
    assert base64.b64decode(kb.fetch("secret")["base64"]) == raw
