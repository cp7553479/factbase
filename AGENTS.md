# Engineering instructions

Factbase is a local-first knowledge base and an Agent Skill. Hosted services are outside this repository's current scope. `SKILL.md` describes operation for agents; `bin/factbase` is the entry point; `fb-cli/` contains the CLI and Python package. Keep research data in a separate project directory.

## Architecture

`Project` methods marked `@operation` are the domain/API boundary. Define new operations in `fb-cli/src/factbase_cli/project.py`; adapt them in `cli.py`. Keep domain logic out of the CLI. `store.py` owns SQLite revisions, snapshots, logs, and atomic file replacement. `entity.py` owns entities, relations, content, facts, and references. Other modules provide catalog/search, navigation, graph traversal, rules, ontology, FEL, templates, views, OKF providers, evidence locators, and document extraction.

The core does not require Git. Git is an optional external collaboration tool, not part of the revision protocol. Sources, evidence, reviews, and comments are optional objects or annotations; they must not be mandatory for ordinary knowledge. Templates read public snapshots, do not execute code, and do not define identity or revision semantics.

The standard layer is deliberately bounded: resources and relations can map to RDF/Turtle and RDFS/OWL/SHACL/PROV concepts, and `search`/`find`/`query` provide restricted lookup. The repository provides bounded mappings and lookups; full RDF/OWL reasoning, SHACL validation, PROV runtime behavior, and SPARQL execution are outside the current scope.

## Invariants

- Writes go through `Project.dispatch`: middleware, `before_commit`, domain/graph checks, serialization, read-back verification, then commit. Rejection rolls back. An `after_commit` failure is a `CommittedError` (exit code 3); data may already be committed.
- Revisions are append-only. `expected` conflicts preserve the current state. Delete writes a tombstone; recovery creates a new revision. SQLite triggers reject UPDATE/DELETE.
- Entity content hashes describe normalized knowledge content; file hashes describe original file bytes. Never substitute one for the other.
- Relations use `ObjectRef`; exact amounts use `Decimal` or decimal strings, never `float`.
- Search and views return bounded summaries and explicit `total`, `truncated`, `next_offset`, `missing`, and `unindexed` diagnostics where applicable. Graph traversal deduplicates, prevents cycles, and reports budget truncation.
- Extensions run with the current user's permissions, not in a sandbox. Review code, run `fingerprint`, then `trust`; source changes invalidate trust. `--safe` skips extensions.

## Operation design principle

Design every interface as **Intent → optional Plan → Operation → Result**. CLI, SDK, and future adapters share the same application semantics; they are not separate interpretations of an operation. Complex searches, connectors, and reasoning may expose a plan, diagnostics, evidence, and suggested next actions. Simple operations should stay compact and must not be forced into verbose plans. Result fields are optional: omit empty fields, preserve progressive disclosure, and keep additions backward-compatible.

## Change discipline

Prefer narrow interfaces, readable errors, and testable invariants. Do not add a second package entry point, root `src/`, or root `pyproject.toml`. Do not claim HTTP, MCP, Postgres, full OWL, or other unimplemented services. When an operation changes, verify its registered schema and help output and update the English/Chinese docs and SDK reference.

## Verification

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest
ruff check src tests
ruff format --check src tests
cd ..
git diff --check
PYTHON=.venv/bin/python bin/factbase --help
PYTHON=.venv/bin/python bin/factbase schema --json
```

For operation changes, smoke the operation's `--help` and JSON schema. For application/local changes, include `test_application.py` and `test_contract.py`; for entities/formulas include `test_objects.py` and `test_cms.py`. Report actual commands and any unverified dependency or environment issue.

## Delivery

Commit requested changes, but do not push unless explicitly authorized. Before committing, review the diff and ensure documentation claims match source, schema, help, and tests.