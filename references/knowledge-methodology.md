# What is worth writing

Factbase stores source-backed statements. These rules decide whether a statement from the material belongs in the knowledge base; they add no Factbase semantics. The full methodology is in [docs/knowledge-methodology_CN.md](../docs/knowledge-methodology_CN.md).

1. **Set the knowledge goal first.** Define the bounded question, subject area, temporal scope, and acceptance criteria before collecting material.
2. **Layer sources.** Record source type, authority, publication/version date, access date, and applicability. Prefer primary or directly accountable sources for claims; use secondary sources for discovery or context and label their role. A source being registered is not proof that its claims are true.
3. **Atomize facts.** Split compound prose into the smallest independently supportable assertions. Separate observation, measurement, definition, event, relationship, and derived value. Give each fact its own evidence locator and provenance rather than one citation covering an unbounded paragraph.
4. **Resolve entity identity.** Reuse stable canonical IDs; distinguish aliases from identities, and do not merge entities on name similarity alone. Do not write an entity or relation until its identity is supported.
5. **Separate assertion levels.** Store direct facts and relations as authored assertions. External derived results remain outside the core fact layer. `confidence` is a simple optional attribute available on both Nodes and Relations; do not introduce an `epistemic_status` or `evidence_strength` taxonomy unless a later contract explicitly requires it. Do not store candidates, retrieval hits, tentative leads, or unverified hypotheses.
6. **Keep conflicts visible.** Preserve materially conflicting source-backed assertions with their provenance, scope, and dates. Do not silently choose a winner or encode an arbitration as fact; a reconciliation is a separate conclusion only when its premises and rule are explicit.
7. **Expand incrementally.** Add only the next ontology term, source, relation, or fact needed by the goal. After each batch, read back revisions, evidence links, identities, and diagnostics; never bulk-import unreviewed prose into the core.
8. **Enforce a quality gate.** Before writing, reject any record that lacks a supported claim, clear subject/object identity, applicable time/version, or per-fact provenance. Reject placeholders, empty-value markers, unsupported absence claims, and conclusions without inspectable premises. After writing, run `check` and read back the exact revision and evidence chain.

## Storage boundary

Never write `unavailable`, `not_applicable`, missing-field markers, gap lists, coverage or audit results, open questions, source plans, placeholders, tentative leads, or “not found” declarations. A source-backed statement that an entity explicitly lacks or does not provide something may be stored only as that bounded source claim, with exact wording, scope, date/version, and provenance; it is not a general absence claim. If a claim is not supported, do not write it.

## Background

The methodology draws on external ideas, not additional Factbase semantics: NeOn's iterative ontology engineering motivates incremental expansion; Nonaka's SECI model informs the conversion from source material to explicit models; FAIR motivates findable, accessible, interoperable, reusable records; W3C PROV informs provenance links; and Sohail Inayatullah's Causal Layered Analysis is a useful frame for checking research depth across surface data, systems, worldviews, and narratives. These are methodological references only. Do not hard-code investment judgments, preferred valuation conclusions, or any other domain-specific decision into the Factbase core.
