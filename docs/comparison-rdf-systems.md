# RDF systems and Factbase

[Choosing a knowledge model](ontology-comparisons.md) · [中文](comparison-rdf-systems_CN.md)

Choose an RDF system when several applications need to query the same identifiers and predicates through SPARQL. Agree on the meaning of “founded” before combining datasets. A rule that classifies Alder as a company cannot decide which of two dates its sources support.

## Query an earlier release

Replacing the object of `ex:alder ex:foundedOn ?date` loses the earlier answer in that graph. One publication design keeps a named graph per release. Store the date, source revision IRI and cited line together on a claim resource in each graph. Keep the source revisions accessible and prevent overwrites in the publishing application.

```sparql
PREFIX ex: <https://example.org/>
SELECT ?release ?date ?source ?line WHERE {
  GRAPH ?release {
    ex:alder ex:foundingClaim ?claim .
    ?claim ex:date ?date ; ex:source ?source ; ex:line ?line .
  }
}
```

With both releases loaded, this [SPARQL query](https://www.w3.org/TR/sparql11-query/#queryDataset) pairs 11 April 2019 with the first profile and 18 April with the second. Open line 1 of the first source to verify the old claim. The publisher must identify the current release explicitly. Graph names carry no inherent order.

## Choose the service

- **[Apache Jena](https://jena.apache.org/documentation/inference/) and [Fuseki](https://jena.apache.org/documentation/fuseki2/)** suit a Java team that wants to assemble a dataset and choose a reasoner. Embed Jena for in-process queries. Add Fuseki for HTTP access to SPARQL queries and updates.
- **[GraphDB](https://graphdb.ontotext.com/documentation/11.1/reasoning.html)** suits a repository that should materialize inferred triples as data is loaded. Choose a ruleset and account for derived data in load time and storage planning.
- **[Stardog](https://docs.stardog.com/virtual-graphs/)** suits joins with data that must stay in a relational database. Define mappings for virtual graphs. Its [reasoning engine](https://docs.stardog.com/inference-engine/) uses the schema to expand a query before execution. Capture cited rows at publication time so later updates cannot change the evidence.

## Publish from Factbase

Factbase stores current relationships in the `triples` table in `.factbase/facts.sqlite`. Each session creates an RDFLib `Graph` backed by Factbase's own storage adapter, which uses the session's SQLite connection. Factbase [operations](../references/sdk/api-reference.md) support [local entailment and SHACL](../references/sdk/vocabulary.md). Use an external service for SPARQL or federation. Check the required inference rules against the chosen engine.

In the Alder project, `triples --subject alder_founding --semantic` shows `dcterms:references` pointing to `founding`. That triple omits the revision and locator. A publisher must read the [pinned reference](ontology-comparisons.md#follow-a-local-citation) for each claim revision and map it to the corresponding source IRI and line.
