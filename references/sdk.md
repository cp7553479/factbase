# 对象与内容 SDK

跨模块语义契约（包括 Resource/Representation、Revision、Connector 只读边界、Provenance、API 分层和验收矩阵）见 [docs/semantic-contract.md](../docs/semantic-contract.md)。

`fb-cli` 同时是 Python 包 `factbase_cli`，CLI 和它共用同一个 `Project` 操作层：带 `@operation` 的方法既是子命令也是 Python 方法。HTTP API 和 MCP（若由宿主提供）必须作为薄适配器复用同一 Application Service，不得复制写入、查询、预算或错误语义。用 `Project.get` 取原始对象；`Project.read` 按快照计算，`context` 记录结果和组件版本。写回原始对象时保留 `id` 和 `rev`。

`Project.search(phrase, fuzzy=False)` 默认按名称、ID、路径和正文做不区分大小写的精确匹配；传入 `fuzzy=True` 才启用词级模糊匹配。CLI 对应 `search PHRASE --fuzzy`，省略开关时行为不变。

OKF bundles scan `.md` and `.py` together. Markdown is an entity only when its YAML has `type`; `index.md` and `log.md` retain their special document kinds. Python is indexed only when it contains a literal `FACTBASE_ENTITY` (or `ENTITY`) mapping with an `id`; helper modules are ignored. Metadata is read with the AST and never executes code. Search refs use `factbase://ID#REV`; local file URLs are not part of the Agent contract.

`factbase_cli.contracts` 提供离线 `ConnectorRegistry.read` 与 `ReviewRecord.to_dict/from_dict`；review 的 `target` 必填，可固定 `revision`，不改变 search 的摘要边界。

`Project.discover(phrase="", view="summary", kind=None, offset=0, limit=50, budget=500)`、`Project.view_schema(view="summary")` 和 `Project.view_query(view="summary", where=None, kind=None, offset=0, limit=50, depth=0, budget=500)` 提供 bounded ontology view discovery。CLI 命令分别是 `discover`、`view-schema` 和 `view-query`，不是 `view`。内置视图是只读的 `summary`、`entity`、`relation`：schema 明确列出 fields/relations allowlist，列表默认只含 `name`、可选 `summary`、`id`、`type`、`ref`，relation 才含 `source`/`target`；不会复制事实、创建 revision、读取长正文或附件。

搜索结果是渐进式披露的摘要投影：每项返回存在的 `name`、可选 `summary`、稳定 `id`/`type`/`ref`（及路径等定位信息），缺失或空字段省略，不包含长正文；用 `Project.read`/`read ID` 选定单实体后再读取具体内容。载体通过 `Content` 与可注册 codec/handler 的统一协议表示，不限制为特定文件类型。

标准映射保持轻量但属于核心语义：资源、实体、关系可映射 RDF 资源/三元组，类型、属性和有限谓词声明映射 RDFS/OWL，domain/range 等约束可由 `check` 使用，谓词约束可导出为 SHACL，检索操作提供受限 SPARQL 风格查找；`rdf-export` 保留 namespace、revision 与 losses。SDK 不实现完整推理、SHACL 验证或 SPARQL 引擎，可接入 RDFLib/Jena/pySHACL 等标准工具，也不要求重量级依赖；文件资源仍保留原始 Markdown、PDF、图片或其他二进制及独立 `sha256`。

```python
from dataclasses import replace
from decimal import Decimal
from factbase_cli import Entity, ObjectRef, Project, Relation

kb = Project('.')
kb.init()
kb.save(Entity('甲', 'person', '甲', id='a'))
kb.save(Entity('乙', 'company', '乙', id='b'))
stake = kb.save(Relation('stake', 'holding', ObjectRef('a', 1), ObjectRef('b'),
                         {'share': Decimal('0.125')})).entity
kb.save(replace(stake, content={'share': Decimal('0.20')}))
assert kb.eval('@stake#1.share * 100')['value'] == '12.500'
```

实体和关系对象提供稳定的 `content_hash`，其规范化输入只包含内容值、表达式、格式和类型；动态关系、端点、证据、修订元数据和文件路径不参与。文件资源的 `sha256` 独立校验文件字节。

`ObjectRef(id)` 跟随快照，`ObjectRef(id, rev)` 固定修订，两端都能指向关系。`evidence` 接受证据 ID 或 ObjectRef 序列，写入时固定版本；证据用 `source`、`field`、`quote`、`offset` 定位关系内容。`save` 按 `entity.rev` 做乐观并发检查，修订不一致抛 `revision conflict`。

## 领域规则

在 `.factbase/app.py` 声明谓词。`category` 区分 `semantic`、`reference` 和 `dependency`；`origin` 区分显式写入与自动提取。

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

用 `obj.value` 取原生值。文本、整数、布尔、Decimal、日期时间、集合、列表和记录可直接传入；`float` 会被拒绝。`Content(text, format='markdown')` 存在库内，`Content(text, path='note.md')` 管理文件，`Content(expression='@stake.share * 100')` 保存公式。二进制文件用 `Project.resource` 登记。

`resource` 对文件表示统一保存 `media_type`（MIME，可选但非法值拒绝）、原始字节 `sha256`、`representation_kind`、可选 `locator` 和 `derived_from`。例如 `kb.resource("scan.pdf", media_type="application/pdf", representation_kind="pdf", locator={"page": 2})`；`fetch` 返回这些元数据及 base64 字节，传 `max_bytes` 可设置读取预算。`search` 不读取附件正文；只有 `read`/`fetch` 才深读载体。`derived_from` 可写原件 ID（或含 `id`/`rev` 的引用），用于保留派生链和原件修订绑定。嵌套 Decimal 和时间编码为字符串，集合编码为有序数组；需要恢复嵌套类型时声明编码器。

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

## 组件与事务

`Application` 可注册的组件：`type`、`function`、`aggregate`、`command`（`write=True` 声明写操作）、`view`、`renderer`、`validator`、`content`、`parser`、`predicate`、`codec`、`middleware`、`before_commit`、`after_commit`。名称不能与内置重名，替换内置用 `replace=True`。`Registry` 组合组件，按注册顺序执行。

写命令调用 `tx.call('relate', ...)` 或 `tx.put` 共享事务。`before_commit` 拒绝时回滚；`after_commit` 异常时读取 `CommittedError.result` 并按 ID 核对，单独处理通知。

## 信任

扩展以当前用户权限运行，不是沙箱。审阅 `.factbase/app.py` 及其静态导入的项目内 Python 源码后，在项目目录运行 `factbase fingerprint`，再用 `factbase trust DIGEST` 启用；源码改动后信任失效，重新核对后再信任。`factbase --safe` 跳过全部扩展。
# Dynamic observation metadata

`Project.observe(...)` accepts the optional fields `valid_time`, `observed`, `collected`, `fetched`, `state`, `superseded_by`, and `dependencies`. `valid_time` is an object with `type: "instant"` and `at`, or `type: "interval"` with `start` and `end`; timestamps normalize to UTC. Invalid timestamps and unsupported states are rejected at the write boundary.

`as_of` on `read`, `search`, and other reads selects an immutable revision/snapshot; it is distinct from `valid_time`. Dynamic state is descriptive and does not trigger network access, refresh, conflict resolution, or dependency recomputation.

## Financial observations

Use `observe` for an original financial fact. The value is a Decimal string and the subject, metric, period, currency, and unit are required; omitted optional provenance fields remain omitted. Use `derive_observation` for an FEL expression so the result remains a `DerivedObservation` rather than an original `Observation`.

```python
raw = kb.observe(
    "Acme FY2024 revenue", "Acme Corp", "revenue", "1250.000000",
    {"type": "interval", "start": "2024-01-01", "end": "2024-12-31"},
    "USD", "million", quality_status="verified",
)
derived = kb.derive_observation("Revenue estimate", "1 + 2", unit="million")
assert raw.entity.type == "Observation"
assert derived.entity.type == "DerivedObservation"
```
# RDF export

`Project.rdf_export(namespace=..., include_body=False)` returns a dictionary with `turtle`, `namespace`, `triple_count`, and field-level `losses`. The operation is read-only and intentionally implements only Factbase's bounded Turtle mapping; use a dedicated RDF/SHACL engine for parsing, validation, inference, or SPARQL.
