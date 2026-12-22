# Neo4j and Factbase

Neo4j is a property-graph database organized around nodes and relationships with properties, transactions, and Cypher as its graph query language. Its APIs and deployment model target a general graph database service.

Factbase also exposes Nodes, Relations, and ObjectRefs, but its application contract is revisioned operations rather than Cypher. Search, query, and graph traversal are bounded operations over one local Store. Source evidence, historical revisions, and explicit provider boundaries are first-class constraints. Factbase does not claim to replace a general property-graph database; it chooses a smaller local-first knowledge layer where authored facts remain source-backed and indexes remain projections.
