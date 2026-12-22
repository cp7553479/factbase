# Extensions and adapter boundaries

Factbase extensions add bounded capabilities around the existing application service. They do not create a second identity, persistence, or truth layer.

## Provider and Connector

A **Provider** supplies live or captured representations. Trusted Python providers run with current process permissions and explicit timeout, row, and byte limits; they are not sandboxes. `read` may present a live result, while `capture` materializes a revisioned Node. A live result is not a durable fact until explicitly captured or written.

A **Connector** exposes a bounded, read-only projection of an external or auxiliary source. It may describe or query an allowlisted schema and return budgeted rows. It does not write Factbase revisions, silently import rows, provide federation, or establish source truth.

## Plugin and adapters

A **Plugin Manifest** is a validated declarative service declaration stored in `.factbase/plugins.json`. Current kinds are `mcp`, `http`, `reasoner`, and `visualization`; transports are `stdio` and `http`. Registration does not install packages, authenticate, launch, or health-check a service. Plugin declarations are not proof that hosting exists.

CLI, SDK, and any future HTTP/MCP host are adapters. They translate inputs and outputs but must reuse the registered `OperationSpec`, dispatch, transaction, validation, concurrency, budgets, progressive disclosure, and read-back semantics. Hosting concerns such as transport, authentication, lifecycle, permissions, and deployment remain outside the core.

## OKF and RDF

OKF metadata, catalogs, imports, exports, and Python source declarations are bounded interchange/representation paths. `okf-import` creates versioned source Nodes; `okf-export` reproduces or publishes bounded data. RDF/Turtle export is an interoperability projection with loss reporting, not a replacement graph store or full semantic-web engine.

## Reasoner and safe/trust

A **Reasoner** computes bounded, explainable inverse, symmetric, transitive, or RDFS/OWL-style entailments from canonical graph data. Results are distinguishable and rebuildable; reasoning does not implicitly write authored edges or nodes. Full OWL-DL, SHACL, SPARQL, PROV runtime semantics, and conflict arbitration are outside the implementation.

Extensions in `.factbase/app.py` run with current permissions and are not sandboxed. Review code, run `fingerprint`, then `trust DIGEST`; source changes invalidate trust. Global `--safe` skips extensions. Trust permits execution; it does not validate external truth.
