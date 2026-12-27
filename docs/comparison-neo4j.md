# Neo4j and Factbase

[Choosing a knowledge model](ontology-comparisons.md) · [中文](comparison-neo4j_CN.md)

Choose Neo4j when a query must match several relationships and filter on the links themselves. In its [property graph](https://neo4j.com/docs/getting-started/appendix/graphdb-concepts/), a company can have a `founded` property and an ownership relationship can carry `since` and `share`. Updating `founded` alone leaves no link from the old value to the passage that supported it.

## Find claims affected by a correction

Give each claim revision and source revision a node. In this example the application stores the source text on `SourceRevision` and the line number on `CITES`. It keeps both paths when Alder corrects the date.

| Claim revision | Date | Cites |
| --- | --- | --- |
| `alder_founding#1` | 2019-04-11 | `founding#1`, line 1 |
| `alder_founding#2` | 2019-04-18 | `founding#2`, line 1 |

This [Cypher pattern](https://neo4j.com/docs/cypher-manual/current/clauses/match/) starts from the affected passage. It returns company claims that cited that line, even those about other companies.

```cypher
MATCH (company:Company)<-[:DESCRIBES]-(c:ClaimRevision)
      -[r:CITES]->(s:SourceRevision {id: 'founding#1'})
WHERE r.line = 1
RETURN company.id, c.id, c.date, s.text
```

Alder's row shows 11 April. To restrict results to claims still in use, have the application maintain a `CURRENT` link from each claim to its selected revision and match that link too.

## Keep the evidence in Factbase

Use Factbase alone for current edges (`triples`), bounded walks (`trace`) or a shortest path (`path`). In the [local graph](architecture.md#the-graph), `add alder_founding describes alder` has no relationship properties or revision history. A fixed CLI read retrieves the old node without today's edges.

For Cypher queries over a Factbase project, an importer can build the paths above from recorded revisions and citations. Include the project identity with each revision key. Capture company membership at write time if it must be historically accurate. Today's `describes` edge cannot establish it.
