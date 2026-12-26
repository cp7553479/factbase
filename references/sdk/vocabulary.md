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
