# RDF ontology systems and Factbase

Apache Jena provides RDF models, vocabulary APIs, SPARQL, and rule-based reasoning libraries. Fuseki exposes Jena datasets over HTTP and SPARQL. GraphDB provides an RDF database product with SPARQL, repository management, and configurable inference. Stardog provides RDF/SPARQL, reasoning, virtual-graph, and deployment features.

Factbase uses an RDFLib graph over the project's SQLite connection for current triples. The [operation reference](../references/api-reference.md) lists the six graph operations. The internal Turtle projection has no public export command. Keep SPARQL, OWL reasoning, SHACL validation and federation in an external service when a project requires them.
