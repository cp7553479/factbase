# Python SDK quick start

[中文入口](README_CN.md) · [Public operation parameters](api-reference.md#public-operations) · [Agent workflow](../../SKILL.md#workflow)

Follow the [installation guide](../../README.md#install) with Python 3.11 or later. Save a complete example as a script and run it with the interpreter that has `fb-cli` installed. Each example creates and cleans up its own temporary project.

```python
from tempfile import TemporaryDirectory
from factbase_cli import Factbase

with TemporaryDirectory(prefix="Factbase demo ") as root:
    kb = Factbase(root)
    note = kb.write({"value": {"color": "red"}}, id="card", rdfs_label="Swatch", rdf_type="sample").entity
    print(kb.read(note.id, rev=note.rev).entity.value["color"])
```

This prints `red`. Use `.entity` on the `KnowledgeResult` returned by a node write or a stored whole-node read. The example pins the revision returned by the write. An ID alone selects the current revision. Confirm the root of an existing project first, since constructing `Factbase(root)` can create storage.

## Choose a task

The following guides are in Chinese, with standalone Python examples.

- [Open a project and discover capabilities](project.md) covers initialization, schema inspection and loading trusted extensions.
- [Write and revise entities](writing.md) covers registration, the single `write` operation, revision checks, targeted edits and deletion.
- [Find and read entities](reading.md) covers directories, aliases, field filters, paging, pinned types and live Python results.
- [Query directed relations and references](relations.md) covers triple patterns, distinct endpoints, shortest paths, traversal, Markdown mentions and whole-node references.
- [Reference sources and audit a project](references.md) covers reference notes, source locators, pinned revisions, revision history, integrity checks and the migration of a schema 8 or 9 project.

## Shared service and adapters

The SDK and CLI share operation specifications, project files and `.factbase/facts.sqlite`. Each public operation is one CLI command and one Python method of the same name with the same parameters, defaults, results and errors; see the [operation reference](api-reference.md). Back up both files and database to preserve revisions, structured records and the current graph.

Extensions use `tx.call` on the same connection and transaction. Nested reads inherit the snapshot. A failed nested write aborts the transaction even if caught. Return the registration result directly to preserve post-callback revision checks for the full batch. A `CommittedError` means persistence succeeded. Inspect its `.result` and `.errors` before retrying. See [architecture](../../docs/architecture.md).

HTTP and MCP hosts reuse the application service and own transport, authentication, authorization, lifecycle and deployment. Preserve operation identity, revision checks, budgets, absent fields, paging diagnostics and committed read-back semantics. See [extensions and adapters](extensions-and-adapters.md), [web server](../projects/web-server.md) and the [semantic contract](../../docs/semantic-contract.md).
