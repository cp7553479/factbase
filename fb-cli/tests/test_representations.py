
import pytest

from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    project = Factbase(tmp_path / "one")
    project.init()
    return project




