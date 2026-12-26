# Knowledge modeling

- A **node** holds an entity, claim, observation or source. Use a registered Markdown or [Python file](../entities/python-entities.md) for a file-backed node. Use `write` for a typed record. Each change appends a node revision.
- An **ObjectRef** identifies a node by ID and may pin a revision. The canonical external form is `factbase://ID#REV`. `as_of` and explicit revisions select history and never refresh a provider.
- An authored **relation** is a directed triple of stable IDs in the project's SQLite graph. `add` and `remove` change graph membership. `triples` matches any combination of positions, and `distinct` lists the values at one of them. File registration leaves triples intact.
- A **type** node owns field rules and inheritance. An **object property** can imply the types of its subject and object.

For a statement that needs its own references, confidence, validity period or value, record the statement as a node and use triples to connect it to the relevant entities. Pin each reference to the revision that supports the statement. Use exact decimals for measurements and keep observed and derived values distinct.

For measurements, the [type templates](../../templates/basic-project/types/README.md) are editable Markdown. Copy the files you need and register the parent before its subtype. See [a filing example](research-workflow.md) for writing records with pinned references.

The [architecture guide](../../docs/architecture.md) describes the shared Store, transaction, graph and projection boundaries.

## Define and inspect constraints

Run these commands in an empty project. The invoice must supply a decimal total. The issuer relation implies that its object is a company.

```sh
"$FB" write '{"value":{"fields":{"total":{"type":"decimal","required":true}}}}' --rdf-type owl:Class --id document --rdfs-label Document
"$FB" write '{"value":{"rdfs:subClassOf":["document"]}}' --rdf-type owl:Class --id invoice --rdfs-label Invoice
"$FB" write '{"value":{}}' --rdf-type owl:Class --id company --rdfs-label Company
"$FB" write '{"value":{"rdfs:domain":"invoice","rdfs:range":"company"}}' --rdf-type owl:ObjectProperty --id issued_by --rdfs-label Issuer
"$FB" write '{"value":{"total":"15.25"}}' --rdf-type invoice --id bill --rdfs-label 'April invoice'
"$FB" write '{}' --rdf-type company --id issuer --rdfs-label 'Example company'
"$FB" add bill issued_by issuer
"$FB" read '@bill#1' --view types --json
"$FB" find --rdf-type owl:ObjectProperty
"$FB" check
```

The projection lists `invoice#1` then `document#1`. A type revision pins the current revisions of its `rdfs:subClassOf` parents. An entity revision pins its effective type. Revising a parent leaves existing pins intact. To adopt a changed parent, revise the child definition first, then write the entity with its current `--expected` revision. Registering an unchanged file keeps its pins. Use `find --rdf-type owl:Class` for explicit definitions and `ls /types` to include implicit types.

Use `fields` for `text`, `integer`, `boolean`, `decimal`, `record` or `list` constraints. A top-level `required` list can also require named fields. The same rules apply to registered file metadata. Use [SHACL](../sdk/vocabulary.md) to require explicit endpoint classes.
