# Extensions and adapter boundaries

Factbase extensions add bounded capabilities around the existing application service. They do not create a second identity, persistence, or truth layer.

## Provider and Connector

A **Provider** supplies a live representation without persisting a fact. The public Provider path is the Python entity: a registered file whose `FACTBASE_ENTITY` declaration is read at registration and whose `get(context, params)` runs only on a live `read`. It imports project-local helper modules for database or network access under the current permissions; Factbase adds no connector registry, credential store, or plugin loader for it. See [python-entities](python-entities.md).

A **Connector** exposes a bounded, read-only projection of an external or auxiliary source. It may describe or query an allowlisted schema and return budgeted rows. It does not write Factbase revisions, silently import rows, provide federation, or establish source truth.

## Trusted extensions and adapters

Trusted Python extensions load from `.factbase/app.py` with current process permissions. Review and fingerprint extensions before trusting them; `--safe` skips them. Service hosting and lifecycle management remain outside Factbase.

CLI, SDK, and any future HTTP/MCP host are adapters. They translate inputs and outputs but must reuse the registered `OperationSpec`, dispatch, transaction, validation, concurrency, budgets, progressive disclosure, and read-back semantics. Hosting concerns such as transport, authentication, lifecycle, permissions, and deployment remain outside the core.

## OKF and RDF


## External reasoning and safe/trust

External reasoning tools may consume RDF/OWL exports. Factbase core provides structured relation retrieval and bounded traversal, not entailment or logical inference.

Extensions in `.factbase/app.py` run with current permissions and are not sandboxed. Review code, run `fingerprint`, then `trust DIGEST`; source changes invalidate trust. Global `--safe` skips extensions. Trust permits execution; it does not validate external truth.
