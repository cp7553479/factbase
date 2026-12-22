# Python SDK, application service, and adapter boundaries

[中文版本 / Chinese version](sdk_CN.md) · [Semantic contract](../docs/semantic-contract.md)

This reference describes the implemented Python SDK and the shared application boundary. It does not promise an HTTP or MCP server: those are host/plugin directions described at the end.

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
    Relation("stake", "holding", ObjectRef("a", 1), ObjectRef("b"),
             {"share": Decimal("0.125")})
).entity
print(relation.id, relation.rev)
```

The SDK can create and version entities, relations, observations, documents, resources, and evidence; read objects and rendered snapshots; search and discover bounded projections; inspect history, diffs, snapshots, dependencies, and diagnostics; evaluate/render FEL; run bounded graph/RDF operations; and query read-only Connector projections. Optional semantic search returns budgeted candidates and never writes facts. `resource` registers a file and `fetch` reads hash-verified bytes subject to `max_bytes`.

The important semantics are:

- `Factbase.get` returns a stored object. `Factbase.read` reads/render a snapshot and supports explicit deep reads.
- Writes preserve the object `id` and use `rev`/expected revision for optimistic concurrency. Read back the committed revision after a write.
- `ObjectRef(id)` follows the selected snapshot; `ObjectRef(id, rev)` fixes a revision. `as_of` selects a revision or snapshot; it is not observation `valid_time`.
- Entity `content_hash` covers normalized knowledge content. A file resource `sha256` covers original bytes. Exact values use `Decimal`; `float` is rejected.
- Search is exact by default; `fuzzy=True` is opt-in. `discover`, `view_schema`, and `view_query` are bounded read-only views. Compact results contain existing short fields (`name`, optional `summary`, `id`, `type`, `ref`); absent fields stay absent and long bodies require `read`/`fetch`.
- OKF scans `.md` and `.py` metadata without executing Python. Markdown needs YAML `type`; Python needs a literal `FACTBASE_ENTITY` or `ENTITY` mapping with an `id`. Stable references use `factbase://ID#REV`.
- `observe` stores original observations; `derive_observation` stores FEL-derived observations separately. Connector results are bounded projections and are not persisted automatically. `rdf_export` is bounded Turtle with loss reporting, not a full RDF/OWL/SHACL/SPARQL engine.

## The operation contract

The public operation surface is defined by methods marked `@operation` on `Factbase`. The CLI and SDK dispatch through these same operation specifications; do not infer a second API from examples or from an adapter's argument spelling.

Use the installed checkout as the authority for exact names, parameters, defaults, modes, and JSON shapes:

```sh
$FB schema --json
$FB <operation> --help
```

`schema --json` is the machine-readable inventory. The relevant `--help` output is the argument-level contract. The source implementation in `fb-cli/src/factbase_cli/factbase.py` is the behavior authority when documentation needs to explain a boundary. Keep returned bounded diagnostics such as `limit`, `offset`, `next_offset`, `budget`, `truncated`, `missing`, and `unindexed` visible to callers; do not claim completeness without checking them.

## Shared application service and adapters

`Factbase`/dispatch is the single application boundary over the Store, revisions, snapshots, file registration, indexes, and transaction/read-back rules. Entity and relation objects remain domain objects; observations, evidence, resources, views, and bounded reasoning are operations over that same model. A CLI command and a Python call are two adapters over this service, not two independently defined domain models or transaction systems.

An adapter may translate input and serialize output, but it must preserve operation identity, revision/concurrency checks, explicit budgets, progressive disclosure, absent-field behavior, bounded diagnostics, and committed-write/read-back semantics. It must not invent placeholders, silently fetch URLs, turn Connector rows/vector candidates/formula results into original facts, or add a parallel persistence/truth layer.

Extensions in `.factbase/app.py` run with current process permissions and are not sandboxed. Review code, run `fingerprint`, then `trust DIGEST`; source changes invalidate trust. `--safe` skips extensions.

## HTTP and MCP boundary

There is no hosted HTTP service, MCP server, network API, authentication layer, process launcher, health checker, federation, or Postgres backend in the current repository. A plugin manifest with `kind: http` or `kind: mcp` only validates and stores a declaration in `.factbase/plugins.json`; registration does not install, start, authenticate, or check that service. Supported manifest transports are declarations (`stdio` and `http`), not proof that a transport is implemented.

HTTP/MCP are therefore future host adapters or plugin directions. If a host adds one, it should expose the existing operation specifications and call the same application service, preserving the SDK/CLI semantics above. The host remains responsible for transport, authentication, lifecycle, permissions, serialization policy, and deployment. Do not document endpoints, MCP tools, schemas, or availability until an implementation and tests exist.

For the semantic model and non-goals, see [Semantic contract](../docs/semantic-contract.md) and [architecture](../docs/architecture.md).
