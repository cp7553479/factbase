# Python SDK, application service, and adapter boundaries

[中文版本 / Chinese version](sdk_CN.md) · [Semantic contract](../docs/semantic-contract.md)

This reference describes the Python SDK and the shared application boundary. To host project pages that call the SDK, see [Web server](web-server.md).

## Use the SDK

Follow the [installation guide](../README.md#install), then run this example with `"$PYTHON"` in an empty directory. The SDK and CLI share project files and `.factbase/facts.sqlite`. Use `register` for existing Markdown and declared Python files.

```python
from factbase_cli import Entity, Factbase

kb = Factbase(".")
kb.save(Entity("Alice", "person", "Alice", id="a"))
kb.save(Entity("Acme", "company", "Acme", id="b"))
print(kb.ls("/entities")["items"])
print(kb.add("a", "works_at", "b"))
hit = kb.find("Alice", type="person", edge_limit=1)["items"][0]
print(hit["edges"]["items"])
print(kb.read(hit["ref"]).entity.value)
print(kb.triples(subject="a")["items"])
print(kb.subjects(predicate="works_at", object="b")["items"])
print(kb.predicates(subject="a")["counts"])
print(kb.objects(subject="a", predicate="works_at")["items"])
print(kb.remove(subject="a", predicate="works_at", object="b"))
```

- Use `kb.references("report")` for [body references](markdown-entities.md#body-references) and `direction="in"` for their sources.
- Use `kb.find("quarterly", field="description")` to restrict a search to one field. For `embedding_provider` and `kb.rebuild_index()`, see [vector recall](retrieval-projections.md#vector-recall).
- `find` returns metadata and custom `properties`. Phrase hits also carry `snippet`, `field`, `line` and an optional `page`. The top-level `type` is the effective ID. A different file declaration remains in `properties.type`. `triples`, `subjects` and `objects` return matching `items` and a `nodes` mapping keyed by ID. Each node's `edges` page is independent. Continue with `edge_offset` and `edge_limit`. `read` returns direct `relations` and uses `diagnostics.next_offset`. Use `trace` for multiple hops and `path` for a shortest route. See [retrieval examples](retrieval.md).
- `add` returns the count in `added`, zero for a duplicate. An omitted filter matches any value. The three projections return distinct IDs. Pages default to `limit=50` and allow up to 1000. Use integers for pagination and budgets. Invalid `find` pages fail before candidate selection or embedding. Follow `next_offset` while `truncated` is true. `remove` returns the count in `removed`. **With no filters it clears the graph.**
- `kb.register("notes/report.md")` and `kb.register("entities/sales.py")` return a single `KnowledgeResult`. Use `expected=0` for creation only. A `type` argument applies to that call only. Use an exact type ID in the argument or file declaration. Both file formats reject a top-level `kind`. Only the default `entity` permits [automatic disambiguation](../docs/architecture.md#in-place-registration). `kb.register("entities", recursive=True)["nodes"]` lists the IDs, revisions and paths registered in one transaction.
- `ObjectRef(id, rev)` pins a node revision. Its external form is `factbase://ID#REV`. Historical reads omit the live graph. Put evidence and confidence on claim nodes. Use `Decimal` or decimal strings for exact values.
- `kb.read(id, view="types").rows` returns the pinned definition chain. `find`, `ls`, `read(id, raw=True)` and historical reads never execute Python entities. Only a live `read(id, params=...)` calls a declared `get(context, params)` in a child process. Safe mode refuses execution. See [Python entities](python-entities.md).

## The operation contract

The public operation surface is defined by methods marked `@operation` with the public flag on `Factbase`. The CLI and SDK dispatch through these same operation specifications; do not infer a second API from examples or from an adapter's argument spelling.

Use the installed checkout as the authority for exact names, parameters, defaults, modes, and JSON shapes:

```sh
"$FB" schema --json
"$FB" find --help
```

`schema --json` is the machine-readable inventory. The relevant `--help` output is the argument-level contract. See the [facade](../fb-cli/src/factbase_cli/factbase.py), [operation handlers](../fb-cli/src/factbase_cli/operations/) and [dispatcher](../fb-cli/src/factbase_cli/runtime/dispatch.py) for implementation details. Keep returned bounded diagnostics such as `limit`, `offset`, `next_offset`, `budget`, `truncated`, `missing`, and `unindexed` visible to callers; do not claim completeness without checking them.

## Shared application service and adapters

Node revisions and RDFLib triples share the session connection. Use `tx.call` for nested operations in that transaction. Nested reads inherit the snapshot. A rejected nested write aborts the transaction even if the caller catches the error.

An adapter may translate input and serialize output, but it must preserve operation identity, revision/concurrency checks, explicit budgets, progressive disclosure, absent-field behavior, bounded diagnostics, and committed-write/read-back semantics. It must not invent placeholders, silently fetch URLs, turn vector candidates into original facts, or add a parallel persistence/truth layer.

Return `tx.call("register", path="entities", recursive=True)` directly from a write command to retain the post-callback revision checks for the entire batch.

Extensions in `.factbase/app.py` run with current process permissions and are not sandboxed. The application loads on first use per instance. `--safe` skips extensions.

## HTTP and MCP boundary

A host that exposes operations over HTTP or MCP calls the same application service. The host owns transport, authentication, lifecycle, permissions and deployment. Factbase ships the local CLI and SDK.

For the semantic model and non-goals, see [Semantic contract](../docs/semantic-contract.md) and [architecture](../docs/architecture.md).
