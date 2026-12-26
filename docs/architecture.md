# Factbase architecture

[中文](architecture_CN.md) · [Operation contract](../references/sdk/api-reference.md) · [SDK](../references/sdk/README.md)

Factbase binds project files to stable node IDs. A node can also hold a structured record. A directed relation connects two live IDs through a predicate. The CLI and Python SDK use the same `Factbase` operations.

## State and identity

| State | Owner | Lifetime |
| --- | --- | --- |
| Markdown header and body, Python declaration and code | Project files | Edited in place, optionally tracked with Git |
| Node metadata, content, file hashes and reference pins | `Store` in `.factbase/facts.sqlite` | Append-only revisions, including deletion tombstones |
| Authored subject, predicate and object triples | RDFLib `Graph` on the same SQLite connection | Current set, changed by `add` and `remove` |
| Node heads, path and alias lookup, mention and reference indexes, full-text and optional vector indexes | Projections | Derived lookup data |

Keep the database with the files. A new scan of the files cannot recover the graph, records or node history. The Store requires SQLite `user_version` 9. The unique `nodes.path` index holds filesystem matching keys. Schema 8 stored whole-node references under other names, so the Store refuses to open it before recovery or writes. [`scripts/migrate_references.py`](../references/sdk/references.md#迁移旧版项目) converts a schema 8 database once into a new file and keeps the original. The Store never migrates a database it opens.

`Entity` represents a node in Python. `ObjectRef` identifies a node and can pin a revision. Use `factbase://ID#REV` for a fixed reference. Names, aliases, paths and provider parameters do not change identity. The node content hash describes normalized content. The separate SHA-256 covers the exact file bytes.

## In-place registration

`register` accepts a canonical project-relative Markdown file or a Python file with a literal `FACTBASE_ENTITY` declaration. A directory requires `--recursive`. Scanning skips ordinary helper scripts, runtime directories and symlinks. A missing or invalid declaration on a registered Python entity aborts the batch.

The registration operation reads the file, parses its metadata without executing code, matches its declared or requested ID to the path owner, and plans the node. A new path without an ID uses the file stem. Each revision keeps the filesystem's spelling of the path. The path index follows the directory's case rules. A different ID cannot claim the same path.

Markdown front matter and `FACTBASE_ENTITY` accept `type` and reject a top-level `kind`, even with an override. The `type` argument overrides the declaration for one registration. Both require an exact type ID. When the node itself or another ordinary node uses the ID `entity`, an explicit `entity` fails. Omitting both the argument and the declaration lets the default resolve to `type:entity`.

An explicit `expected` requires that revision, with zero reserved for creation. Otherwise the write uses the state locked by `BEGIN IMMEDIATE`. Unchanged bytes, effective type ID and metadata keep both the node revision and its pinned type revision. Passing back the resolved ID and then omitting it has no effect as long as both choices resolve to the same ID. The Store checks the original bytes before commit and never rewrites a file during registration.

`Store.plan` checks each node's ID, path, type, revision and local ontology requirements. It plans missing types with the node, holds the root type to its own definition and reserves paths for the transaction. For a directory, `Store.plan_batch` resolves declared types and their parents before dependent entities. Files share a single plan for each missing type.

Registration plans the complete input before policy hooks and middleware. An ordinary `write` validates inside middleware. An extension that extracts a field runs after planning. Its final value is checked against its type. Nested writes share the session, so a new type can be reused and a conflicting revision invalidates the pending plan. After callbacks, the dispatcher compares every returned revision with its session head, including when an extension returns a registration result unchanged. Editing or deleting any member aborts the whole batch.

## The graph

`Store.session` supplies `store.graph`, an RDFLib `Graph` backed by `persistence.triples.SQLite`. Each term is a `URIRef` derived from its Factbase ID. Use `uri(id)` to bind a term, `None` to match any term, and `key(term)` to return an ID. For traversal, `reasoning.graph.authored(store, subject=..., predicate=..., object=...)` yields matching edges. The SQLite adapter returns no authored triples in a historical view. This applies to all four graph queries, including nested calls.

The `triples` primary key enforces set membership in subject, predicate, object order. Two covering indexes start with predicate and object respectively. A filtered read or removal binds its positions in SQL. The `triples` operation reads matches through `Graph.triples`. A `distinct` position reads the unique IDs at that position from the table, and `distinct predicate` adds the distinct endpoint counts of each listed predicate. Pages consume one extra result to determine `truncated` and `next_offset`. Deep offsets still require iterating earlier matches.

Extension policies and predicate nodes both constrain the endpoints. Each required domain or range ID must appear in the endpoint's pinned type and ancestor IDs. A matching display name cannot satisfy the constraint. Writes and `check` use the same rules.

Graph membership is independent of file registration. Remove incoming and outgoing triples before deleting a node. A triple has no separate ID, revision, payload or endpoint pin. Keep dated claims, amounts, confidence and references on a node, then connect its ID to other nodes. Body mentions, whole-node references and schema references are computed for traversal. They do not enter the authored graph.

## Transaction boundary

1. Core methods and local extension commands provide an `OperationSpec` with the handler, parameters, mode and description used by dispatch, schema and CLI. `write` is derived from the mode.
2. Dispatch opens one SQLite session. Current IDs and paths use indexed lookups. `Heads.live` resolves an optional ID without iterating other rows. Alias lookup uses the alias index. Exact display-name lookup scans the node table. Historical reads select revisions at the requested cutoff without refreshing providers.
3. `Store.commit` appends changed node revisions, reads back the inserted payload and updates the lookup and text indexes. Managed Markdown edits use staging, atomic replacement and a recovery journal. RDFLib uses the session connection for every graph mutation.
4. Writes check affected constraints and stop at the first violation. `check` performs a full integrity audit and collects independent diagnostics. A nested write failure aborts the outer transaction even when caught. Only the session commits. A failed post-commit callback raises `CommittedError` with the committed result.

The implementation lives under `fb-cli/src/factbase_cli/`. `runtime/` owns dispatch, `operations/` owns application behavior, `store.py` and `persistence/` own storage, `reasoning/` owns validation and traversal, `projections/` owns retrieval and presentation, and `integrations/` handles documents, Python providers and templates.

## Read and extension boundaries

`ls` browses directories. [`find`](../references/retrieval/retrieval-projections.md) ranks active field chunks and searches text for nodes without eligible vectors. Embedding runs after commit, outside the write lock. A phrase hit carries the winning snippet and coordinates. `read --view types` projects the pinned definitions used for validation.

A node hit includes metadata, custom properties and one independent edge page. The projection reads outgoing triples by subject, then incoming triples by object, skipping duplicate loops. `triples` separates matching `items` from endpoint `nodes`, and `distinct` returns the IDs at one position. `trace` traverses breadth first and `path` returns a shortest route.

Only a live `read` runs a Python entity. It validates the parameter object and budgets before passing verified bytes to a child process. Raw, historical and excerpt reads keep the entity inactive. Safe mode refuses execution. See [Python entities](../references/entities/python-entities.md).

Local extensions run with local permissions. A reference records which source revision a claim rests on, while source assessment belongs to the consuming project. External inference and hosted HTTP, MCP, SPARQL, OWL and SHACL services remain outside the core.

The CLI handles [`serve`](../references/projects/web-server.md) before opening a project. It mounts each registered FastAPI application under its own URL prefix. The project owns its pages and SDK calls.
