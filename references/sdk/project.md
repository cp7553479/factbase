# 项目初始化与能力发现

[SDK 运行前提与任务导航](README_CN.md) · [安装](../../README_CN.md#安装)

**打开已有库。** 找到包含 `.factbase/facts.sqlite` 的项目根目录，将它的绝对路径传给 `Factbase(root, safe=True)`。构造实例就会确保存储存在，路径填错可能创建空库。已有库无需再调 [`init`](api-reference.md#init)。安全模式跳过项目扩展并禁止实时执行 Python 实体，仍允许写入。

**首次建库。** 选定专用目录后构造实例。下面先查看核心操作，再给临时库添加一个本地命令，用新实例发现并调用它。

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase project ") as root:
    core = Factbase(root, safe=True)
    folder = Path(core.init())
    spec = core.schema()["operations"]["find"]
    print(folder.name, spec["mode"], spec["parameters"]["limit"]["default"])

    (folder / "app.py").write_text('''from factbase_cli import Application
app = Application()

@app.command("hello")
def hello(tx):
    return "hello"
''', encoding="utf-8")
    kb = Factbase(root)
    schema = kb.schema()
    print(schema["operations"]["hello"]["theme"], kb.call("hello"))
    print(schema["versions"])
```

第一行输出 `.factbase read 50`。无参数的 `init()` 返回存储目录的路径字符串。要从[研究项目模板](../../templates/research-project/README.md)补齐文件，按[安装指南](../../README_CN.md#安装)设置 `FB_ROOT` 指向 Skill 根目录，再调 `kb.init(template="research-project")`。结果字典的 `folder` 和 `added` 给出目录与新增文件。只有显式传入 `git=True` 才尝试初始化本地 Git，结果在 `git` 中。

需要从图谱追溯到引用时，用 `kb.init(template="Normal")` 补齐[通用模板 Normal](../../templates/Normal/README.md)。还需要公司、产品等定义时，选用[科技公司模板](../../templates/tech-company/README.md) `kb.init(template="tech-company")`，按指南登记定义。已有页面不会被覆盖。用 CLI [启动页面服务](../projects/web-server.md)。

要用[观测类型模板](../modeling/observation-types.md)，同样设置 `FB_ROOT` 后调用 `kb.init(template="basic-project")`。复制不会登记类型。见[登记类型并写入带引用的金额](references.md)。

## 判断能调用什么

[`schema`](api-reference.md#schema) 返回 `operations`、`ontology`、`codecs` 和 `versions`。`operations` 按操作名给出说明、模式、主题和参数，这里第二行输出 `extension hello`。调用项目命令用 `kb.call(命令名, **参数)`。即使只查能力，普通实例的首次操作也会按当前权限加载 `.factbase/app.py`。确认代码可信后再启用，每个实例只加载一次。更新扩展后重新构造实例。

`ontology` 列出项目根目录 `ontology.ttl` 和已登记节点声明的类及属性。`find` 仅检索已登记或写入的节点。`codecs` 列出编解码器，`versions` 列出组件版本，本例版本表中有 `command:hello`。要查图中实际使用的谓词，改用[关系查询](relations.md)。
