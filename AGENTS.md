# Factbase engineering architecture

Factbase is an ontology knowledge system. Every knowledge entity is a Node; Relations connect Nodes and References identify them as `factbase://ID#REV`. It stores OKF-compatible Markdown and Python entities, indexes them in SQLite, supports dynamic Python providers and shared knowledge-base connectors, and exposes one application operation model to CLI, SDK, API, and MCP adapters. Hosted HTTP/MCP servers are outside this repository. See `docs/architecture.md` (and `_CN.md`) for the layer map.

## Layers and dependencies

- `entity.py`, `records.py`, `ontology.py`, and `graph.py` define normalized Node/entity values, Relations/ObjectRefs, canonical semantic properties, bounded ontology vocabulary, and reasoning primitives.
- `store.py` owns SQLite indexes, append-only revisions, snapshots, logs, and atomic file replacement.
- `application.py`/`project.py` own operation dispatch, middleware, transaction checks, serialization, and read-back verification. Adapters translate transport input/output only; domain logic stays in the application layer.
- `catalog.py`, `okf.py`, providers, connectors, search, navigation, and vector recall are application services over the core. Observation/source/evidence are Node/Relation extensions, not separate persistence subsystems. Templates and views consume public snapshots and never execute code.

Dependencies point inward: adapters → application → services → domain/storage. The core does not depend on Git, hosted services, or agent workflow decisions.

## Semantic contract

Use natural, stable property names such as `supported_by` and `sourced_from`; map them to RDF/RDFS/OWL/PROV vocabulary where appropriate. Evidence is a relationship and an expanded-read concern, not a separate first-class tool. Factbase owns storage, indexing, revisions, ontology, search, and bounded reasoning; the Agent owns domain decisions and workflow composition.

A `factbase://` locator identifies a canonical entity by namespace plus relative entity path. Aliases and metadata IDs resolve to that canonical ref. Parameters are execution inputs for dynamic providers and never change identity. Resolution may return a different target ref; revisions are optional selectors.

Operations use Intent → optional Plan → Operation → Result across every adapter. Responses are compact: omit absent or empty optional fields, use bounded results with explicit truncation/diagnostics, and disclose deeper fields only on request. Vector recall is a candidate source with explicit provenance; it does not require a second reasoning step.

## Invariants

- Writes go through `Project.dispatch`; rejected writes roll back and committed post-hooks report `CommittedError`.
- Revisions are append-only; expected conflicts preserve current state. Deletes write tombstones and recovery creates a new revision.
- Entity content hashes describe normalized knowledge; file hashes describe original bytes. Relations use `ObjectRef`; exact amounts use `Decimal` or decimal strings.
- RDF support is bounded to basic RDF/RDFS/OWL vocabulary and explainable entailment. It is not full OWL-DL, SHACL validation, PROV runtime, or SPARQL.
- Extensions run with current permissions; review, fingerprint, and trust them, or use `--safe`.

## Change and verification

Prefer narrow interfaces and no redundant defensive abstractions. Do not invent servers or claims unsupported by source. Keep CLI, SDK, adapter contracts, docs, and schemas aligned. Run:

```sh
cd fb-cli && pytest && ruff check src tests && ruff format --check src tests
cd .. && git diff --check
PYTHON=.venv/bin/python bin/factbase --help
PYTHON=.venv/bin/python bin/factbase schema --json
```

Commit completed, verified changes to the current branch; do not push unless explicitly requested.
