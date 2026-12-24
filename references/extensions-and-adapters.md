# Extensions and adapters

Choose an extension by the work it must do.

| Need | Interface | Execution boundary |
| --- | --- | --- |
| Query a project database on demand | [Python entity](python-entities.md) | A live `read` calls `get(context, params)` in a child process. The project owns its helpers and credentials. |
| Add a command, policy or renderer | `Application` in `.factbase/app.py` | Local extensions run with the current user's permissions. |
| Serve local project pages | [FastAPI application](web-server.md) in `.factbase/web/app/main.py` | `serve` imports the registered applications with the current user's permissions. |
| Serve a remote client | Host adapter | The host owns transport, authentication, authorization and deployment. |

## Review local code

An instance loads `.factbase/app.py` on first use, including schema inspection and search. Inspect local code and imports before opening an unfamiliar project. Global `--safe` skips project extensions and refuses live Python entity reads. It still allows a raw inspection of a stored declaration.

## Reuse the service

A registered command receives a transaction. Use `tx.call` to invoke operations on its connection and snapshot. Preserve the returned registration result so dispatch can compare it with the session heads after callbacks. A failed nested write aborts the transaction. A `CommittedError` reports a failure after persistence. Inspect the committed result before deciding whether to retry.

Use the [operation schema](api-reference.md) for names, parameters and modes. Keep revision checks, budgets, paging and diagnostics intact when translating requests. The [SDK](sdk.md) describes application and hosting boundaries.

## Documents and graph projections

[Markdown registration](markdown-entities.md) reads the header and body in place. Document links can participate in traversal. Use `read` to display embedded `factbase` views or codec output and `read --raw` for stored content. Only `add` and `remove` change the authored graph. The internal Turtle projection reports export losses. General SPARQL, OWL inference and SHACL validation belong to external tools.
