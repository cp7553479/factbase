# Choosing a knowledge model

[中文](ontology-comparisons_CN.md)

In the [quick start](../README.md#quick-start), Alder Optics corrects its founding date from 11 to 18 April 2019. The company profile changes first. The researcher updates the claim later. The choice of system depends on what readers need to recover after both edits.

| Readers need to… | Start with |
| --- | --- |
| Compare two revisions of an article | [A wiki](comparison-wikibase-wikidata.md) |
| Edit and query statements with separate sources and qualifiers | [Wikibase or Wikidata](comparison-wikibase-wikidata.md) |
| Reopen the exact passage behind a local claim | [Factbase](#follow-a-local-citation) |
| Match paths using properties on nodes and relationships | [Neo4j](comparison-neo4j.md) |
| Query shared vocabularies with SPARQL or apply inference rules across datasets | [RDF systems](comparison-rdf-systems.md) |

## Follow a local citation

Run these commands in the quick-start project after correcting the claim.

```sh
"$FB" read alder_founding --field date
"$FB" read '@alder_founding#1' --field date
"$FB" references alder_founding --rev 1
"$FB" read '@founding#1'
```

The first two reads return `2019-04-18` and `2019-04-11`. The old claim cites line 1 of `founding#1`. Use the source ID and revision returned by `references` for the last read. The two revision counters advance independently.

Choose Factbase when the project can keep its Markdown files and `.factbase/facts.sqlite` together. Registration captures the source text. Writing the claim pins the reference. A reviewer still decides whether the passage supports the date.

## Define and inspect local constraints

Use [type and predicate nodes](../references/modeling/knowledge-modeling.md) to define fields and relations. Inspect the pinned type with `read alder_founding --view types`. The example's `claim` type leaves all fields optional. Declare a required date in the type to enforce it.

Domain and range imply class membership. [SHACL](../references/sdk/vocabulary.md) checks explicit data. Run `check` to audit the project. An edge written with `add` changes the current graph without creating a node revision. See the [semantic contract](semantic-contract.md).
