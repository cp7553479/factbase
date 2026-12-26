"""Round-trip guarantees for file hits, disposable indexing and page windows."""


import pytest
from factbase_cli import Factbase


@pytest.fixture
def kb(tmp_path):
    project = Factbase(tmp_path)
    project.init()
    return project


def test_builtin_is_a_valid_instance_template(kb):
    kb.write({"value": "hello"}, id="foo", rdfs_label="foo", rdf_type="custom")
    folder = kb.root / ".factbase/templates/output"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "builtin.md").write_text("selected {{rdfs:label}}")
    assert kb.present("foo", template="builtin", view="table")["text"] == "selected foo"
    assert (
        "selected"
        not in Factbase(kb.root, safe=True).present("foo", view="table")["text"]
    )
    with pytest.raises(ValueError):
        Factbase(kb.root, safe=True).present("foo", template="builtin")
