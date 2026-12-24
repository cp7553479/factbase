# Knowledge modeling

- A **node** holds an entity, claim, observation, source or evidence record. Use a registered Markdown or [Python file](../entities/python-entities.md) for a file-backed node. Use `put` for a typed record. Each change appends a node revision.
- An **ObjectRef** identifies a node by ID and may pin a revision. The canonical external form is `factbase://ID#REV`. `as_of` and explicit revisions select history and never refresh a provider.
- An authored **relation** is a directed triple of stable IDs in the project's SQLite graph. `add` and `remove` change graph membership. `triples` matches any combination of positions. `subjects`, `predicates` and `objects` project distinct values. File registration leaves triples intact.
- A **type** node owns field rules and inheritance. A **predicate** node restricts domain and range by type ID.

For a statement that needs its own evidence, confidence, validity period or value, record the statement as a node and use triples to connect it to the relevant entities. Pin evidence to the revision that supports the statement. Use exact decimals for measurements and keep observed and derived values distinct.

For measurements, the [type templates](../../templates/basic-project/types/README.md) are editable Markdown. Copy the files you need and register the parent before its subtype. See [a filing example](research-workflow.md) for writing records with pinned evidence.

The [architecture guide](../../docs/architecture.md) describes the shared Store, transaction, graph and projection boundaries.

## Define and inspect constraints

Run these commands in an empty project. The invoice must supply a decimal total. Its issuer must be a company.

```sh
"$FB" put Document type '{"value":{"fields":{"total":{"type":"decimal","required":true}}}}' --id document
"$FB" put Invoice type '{"value":{"extends":["document"]}}' --id invoice
"$FB" put Company type '{"value":{}}' --id company
"$FB" put Issuer predicate '{"value":{"domain":"invoice","range":"company"}}' --id issued_by
"$FB" put April invoice '{"value":{"total":"15.25"}}' --id bill
"$FB" put Example company '{}' --id issuer
"$FB" add bill issued_by issuer
"$FB" read '@bill#1' --view types --json
"$FB" find --type predicate
"$FB" check
```

The projection lists `invoice#1` then `document#1`. A type revision pins the current revisions of its `extends` parents. An entity revision pins its effective type. Revising a parent leaves existing pins intact. To adopt a changed parent, revise the child definition first, then write the entity with its current `--expected` revision. Registering an unchanged file keeps its pins. Use `find --type type` for explicit definitions and `ls /types` to include implicit types.

Use `fields` for `text`, `integer`, `boolean`, `decimal`, `record` or `list` constraints. A top-level `required` list can also require named fields. The same rules apply to registered file metadata. Both predicate endpoints must satisfy all declared constraints, including application policies, along their pinned chains. Only IDs participate.
