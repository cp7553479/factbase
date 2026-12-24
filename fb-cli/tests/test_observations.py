import pytest

from factbase_cli import Factbase


@pytest.fixture
def p(tmp_path):
    project = Factbase(tmp_path / "kb", actor="batch-b")
    project.init()
    return project


def filing(p):
    return p.put("Acme FY2024 annual report", "entity", {"value": "Revenue was $1250.00 million for fiscal year 2024.", "path": "filings/acme-2024-10k.md"}, id="acme-2024-10k").entity


def evidence(p, source):
    return p.put("acme-revenue-evidence", "evidence", {"value": {"source": source.id, "quote": "Revenue was $1250.00 million", "offset": 0}}, id="acme-revenue-evidence").entity


def observe_args():
    return {
        "name": "Acme FY2024 revenue",
        "subject": "Acme Corp",
        "metric": "revenue",
        "value": "1250.000000",
        "period": {"type": "interval", "start": "2024-01-01", "end": "2024-12-31"},
        "currency": "USD",
        "unit": "million",
    }


def test_financial_observation_preserves_decimal_and_optional_provenance(p):
    source = filing(p)
    proof = evidence(p, source)
    args = observe_args()
    args.update(
        source_revision={"id": source.id, "rev": source.rev},
        evidence=[{"id": proof.id, "rev": proof.rev}],
        quality_status="verified",
        accounting_basis="GAAP",
        precision_policy={"places": 6},
    )
    result = p.observe(**args)
    data = result.entity.content.value
    assert result.entity.type == "Observation"
    assert data["value"] == "1250.000000"
    assert data["source_revision"] == {"id": source.id, "rev": source.rev}
    assert data["evidence"] == [proof.id]
    assert data["evidence_revs"] == {proof.id: proof.rev}
    assert data["quality_status"] == "verified"
    assert p.read(result.entity.id).entity.rev == result.entity.rev
    assert p.log(result.entity.id)[0]["rev"] == result.entity.rev
    assert p.trace(result.entity.id)


def test_observation_required_fields_and_invalid_domains(p):
    base = observe_args()
    for field in ("subject", "metric", "value", "period", "currency", "unit"):
        args = base.copy()
        args.pop(field)
        with pytest.raises((TypeError, ValueError)):
            p.observe(**args)
    for field, value in (
        ("currency", "US"),
        ("unit", ""),
        ("period", {"type": "annual"}),
        ("precision_policy", {"places": -1}),
        ("precision_policy", {"places": 2, "rounding": "ROUND_DOWN"}),
    ):
        args = base.copy()
        args[field] = value
        with pytest.raises(ValueError):
            p.observe(**args)


def test_optional_fields_are_omitted_and_derived_is_distinct(p):
    result = p.observe(**observe_args())
    data = result.entity.content.value
    assert "source_revision" not in data
    assert "evidence" not in data
    assert data["quality_status"] == "unverified"
    derived = p.derive_observation(
        "Acme FY2024 revenue per share", "1 + 2", unit="million"
    )
    assert derived.entity.type == "DerivedObservation"
    assert derived.entity.content.expression == "1 + 2"
    assert derived.entity.content.value is None
    assert p.read(derived.entity.id).entity.rev == derived.entity.rev


def test_find_exposes_observation_properties(p):
    result = p.observe(**observe_args())
    search = p.find("Acme FY2024 revenue")
    assert search["total"] == 1
    item = search["items"][0]
    assert item["id"] == result.entity.id
    assert item["type"] == "Observation"
    assert item["properties"]["value"] == "1250.000000"
    assert item["properties"]["period"] == observe_args()["period"]
