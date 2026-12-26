# Choosing a knowledge model

Factbase stores revisioned nodes and current triples in one local project. Use these comparisons to decide where to keep qualifiers, how to query the graph and when to use external services.

- [Wikibase and Wikidata](comparison-wikibase-wikidata.md) cover shared identifiers and statements with references.
- [Neo4j](comparison-neo4j.md) illustrates when a relationship needs properties or a claim needs its own history.
- [RDF systems](comparison-rdf-systems.md) cover SPARQL, formal reasoning and federation.

## Define and inspect local constraints

Use [type and predicate nodes](../references/modeling/knowledge-modeling.md) for revisioned constraints. Domain and range imply class membership. [SHACL](../references/sdk/vocabulary.md) validates explicit data. `add` records a particular triple. Changing the graph leaves node revisions alone.

Read the pinned definitions with `read ID --view types`. `check` audits the project, including graph constraints. See [the semantic contract](semantic-contract.md).
