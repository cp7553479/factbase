# Neo4j and Factbase

Neo4j is a property-graph database organized around nodes and relationships with properties, transactions, and Cypher as its graph query language. Its APIs and deployment model target a general graph database service.

In Factbase, `add alder owns patents` records one directed triple. The triple has no property map or revision history. If the date, scope or evidence of ownership matters, record a separate claim node with those fields and pin its sources. Link that node to the company and the patents by ID.

Use `triples` for current matches, `trace` for a bounded walk and `path` for a shortest route. A fixed `read` retrieves a node revision without attaching today's triples. See [the graph model](architecture.md#the-graph).
