# Knowledge-system comparison notes

These notes describe boundary-level differences for architecture decisions. They are not compatibility claims or a feature checklist. Verify versions and deployments before relying on any external capability.

## Wikibase and Wikidata

Wikibase models entities with stable IDs, statements, qualifiers, references, and revisions, exposed through MediaWiki and Wikibase APIs. Wikidata adds a large hosted collaborative corpus and project-specific query services. Factbase keeps a local Store as the source of truth, uses Nodes, Relations, ObjectRefs, and evidence records, and does not provide a hosted collaborative identity registry.

## Neo4j

Neo4j presents a property-graph model of nodes and relationships and provides transactional database APIs plus Cypher query. Factbase uses a revisioned local graph model and operation boundary; its search and bounded graph operations are application contracts rather than a general Cypher engine. Factbase content remains source-backed and evidence-aware instead of treating arbitrary graph properties as authored facts.

## Apache Jena and Fuseki

Apache Jena provides RDF models, vocabulary handling, SPARQL, and rule-based reasoning libraries. Fuseki exposes Jena datasets through HTTP services and SPARQL endpoints. Factbase deliberately keeps RDF export and bounded reasoning as adapters and does not implement a general SPARQL service or full RDF/OWL runtime in the core.

## GraphDB

GraphDB is an RDF database product with SPARQL access, repository management, and configurable inference capabilities. Factbase has no repository server or federation layer; it stores local revisions and exposes bounded operations. RDF interoperability remains an explicit projection and does not replace the canonical Store.

## Stardog

Stardog is a knowledge-graph platform with RDF/SPARQL, reasoning, virtual graphs, and governance-oriented deployment features. Factbase remains a local-first knowledge layer: providers and connectors are bounded adapters, and reasoning results are explainable read projections rather than implicit writes.

## Factbase's lightweight ontology boundary

Factbase's type, property, and relation definitions are ordinary revisioned Nodes with explicit kinds. `type-define`, `property-define`, and `relation-define` create definitions; corresponding list/describe operations read them; `validate` returns bounded structured errors. Inline `Node.content` remains compatible. Explicit Property Nodes can use existing Relations and ObjectRefs when lifecycle, provenance, or history must be independent. This is intentionally smaller than OWL, SHACL, SPARQL, or a hosted knowledge-graph product.
