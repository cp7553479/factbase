import json
from dataclasses import replace

import pytest

from factbase_cli import Entity, Factbase, KnowledgeResult, fingerprint, trust


@pytest.fixture
def kb(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    project = Factbase(tmp_path / "one")
    project.init()
    return project


def test_public_results_and_readback(kb):
    first = kb.save(Entity("paper", "note", "hello", id="item"))
    second = kb.save(replace(first.entity, content="world"))
    assert second == Factbase(kb.root).get("item") == kb.read("item")
    assert second.entity.content.value == "world"
    assert first.entity.rev == 1 and second.entity.rev == 2
    with pytest.raises(TypeError):
        second["data"]
    for entry in (first, second, kb.get("item"), kb.read("item")):
        assert isinstance(entry, KnowledgeResult) and not hasattr(entry, "_row")
        assert set(entry.to_dict()) == {
            "entity",
            "relations",
            "entities",
            "provenance",
            "context",
            "diagnostics",
        }
    for result in (
        kb.query(),
        kb.search("world"),
        kb.log("item"),
        kb.describe("item"),
        kb.diff("item", 1, 2),
    ):
        for field in ("sha256", "seq", "header", "parents", "data", "meta", "type_rev"):
            assert f'"{field}"' not in json.dumps(result)
    assert kb.read("item", diagnostics=True).diagnostics["storage"]["seq"] > 0
    for op in (
        lambda: kb.save(first.entity),
        lambda: kb.update("item", 1, {"data": {"value": 3}}),
    ):
        with pytest.raises(ValueError, match="conflict"):
            op()
    assert Factbase(kb.root).read("item") == second


@pytest.mark.parametrize(
    "options",
    [{}, {"expected": 1}, {"expected": None}, {"expected": True}, {"expected": 2.0}],
)
def test_every_single_write_checks_revision(kb, options):
    kb.put("a", "entity", {"value": "first", "path": "a.md"}, id="a")
    result = kb.update("a", 1, {"body": "second"})
    assert result.entity.rev == 2
    original = (kb.root / "a.md").read_bytes()
    for op in (
        lambda: kb.put("a", "entity", {"value": "bad", "path": "a.md"}, id="a", **options),
        lambda: kb.put("bad", "note", {"value": "lost"}, id="a", **options),
        lambda: kb.restore("a", 1, **options),
        lambda: kb.delete("a", **options),
    ):
        with pytest.raises(ValueError, match="expected revision|revision conflict"):
            op()
        assert Factbase(kb.root).get("a") == result
        assert (kb.root / "a.md").read_bytes() == original
    deleted = kb.delete("a", expected=2)
    assert deleted.context["deleted"] and deleted.entity.rev == 3
    with pytest.raises(ValueError):
        kb.restore("a", **options)
    assert not (kb.root / "a.md").exists() and kb.log("a")[-1]["deleted"]
    assert kb.restore("a", expected=3) == Factbase(kb.root).get("a")
    assert kb.restore("a", 1, expected=4).entity.content.value == "first"
    assert (kb.root / "a.md").read_text().endswith("first")




APP = """from factbase_cli import Application
from .helpers import transform
import labels
app=Application()
app.function('scale')(transform)
@app.view('badge')
def badge(result):
    return [{'label':labels.LABEL}]
@app.command('overwrite',write=True)
def overwrite(tx):
    return tx.call('put',name='f',type='formula',id='f',content={'expression':'999'})
"""


def setup_app(p, op, label):
    folder = p.root / ".factbase"
    (folder / "app.py").write_text(APP)
    package = folder / "helpers"
    package.mkdir()
    (package / "__init__.py").write_text("from .impl import transform")
    helper = package / "impl.py"
    helper.write_text(f"def transform(x): return x.combine({op!r},x)")
    (p.root / "labels.py").write_text(f"LABEL={label!r}")
    trust(p.root, fingerprint(p.root))
    p.put("formula", "formula", {"expression": "scale(3)"}, id="f")
    p.snapshot("before")
    return helper


def test_local_python_tree_isolation_and_log(kb):
    helper = setup_app(kb, "+", "one")
    other = Factbase(kb.root.parent / "two")
    other.init()
    setup_app(other, "-", "two")
    assert (
        kb.read("f").context["value"] == "6" and other.read("f").context["value"] == "0"
    )
    assert kb.read("f", view="badge").rows == [{"label": "one"}]
    assert other.read("f", view="badge").rows == [{"label": "two"}]
    with pytest.raises(ValueError, match="revision conflict"):
        kb.call("overwrite")
    assert kb.get("f").entity.rev == 1
    old = fingerprint(kb.root)
    helper.write_text(helper.read_text().replace("'+'", "'-'"))
    assert fingerprint(kb.root) != old and "overwrite" not in kb.schema()
    with pytest.raises(ValueError, match="fingerprint changed"):
        trust(kb.root, old)
    with pytest.raises(ValueError, match="historical component unavailable"):
        kb.read("f", rev=1)
    trust(kb.root, fingerprint(kb.root))
    assert kb.read("f").context["value"] == "0"
    for options in ({"as_of": "before"}, {"rev": 1}):
        with pytest.raises(ValueError, match="historical component unavailable"):
            kb.read("f", **options)
    with pytest.raises(ValueError, match="view:badge"):
        kb.read("f", view="badge", as_of="before", raw=True)
    (kb.root / "labels.py").write_text("LABEL='new'")
    assert "overwrite" not in kb.schema() and "overwrite" in other.schema()
    trust(kb.root, fingerprint(kb.root))
    assert kb.read("f", view="badge").rows == [{"label": "new"}]
    assert Factbase(kb.root, safe=True).get("f").entity.content.expression == "scale(3)"


def test_lazy_import_and_optional_command(kb):
    (kb.root / ".factbase/app.py").write_text(
        "from factbase_cli import Application\napp = Application()\n"
        "@app.command('greet')\ndef greet(tx, name: None | str = None):\n"
        "    from 标题 import label\n    return name or label\n"
    )
    helper = kb.root / "标题.py"
    helper.write_text("label = '标题'")
    trust(kb.root, fingerprint(kb.root))
    assert kb.schema()["greet"]["parameters"]["name"]["type"] == "str"
    assert kb.call("greet") == "标题"
    helper.write_text("label = '更正'")
    assert "greet" not in kb.schema()


def test_optional_fields_and_calculation_boundary(kb):
    kb.put("调查", "type", {"value": {"fields": {"备注": {"type": "text"}, "金额": {"type": "decimal"}}, "required": ["金额"]}}, id="调查")
    data = {
        "备注": None,
        "金额": "0.10",
        "aliases": ["现场 调查"],
        "q": "哪个部门？",
        "unit": "部门",
        "value": "研发",
    }
    kb.put("样本", "调查", {"value": data}, id="样本")
    assert kb.resolve("现场 调查")[0]["id"] == "样本"
    assert kb.get("样本").entity.value["备注"] is None
    with pytest.raises(ValueError, match="qualifiers"):
        kb.eval("@样本.value")
    for change in ({"备注": False}, {"金额": None}, {"金额": "无"}, {"aliases": [""]}):
        with pytest.raises(ValueError):
            kb.put("样本", "调查", {"value": data | change}, id="样本", expected=1)
    assert kb.get("样本").entity.rev == 1
    with pytest.raises(ValueError, match="float"):
        kb.save(Entity("浮点", "数值", 0.1))
    with pytest.raises(ValueError, match="invalid object ID"):
        kb.put("空", "记录", {"value": True}, id="")


