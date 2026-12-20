# 对象与内容 SDK

从 `factbase` 导入公开接口。用 `Project.get` 取原始对象；`Project.read` 按快照计算，`context` 记录结果和组件版本。写回原始对象时保留 `id` 和 `rev`。

```python
from dataclasses import replace
from decimal import Decimal
from factbase_cli import Entity, ObjectRef, Project, Relation

kb = Project('.')
kb.save(Entity('甲', 'person', '甲', id='a'))
kb.save(Entity('乙', 'company', '乙', id='b'))
stake = kb.save(Relation('stake', 'holding', ObjectRef('a', 1), ObjectRef('b'),
                         {'share': Decimal('0.125')})).entity
kb.save(replace(stake, content={'share': Decimal('0.20')}))
assert kb.eval('@stake#1.share * 100')['value'] == '12.500'
```

`ObjectRef(id)` 跟随快照，`ObjectRef(id, rev)` 固定修订。两端都能指向关系。`evidence` 接受证据 ID 或 ObjectRef 序列，写入时固定版本。证据用 `source`、`field`、`quote`、`offset` 定位关系内容。

## 领域规则

在 `.factbase/app.py` 声明谓词。用 `category` 区分 `semantic`、`reference` 和 `dependency`；用 `origin` 区分显式写入与自动提取。

```python
from factbase_cli import Application

app = Application()
app.relation('holding', domain='person', range='company', max_out=1, impact=True)
app.relation('inside', acyclic=True, transitive=True)
app.relation('near', symmetric=True)
app.relation('role', inverse='staff')
```

`max_out`、`max_in` 计算有效期重叠的边数。`valid_from` 含起点，`valid_to` 不含终点，使用日期或带时区的时间。`infer` 按需推导，不新增修订；用 `budget` 限制遍历，核对 `path`、`missing` 和 `truncated`。`impact=True` 反向跟踪动态依赖和声明传播的谓词。动态依赖和声明无环的谓词在提交前检查。

## 内容协议

用 `obj.value` 取原生值。文本、整数、布尔、Decimal、日期时间、集合、列表和记录可直接传入。`Content(text, format='markdown')` 存在库内，`Content(text, path='note.md')` 管理文件，`Content(expression='@stake.share * 100')` 保存公式。二进制文件用 `Project.resource` 登记。嵌套 Decimal 和时间编码为字符串，集合编码为有序数组；需要恢复嵌套类型时声明编码器。

在同一个 `.factbase/app.py` 继续注册：

```python
@app.codec('point', version='1')
class Point:
    encode = staticmethod(list)
    decode = staticmethod(tuple)
    render = staticmethod(str)

    @staticmethod
    def validate(raw):
        if len(raw) != 2:
            raise ValueError('coordinates')
```

用 `kb.encode('point', (2, 3))` 构造 Content，`kb.decode(obj.content)` 恢复对象。`encode` 返回可移植值；`validate(raw)` 和 `dependencies(raw)` 接收编码数据，后者返回 ObjectRef 序列。`render(native)` 返回展示文本，`compute(native)` 返回可移植结果。安全模式用 `get` 读取编码数据。

用 `Registry` 组合组件，按注册顺序执行。写命令调用 `tx.call('relate', ...)` 或 `tx.put` 共享事务。`before_commit` 拒绝时回滚；`after_commit` 异常时读取 `CommittedError.result` 并按 ID 核对，单独处理通知。
