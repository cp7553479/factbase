# RDF ontology systems and Factbase

Apache Jena provides RDF models, vocabulary APIs, SPARQL, and rule-based reasoning libraries. Fuseki exposes Jena datasets over HTTP and SPARQL. GraphDB provides an RDF database product with SPARQL, repository management, and configurable inference. Stardog provides RDF/SPARQL, reasoning, virtual-graph, and deployment features.

Factbase uses an RDFLib graph over the project's SQLite connection for current triples. The [operation reference](../references/sdk/api-reference.md) lists the six graph operations. See [local entailment and SHACL](../references/sdk/vocabulary.md) for supported behavior. Full OWL reasoning, SPARQL services and federation remain external.
