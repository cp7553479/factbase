# Semantic statements

Factbase uses compact terms in records and expands them to IRIs in RDFLib.
The prefix bindings live in [vocabulary.py](../../fb-cli/src/factbase_cli/vocabulary.py).
Other identifiers belong to the project.

| Record or statement | Meaning |
| --- | --- |
| `rdf:type` | Class membership. Use `owl:Class` to declare a class and `owl:NamedIndividual` for a named individual. |
| `owl:ObjectProperty`, `owl:DatatypeProperty`, `owl:AnnotationProperty` | A relation between resources, a literal property, or an annotation property. |
| `rdfs:subClassOf`, `rdfs:subPropertyOf` | Parent classes and parent properties. |
| `rdfs:domain`, `rdfs:range` | Infer subject and object membership. Project constraints govern validation separately. |
| `rdfs:label`, `rdfs:comment` | Display label and explanatory text. |
| `dcterms:references` | A whole-node reference with a revision and optional note and locator. Body mentions use `[[cite:ID]]`. Neither asserts derivation. |
| `prov:wasDerivedFrom` | Entity to source entity. Quotation, revision and primary source specialize derivation. |
| `prov:wasGeneratedBy`, `prov:used` | Entity to generating activity and activity to used entity. |
| `prov:wasAttributedTo`, `prov:wasAssociatedWith` | Entity or activity to responsible agent. |

Use `add` for an authored relation, for example `fb.add("excerpt", "prov:wasQuotedFrom", "source")`.
Use `fb.triples(subject="excerpt", semantic=True)` for statements with an
`inferred` flag. The default query pages authored edges. Inference is a read
projection. An absent statement remains unknown. This subset implements
neither full OWL reasoning nor automatic provenance from file history.

Standards used here include [RDF](https://www.w3.org/TR/rdf11-concepts/),
[RDFS](https://www.w3.org/TR/rdf-schema/), [OWL 2](https://www.w3.org/TR/owl2-syntax/),
[PROV-O](https://www.w3.org/TR/prov-o/) and [DCMI](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/).

## Project identity

Put shared absolute prefixes in the project root's `ontology.ttl` before first use.
For example, `@prefix lib: <https://example.org/library#> .` gives `lib:wrote`
the same IRI in every project. A write persists the binding. A local ID such
as `book` resolves against the project base saved in SQLite, so `<book>` in
either Turtle file follows the database across directory moves. Keep the
database with its files. Use distinct databases for independent projects.

Write `rdf:type`, `rdfs:label` and `rdfs:comment` in Markdown front matter and
Python declarations. In Python, `write` accepts `rdf_type`, `rdfs_label` and
`dcterms_references`. In the CLI these become `--rdf-type`, `--rdfs-label` and
`--dcterms-references`. Put the comment and declared literal properties in
the record value. Use `references` for pinned revisions and locators.
The RDF projection identifies the referenced resource. It does not describe
the note, locator or Factbase revision as a PROV activity.

## Validate a transaction

In an empty project, save these declarations as `ontology.ttl`.

```turtle
@prefix lib: <https://example.org/library#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .

lib:Person a owl:Class .
lib:Author a owl:Class ; rdfs:subClassOf lib:Person .
lib:Book a owl:Class .
lib:created a owl:ObjectProperty .
lib:wrote a owl:ObjectProperty ; rdfs:label "wrote" ;
    rdfs:subPropertyOf lib:created ; rdfs:domain lib:Person ; rdfs:range lib:Book .
lib:pages a owl:DatatypeProperty ; rdfs:range xsd:integer .
lib:note a owl:AnnotationProperty .
```

Save the following shape separately as `shapes.ttl`.

```turtle
@prefix lib: <https://example.org/library#> .
@prefix sh: <http://www.w3.org/ns/shacl#> .

[] a sh:NodeShape ; sh:targetSubjectsOf lib:wrote ; sh:class lib:Person ;
    sh:property [ sh:path lib:wrote ; sh:class lib:Book ] .
```

Run this Python example from the project root.

```python
from factbase_cli import Factbase

fb = Factbase(".")

@fb.application.command("publish", write=True)
def publish(tx):
    tx.write(id="writer", rdf_type="lib:Author", rdfs_label="Ada")
    tx.write({"value": {"lib:pages": 24, "lib:note": "Proof"}}, id="book", rdf_type="lib:Book")
    tx.call("add", subject="writer", predicate="lib:wrote", object="book")

fb.call("publish")
print(fb.schema()["ontology"]["lib:wrote"])
print(fb.triples(subject="writer", semantic=True)["items"])
print(fb.triples(subject="book", predicate="lib:pages", semantic=True)["items"])
```

The query returns an explicit `lib:wrote` edge and inferred `lib:created`
and `rdf:type lib:Person` statements. The page count is
`{"@value":"24","@type":"xsd:integer"}`. Calling
`fb.add("book", "lib:wrote", "writer")` fails validation and rolls back.
To require an edge when a node is created, use `sh:targetClass` and
`sh:minCount` and write both in one transaction.

## Scope

- `schema` lists named classes and properties. Use one declaration per term.
  Registered definitions pin field rules to revisions. Root Turtle files
  describe current semantics and are outside revision history.
- [RDFLib terms](https://rdflib.readthedocs.io/en/stable/rdf_terms/) and
  [namespaces](https://rdflib.readthedocs.io/en/stable/namespaces_and_bindings/)
  distinguish resource IRIs from literal values. Only declared datatype and
  annotation properties and the standard annotations project record values.
  For a typed literal supply a single datatype range and its lexical value.
- `triples --semantic` accepts exact ID filters and paging. It follows transitive
  subclass and subproperty chains, propagates membership and superproperties,
  and applies domain and resource range. It does not derive inverse,
  equivalent or arbitrary OWL axioms. `find --rdf-type` filters by stored type.
  Historical queries omit live triples and current Turtle declarations.
- As in [Jena's Shapes.parse and validate API](https://jena.apache.org/documentation/shacl/),
  [SHACL](https://www.w3.org/TR/shacl/) shapes are separate from data.
  [pySHACL validate](https://github.com/RDFLib/pySHACL/blob/master/pyshacl/entrypoints.py)
  receives a read-only union of session edges and explicit node and vocabulary
  statements, including class ancestry, with pre-inference disabled. A project
  with shapes validates its current data at transaction end. `check` collects
  violations. Use SHACL Core. No JavaScript, remote imports or advanced
  inference rules are enabled.
