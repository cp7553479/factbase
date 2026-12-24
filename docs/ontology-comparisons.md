# Choosing a knowledge model

Factbase stores revisioned nodes and current triples in one local project. Use these comparisons to decide where to keep qualifiers, how to query the graph and when to use external services.

- [Wikibase and Wikidata](comparison-wikibase-wikidata.md) cover shared identifiers and statements with references.
- [Neo4j](comparison-neo4j.md) illustrates when a relationship needs properties or a claim needs its own history.
- [RDF systems](comparison-rdf-systems.md) cover SPARQL, formal reasoning and federation.

## Define and inspect local constraints

Use `type-define`, `property-define` and `relation-define` for revisioned definitions. A predicate's domain and range match type IDs on the endpoints' pinned type chains. `add` records a particular triple. Changing the graph leaves node revisions alone.

Use `describe` to inspect a node's pinned definitions. `validate` checks whether the ID is live and optionally matches a stored kind. `check` audits the project, including graph constraints. See [the semantic contract](semantic-contract.md) for the boundary between stored knowledge and projections.
