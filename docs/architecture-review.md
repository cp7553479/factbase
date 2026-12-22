# Architecture review

## Core boundaries

- `fb-cli/src/factbase_cli/store.py`: `Store`, `Revision`, `append`, and `session` are the persistence and revision source of truth. Required core.
- `fb-cli/src/factbase_cli/entity.py`: `Entity`, `Relation`, `ObjectRef`, and `Content` are semantic values and identity references. Required core and compatibility boundary.
- `fb-cli/src/factbase_cli/factbase.py`: `Factbase`, `dispatch`, `Transaction`, and `@operation` methods are the application command boundary. Required core; automatic registration keeps CLI, SDK, and schema aligned.
- `fb-cli/src/factbase_cli/contracts.py`: `SearchHit` and connector/operation context contracts define serializable projections. `SearchHit` is required by unified search.

## Retrieval and extension boundaries

- `catalog.py` owns exact/fuzzy unified search and structured query projections. It must not become a second truth store.
- `semantic.py` owns optional embedding and vector-cache interfaces. `SQLiteVectorIndex` is a disposable candidate cache; provider absence must leave ordinary search usable.
- `okf.py` supplies bounded dynamic Python provider execution directly at read time. It is optional and must not silently author facts.
- `plugins.py`, connector protocols, and reasoner adapters are optional extensions. Registration declares capabilities; it does not install or authenticate services.

## Complexity findings

Operation registration, per-call Store construction, and multiple search projections add indirection, yet each has a current caller: CLI/SDK schema parity, transaction isolation, document indexing, or optional semantic recall. The retired compatibility wrappers and unused search/provider protocols add no current caller and remain removed. The safe simplification is to keep one `Store` truth source, one `SearchHit` envelope, and make all indexes explicitly projections; do not add another property database or ontology runtime.

Ontology definitions now use ordinary revisioned Nodes with explicit kinds and flat operations. This keeps the model smaller than a full OWL/SHACL/SPARQL stack and preserves inline content compatibility. Explicit Property Nodes are only needed when lifecycle, provenance, or history must be independent; existing Relations/ObjectRefs provide the association.

## Target direction

Keep the dependency direction `adapter -> operation -> Store`, with `catalog` and `semantic` as read-only projections. Prefer extending existing operation/data shapes over new protocols. Treat provider/vector failures as bounded diagnostics or absent optional sources, and preserve progressive disclosure for all new definition operations.
