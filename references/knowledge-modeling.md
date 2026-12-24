# Knowledge modeling

- A **node** holds an entity, claim, observation, source or evidence record. Use a registered Markdown or [Python file](python-entities.md) for a file-backed node. Use `put` for a typed record. Each change appends a node revision.
- An **ObjectRef** identifies a node by ID and may pin a revision. The canonical external form is `factbase://ID#REV`. `as_of` and explicit revisions select history and never refresh a provider.
- An authored **relation** is a directed triple of stable IDs in the project's SQLite graph. `add` and `remove` change graph membership. `triples` matches any combination of positions. `subjects`, `predicates` and `objects` project distinct values. File registration leaves triples intact.
- A **predicate definition** can restrict domain and range using the IDs of an endpoint's pinned type or its ancestors. Type, property and predicate definitions are nodes. `type-define`, `property-define` and `relation-define` provide the lightweight vocabulary operations.

For a statement that needs its own evidence, confidence, validity period or value, record the statement as a node and use triples to connect it to the relevant entities. Pin evidence to the revision that supports the statement. Use exact decimals for measurements and keep observed and derived values distinct.

The [architecture guide](../docs/architecture.md) describes the shared Store, transaction, graph and projection boundaries.
