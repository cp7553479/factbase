# Python SDK, application service, and adapter boundaries

[中文版本 / Chinese version](sdk_CN.md) · [Semantic contract](../docs/semantic-contract.md)

This reference describes the implemented Python SDK and the shared application boundary. It does not promise an HTTP or MCP server; those remain host responsibilities.

## Python SDK today

`fb-cli` provides the `factbase_cli` package. Construct `Factbase(project)` for a local project and call `init()` before first use. The SDK works against the same local SQLite/project-file state as the CLI. Its core objects include `Entity`, `Relation`, and `ObjectRef`.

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


The important semantics are:

- Writes preserve the object `id` and use `rev`/expected revision for optimistic concurrency. Read back the committed revision after a write.
- Entity content hashes cover normalized knowledge content and file-backed Markdown is written through the Store. Exact values use `Decimal`; `float` is rejected.
- Search is exact by default; `fuzzy=True` is opt-in. `discover`, `view_schema`, and `view_query` are bounded read-only views. Compact results contain existing short fields (`name`, optional `description`, `summary`, `keywords`, `aliases`, `url`, `id`, `type`, `ref`); absent fields stay absent and long bodies require `read`.
- `register` registers a declared Python entity file and `read(id, params={...})` executes it live in a child process, bounded by `timeout`, `max_rows`, and `max_bytes`; `raw=True`, `rev`, or `as_of` return the stored record without running code. `list` lists one directory level. See [python-entities](python-entities.md).
- Stable references use `factbase://ID#REV`. `cite` records URL or pinned object evidence with a locator and does not fetch URL content.
- `observe` stores original observations; `derive_observation` stores FEL-derived observations separately. Connector results are bounded projections and are not persisted automatically.

## The operation contract

The public operation surface is defined by methods marked `@operation` with the public flag on `Factbase`. The CLI and SDK dispatch through these same operation specifications; do not infer a second API from examples or from an adapter's argument spelling.

Use the installed checkout as the authority for exact names, parameters, defaults, modes, and JSON shapes:

```sh
$FB schema --json
$FB <operation> --help
```

`schema --json` is the machine-readable inventory. The relevant `--help` output is the argument-level contract. The source implementation in `fb-cli/src/factbase_cli/factbase.py` is the behavior authority when documentation needs to explain a boundary. Keep returned bounded diagnostics such as `limit`, `offset`, `next_offset`, `budget`, `truncated`, `missing`, and `unindexed` visible to callers; do not claim completeness without checking them.

## Shared application service and adapters


An adapter may translate input and serialize output, but it must preserve operation identity, revision/concurrency checks, explicit budgets, progressive disclosure, absent-field behavior, bounded diagnostics, and committed-write/read-back semantics. It must not invent placeholders, silently fetch URLs, turn Connector rows/vector candidates/formula results into original facts, or add a parallel persistence/truth layer.

Extensions in `.factbase/app.py` run with current process permissions and are not sandboxed. Review code, run `fingerprint`, then `trust DIGEST`; source changes invalidate trust. `--safe` skips extensions.

## HTTP and MCP boundary

There is no hosted HTTP service, MCP server, network API, authentication layer, process launcher, health checker, federation, or Postgres backend in the current repository.

HTTP/MCP are future host adapters. If a host adds one, it should expose the existing operation specifications and call the same application service, preserving the SDK/CLI semantics above. The host remains responsible for transport, authentication, lifecycle, permissions, serialization policy, and deployment. Do not document endpoints, MCP tools, schemas, or availability until an implementation and tests exist.

For the semantic model and non-goals, see [Semantic contract](../docs/semantic-contract.md) and [architecture](../docs/architecture.md).
