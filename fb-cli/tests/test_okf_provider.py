import pytest

from factbase_cli.integrations.okf import parse_ref, ref


def test_resource_refs_reject_zero_revision():
    with pytest.raises(ValueError, match="invalid factbase revision"):
        ref("p", 0)
    with pytest.raises(ValueError, match="invalid factbase revision"):
        parse_ref("factbase://p#0")
    assert parse_ref(ref("p", 3)) == ("p", 3)
