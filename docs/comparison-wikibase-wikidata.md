# Wikibase/Wikidata and Factbase

Wikibase provides an entity-oriented model with stable identifiers, statements, qualifiers, references, and revision history through MediaWiki and Wikibase APIs. Wikidata adds a hosted collaborative corpus and public query services built around that model.

Factbase shares the emphasis on stable identity, references, and revision-aware records, while keeping the Store local and source-backed. Factbase Nodes and Relations are the canonical records; evidence and ObjectRefs make provenance explicit. It does not provide a collaborative global registry, hosted federation, or Wikidata-compatible API. The comparison is therefore a boundary decision: use Factbase for local revisioned knowledge and bounded adapters, and use Wikibase/Wikidata when their hosted ecosystem and entity corpus are the requirement.
