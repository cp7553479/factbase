
import pytest

from factbase_cli import Factbase


@pytest.fixture
def project(tmp_path):
    p = Factbase(tmp_path / "kb", actor="batch-e")
    p.init()
    return p








