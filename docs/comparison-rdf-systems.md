# RDF ontology systems and Factbase

Apache Jena provides RDF models, vocabulary APIs, SPARQL, and rule-based reasoning libraries. Fuseki exposes Jena datasets over HTTP and SPARQL. GraphDB provides an RDF database product with SPARQL, repository management, and configurable inference. Stardog provides RDF/SPARQL, reasoning, virtual-graph, and deployment features.

Factbase deliberately keeps this layer smaller. It can export bounded RDF and expose bounded reasoning, yet the core does not implement a general SPARQL endpoint, complete OWL-DL runtime, SHACL engine, or federation service. Lightweight type, property, and relation definitions are ordinary revisioned Nodes; `validate` returns bounded structured errors rather than a general ontology-validation language. Use RDF systems when standards-complete ontology, query, or inference services are required; use Factbase when local revision history, source evidence, and bounded application operations are the primary boundary.
