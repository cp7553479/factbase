# Python SDK reference

[中文版本 / Chinese version](sdk_CN.md) · [Semantic contract](../docs/semantic-contract.md)

`fb-cli` provides the `factbase_cli` package. CLI operations and SDK calls share the `Factbase` application service. `@operation` methods define the public operation surface. `Factbase.get` returns stored objects; `Factbase.read` renders a snapshot. Writes preserve `id` and use `rev` for optimistic concurrency.

## Core objects

```python
from decimal import Decimal
from factbase_cli import Entity, ObjectRef, Factbase, Relation

kb = Factbase(".")
kb.init()
kb.save(Entity("Alice", "person", "Alice", id="a"))
kb.save(Entity("Acme", "company", "Acme", id="b"))
relation = kb.save(
    Relation(
        "stake",
        "holding",
        ObjectRef("a", 1),
        ObjectRef("b"),
        {"share": Decimal("0.125")},
    )
).entity
print(relation.id, relation.rev)
```

`ObjectRef(id)` follows the snapshot; `ObjectRef(id, rev)` fixes a revision. Relations, evidence, and content hashes are distinct. Entity `content_hash` covers normalized knowledge content; a file resource's `sha256` covers original bytes. `float` is rejected for exact values.

## Search, views, and disclosure

`Factbase.search(phrase, fuzzy=False)` matches name, ID, path, and body case-insensitively; fuzzy matching is opt-in. `discover`, `view_schema`, and `view_query` expose bounded read-only `summary`, `entity`, and `relation` views. Lists contain existing short fields (`name`, optional `summary`, `id`, `type`, `ref`) and omit absent fields and long bodies. Use `read` or `fetch` for explicit deep reads.

OKF scans `.md` and `.py` together. Markdown needs YAML `type`; Python needs a literal `FACTBASE_ENTITY` or `ENTITY` mapping with an `id`. AST scanning never executes Python. Stable references use `factbase://ID#REV`.

## Rules, content, and extensions

Applications can register types, predicates, codecs, validators, renderers, views, and transaction hooks. Extensions live in `.factbase/app.py`, run with current user permissions, and are not a sandbox. Review code, run `fingerprint`, then `trust DIGEST`; source changes invalidate trust. `--safe` skips extensions.

`Factbase.resource` registers files with MIME, representation kind, byte hash, locator, and optional `derived_from`; `fetch` reads bytes subject to `max_bytes`. `semantic-search` is optional budgeted candidate recall and never writes facts. `connector-describe` and `connector-query` are read-only bounded projections; results are not persisted automatically.

`observe` stores original observations with explicit time/provenance fields; `derive_observation` stores FEL-derived observations separately. `as_of` selects a revision or snapshot and is not `valid_time`. `rdf_export` returns bounded Turtle plus `namespace`, `triple_count`, and `losses`; use RDFLib, Jena, or pySHACL for full parsing, validation, inference, or SPARQL.

For exact signatures, use `factbase schema --json` and the relevant `--help`; this reference intentionally documents stable boundaries rather than duplicating generated schema.