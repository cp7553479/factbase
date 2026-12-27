# Wikis, Wikibase, Wikidata and Factbase

[Choosing a knowledge model](ontology-comparisons.md) · [中文](comparison-wikibase-wikidata_CN.md)

## Review an article

A conventional wiki works well when editors maintain a company profile together. Change Alder's founding date to 18 April 2019 and compare the two [MediaWiki page revisions](https://www.mediawiki.org/wiki/Help:History). The diff shows which sentence used to say 11 April. An old footnote can still lead to a website that now says 18 April. Cite a [specific source page revision](https://www.mediawiki.org/wiki/Help:Permanent_link) or an archived copy to preserve the earlier wording.

## Review individual statements

Choose [Wikibase](https://www.mediawiki.org/wiki/Wikibase/DataModel/Primer) to maintain your own items and properties and let editors work on individual statements. Wikidata provides a public collection with shared identifiers and [inclusion criteria](https://www.wikidata.org/wiki/Wikidata:Notability). Use its vocabulary here as an illustration. Keep fictional Alder in a local project.

- **Value.** Wikidata's [inception property](https://www.wikidata.org/wiki/Property:P571) takes the date the entity came into existence. A correction changes the reported date of one event.
- **Qualifier.** Use a [qualifier](https://www.wikidata.org/wiki/Help:Statements) to narrow a statement's scope, for example to a particular division. The day an editor corrected the record belongs in edit history.
- **Reference and rank.** Cite the corrected profile for 18 April. A documented error worth retaining can stay as a separate 11 April statement with its original source and [deprecated rank](https://www.wikidata.org/wiki/Help:Ranking). Explain the error. Rank alone says nothing about when an edit happened.

In the [Wikidata Query Service](https://www.wikidata.org/wiki/Wikidata:SPARQL_tutorial), `wdt:P571` omits deprecated values. To inspect retained alternatives, follow `p:P571` to each [statement](https://www.mediawiki.org/wiki/Wikibase/Indexing/RDF_Dump_Format), then read `ps:P571`, `wikibase:rank` and any `prov:wasDerivedFrom` references. For a value overwritten in place, open the item's earlier revision.

## Keep a local research record

In Factbase, give the claim its own node and store scope in its fields. Follow the [pinned citation](ontology-comparisons.md#follow-a-local-citation) to recover the text behind 11 April. To connect research to a public item, record its Wikidata ID separately and decide which supported statements to publish. See the [filing example](../references/modeling/research-workflow.md) for a source-backed observation.
