import pytest

from factbase_cli import Factbase


def project(tmp_path):
    p = Factbase(tmp_path / "kb")
    p.init()
    return p


def observe(p, **extra):
    args = {
        "name": "price",
        "subject": "asset",
        "metric": "price",
        "value": "12.50",
        "period": {"type": "instant", "at": "2025-01-01"},
        "currency": "USD",
        "unit": "share",
    }
    args.update(extra)
    return p.observe(**args)


def test_batch_d_time_states_and_relations(tmp_path):
    p = project(tmp_path)
    row = observe(
        p,
        valid_time={"type": "interval", "start": "2025-01-01", "end": "2025-02-01"},
        observed="2025-02-02T01:00:00+08:00",
        collected="2025-02-02T02:00:00+08:00",
        fetched="2025-02-02T03:00:00+08:00",
        state="cached",
        superseded_by="newer",
        dependencies=["input#1"],
    )
    data = row.entity.content.value
    assert data["valid_time"]["type"] == "interval"
    assert data["observed"].endswith("17:00:00.000000+00:00")
    assert data["state"] == "cached"
    assert data["superseded_by"] == "newer"
    assert data["dependencies"] == ["input#1"]
    for state in ("dynamic", "cached", "stale", "failed"):
        assert observe(p, state=state).entity.content.value["state"] == state


def test_batch_d_invalid_times_and_optional_omission(tmp_path):
    p = project(tmp_path)
    data = observe(p).entity.content.value
    assert "valid_time" not in data
    assert "observed" not in data
    with pytest.raises(ValueError, match="invalid observed"):
        observe(p, observed="tomorrow")
    with pytest.raises(ValueError, match="invalid valid_time"):
        observe(p, valid_time={"type": "instant", "at": "tomorrow"})
    with pytest.raises(ValueError, match="invalid state"):
        observe(p, state="live")


def test_batch_d_as_of_is_revision_not_valid_time_and_search_is_summary(tmp_path):
    p = project(tmp_path)
    first = observe(p, id="price", valid_time={"type": "instant", "at": "2025-01-01"})
    p.snapshot("before")
    observe(
        p, id="price", valid_time={"type": "instant", "at": "2025-02-01"}, expected=1
    )
    historical = p.read(first.entity.id, as_of="before").entity.content.value
    current = p.read(first.entity.id).entity.content.value
    assert historical["valid_time"]["at"].startswith("2025-01-01")
    assert current["valid_time"]["at"].startswith("2025-02-01")
    result = p.search("price")
    assert result["total"] == 1
    assert "value" not in result["items"][0]


def test_batch_d_old_observe_compatibility(tmp_path):
    p = project(tmp_path)
    result = observe(p)
    assert result.entity.type == "Observation"
    assert result.entity.content.value["quality_status"] == "unverified"
