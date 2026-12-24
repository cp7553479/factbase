import pytest

from factbase_cli.integrations.okf import parse_ref, ref


def test_search_hit_has_common_location_and_refresh_fields():
    from factbase_cli.contracts import SearchHit

    hit = SearchHit(
        "id",
        1,
        "name",
        "type",
        "ref",
        "resource",
        "path",
        "/path",
        source_kind="python",
        snippet="value",
        locator="provider.py#provider",
        match_start=2,
        match_end=7,
        refreshed_at="2026-12-22T00:00:00Z",
    ).to_dict()
    assert hit["source_kind"] == "python"
    assert hit["locator"] == "provider.py#provider"
    assert hit["match_start"] == 2 and hit["match_end"] == 7


def test_resource_refs_reject_zero_revision():
    with pytest.raises(ValueError, match="invalid factbase revision"):
        ref("p", 0)
    with pytest.raises(ValueError, match="invalid factbase revision"):
        parse_ref("factbase://p#0")
    assert parse_ref(ref("p", 3)) == ("p", 3)
