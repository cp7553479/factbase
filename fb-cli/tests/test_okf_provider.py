import pytest

from factbase_cli.okf import parse, parse_ref, read_python, ref


def test_python_metadata_scan_does_not_execute(tmp_path):
    path = tmp_path / "provider.py"
    path.write_text(
        "raise RuntimeError('must not run')\nFACTBASE_ENTITY = {'id':'p','type':'table','name':'P'}\n"
    )
    parsed = parse("provider.py", path.read_bytes())
    assert parsed["kind"] == "python"
    assert parsed["meta"]["id"] == "p"


def test_python_provider_read_and_budget(tmp_path):
    path = tmp_path / "provider.py"
    path.write_text(
        "FACTBASE_ENTITY = {'id':'p','type':'table','name':'P'}\ndef get(limit=2):\n    return {'rows': [{'n': i} for i in range(5)], 'summary': 'ok'}\n"
    )
    meta = parse("provider.py", path.read_bytes())["meta"]
    result = read_python(str(path), meta, params={"limit": 5}, max_rows=2)
    assert result["rows"] == [{"n": 0}, {"n": 1}]
    assert result["truncated"] is True


def test_python_provider_error_is_near_cause(tmp_path):
    path = tmp_path / "provider.py"
    path.write_text("def get():\n    raise ValueError('bad query')\n")
    with pytest.raises(RuntimeError, match="bad query"):
        read_python(str(path), {"id": "p"})


def test_resource_refs_reject_zero_revision():
    with pytest.raises(ValueError, match="invalid factbase revision"):
        ref("p", 0)
    with pytest.raises(ValueError, match="invalid factbase revision"):
        parse_ref("factbase://p#0")
    assert parse_ref(ref("p", 3)) == ("p", 3)
