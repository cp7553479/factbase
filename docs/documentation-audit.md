# Documentation knowledge-point audit

Audited tracked documentation: `README.md`, `AGENTS.md`, `SKILL.md`, `references/sdk.md`, `docs/semantic-contract.md`, `fb-cli/README.md`, `tests/docs/README.md`, and `tests/fixtures/README.md`. Source evidence is the implementation under `fb-cli/src/factbase_cli/`, the registered operation schema (`factbase schema --json`), CLI help, and `fb-cli/tests/`.

| document | knowledge point | evidence/source | status | action |
|---|---|---|---|---|
| README.md | local-first revision store; not Git/CMS/sync | `project.py`, `store.py`, architecture tests | correct | retain |
| README.md | progressive disclosure and omission of absent summaries | `catalog.py`, `views.py`, `test_batch_f_views.py` | correct | retain |
| README.md | exact search by default; `--fuzzy` opt-in | `Factbase.search`, schema, `test_catalog.py` | correct | retain |
| README.md | vector search is optional candidate recall and needs provider | `semantic.py`, schema, `test_architecture_contract.py` | correct | retain |
| README.md | `.md`/`.py` OKF scanning without executing Python | `okf.py`, `test_okf_provider.py` | correct | retain |
| README.md | `factbase://ID#REV` is the Agent reference | `navigation.py`, `test_architecture_contract.py` | correct | retain |
| README.md | RDF export is bounded Turtle; reasoning is bounded RDFLib/OWL-RL and RDFS, not full OWL-DL/SHACL/SPARQL | `rdf.py`, `ontology.py`, schema, `test_batch_e_rdf.py` | correct | retain |
| README.md | CLI/SDK share `Factbase`; future HTTP/Web/MCP are adapters | `project.py`, `cli.py`, `docs/semantic-contract.md` | correct | retain |
| AGENTS.md | operation methods are CLI/API boundary and CLI is an adapter | `project.py`, `cli.py`, architecture tests | correct | retain |
| AGENTS.md | absent optional fields are omitted rather than fabricated | `views.py`, `catalog.py`, `test_batch_f_views.py` | correct | retain |
| SKILL.md | trigger, initialization, directory/OKF organization, and end-to-end workflows | prior file plus CLI schema | missing | add explicit Agent workflow sections |
| SKILL.md | `edit` command is available | CLI help/schema, `project.py` | stale | document the command in workflow |
| SKILL.md | vector recall, RDF export/external reasoning, Connector boundaries | `semantic.py`, `rdf.py`, `contracts.py`, CLI schema | correct but scattered | consolidate in workflow/reference section |
| SKILL.md | progressive disclosure and minimal response contract | `views.py`, `catalog.py`, tests | correct | make explicit as a governing rule |
| references/sdk.md | public `Factbase`/domain contracts and optional-field behavior | `__init__.py`, `project.py`, tests | correct | retain |
| references/sdk.md | `factbase://` refs, md/py providers, bounded RDF and Connector boundary | `navigation.py`, `okf.py`, `rdf.py`, `contracts.py` | correct | retain |
| docs/semantic-contract.md | Batch E says Turtle export is pending | `rdf.py`, `test_batch_e_rdf.py`, CLI schema | stale | mark export implemented and move pending work to external round-trip tooling |
| docs/semantic-contract.md | Batch H test path `test_batch_h_contracts.py` | tracked test enumeration | stale | remove nonexistent filename; cite `test_batch_c_representation.py`, `test_batch_d_dynamic.py`, `test_batch_e_rdf.py`, `test_batch_f_views.py` and architecture tests as applicable |
| docs/semantic-contract.md | default RDF namespace | CLI schema and `Factbase.rdf_export` | correct | retain `https://factbase.local/id/` |
| fb-cli/README.md | package name and console command | `fb-cli/pyproject.toml`, CLI help | correct | retain |
| tests/docs/README.md | acceptance tests are independent infrastructure | tracked tests and fixtures | correct | retain |
| tests/fixtures/README.md | fixtures are bounded golden inputs, not product modules | tracked fixture directory | correct | retain |
| all docs | full pytest, ruff, format, diff-check and CLI help are required verification | project instructions and actual run | correct | retain |

## Cross-document conclusions

- Progressive disclosure is consistent: search/discover/view return only existing short fields (`name`, optional `summary`, `id`, `type`, `ref`, and bounded diagnostics); `read`/`fetch` are explicit deep reads. Missing optional fields remain absent.
- Markdown and Python providers are both supported. Markdown requires YAML `type`; Python requires a literal `FACTBASE_ENTITY`/`ENTITY` declaration with an `id`; metadata scanning does not execute Python.
- `factbase://ID#REV` is the stable Agent-facing reference. Local file URLs are implementation details.
- `semantic-search` is optional, budgeted vector candidate recall; it does not write facts, revisions, or replace exact search.
- RDF export is bounded Turtle and reports `namespace`, `triple_count`, and `losses`; bounded RDFLib/OWL-RL and RDFS reasoning is in core, while full OWL-DL, full SHACL validation, and SPARQL belong to dedicated external tools.
- Connectors are optional, read-only, budgeted projections. They do not automatically persist query results as facts.
- CLI and SDK share the Application Service. HTTP/API/Web/MCP, if hosted later, must remain thin I/O adapters; independent acceptance tests live under `fb-cli/tests` and `tests/`, not in product core.
