# Factbase

Factbase is a local-first knowledge base for research and project work. It connects human-readable Markdown, structured entities, files, relations, evidence, and reproducible formulas while preserving revision history.

[中文完整指南 / Chinese guide](README_CN.md)

## What it provides

- Stable entity and relation IDs with append-only revisions, history, diffs, snapshots, tombstones, and recovery.
- Markdown, structured records, and registered file representations. Entity content hashes and file-byte `sha256` hashes are separate.
- A restricted decimal Formula Expression Language (FEL), evaluated on read and traceable to its inputs.
- Progressive disclosure: search and views return short existing fields; `read` and `fetch` perform explicit deep reads.
- Exact search by default, opt-in fuzzy search, and optional budgeted semantic candidate recall.
- OKF `.md`/`.py` scanning without executing Python metadata.
- Read-only, budgeted Connector projections and bounded Turtle export.

Factbase stores project knowledge locally and provides a readable, searchable, revisioned fact layer.

See the [financial company research case study](docs/financial-research-case-study.md) for a practical workflow from source collection through evidence review and report updates.

### Current scope

- Storage: local SQLite with project files; Git remains an optional external collaboration tool.
- Integrations: bounded Turtle export, read-only budgeted Connectors, and optional vector candidate recall.
- Deliberate limits: no hosted HTTP/MCP service, Postgres backend, full OWL-DL engine, full SHACL validation, SPARQL execution, silent external refresh, automatic unit conversion, or automatic conflict resolution. Factbase does provide bounded RDFLib/OWL-RL and RDFS reasoning.

### Auto Ontology comparison

Auto Ontology patterns that are relevant beyond database discovery include grounding terms, relationships, and metrics; validating generated queries; lineage and certification; exposing one semantic layer through CLI/API/MCP; and learning from reviewed corrections. Factbase currently provides bounded local discovery/search, explicit evidence and revision history, read-back checks, and shared application semantics through its CLI and SDK. The other patterns are comparison points or future directions, not claims about unsupported Factbase implementation; hosted API/MCP, full query validation, and automated correction learning are not current features.

### Plugin declarations

An instantiated repository may keep optional service declarations in `.factbase/plugins.json`; this file contains only manifests and never knowledge data. Register a local JSON manifest with `plugin-register --path MANIFEST` (or `--manifest JSON`), inspect with `plugin-list`, and remove with `plugin-remove ID`. Supported kinds are `mcp`, `http`, `reasoner`, and `visualization`; transports are `stdio` and `http`. These operations validate and persist declarations only. Process launch, installation, authentication, and health checks are host responsibilities and are not implemented by Factbase.

## Quick start

Use the installed Skill directory and its existing Python environment. Requires Python 3.11+.

```sh
FACTBASE=/path/to/factbase
export FB="$FACTBASE/bin/factbase"
export PYTHON=/path/to/factbase/.venv/bin/python
mkdir -p /tmp/factbase-demo
cd /tmp/factbase-demo
$FB init
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB read rain
$FB check
```

For a developer checkout, install from source in a separate setup step:

```sh
git clone https://github.com/cp7553479/factbase.git
cd factbase
python3.11 -m venv .venv
.venv/bin/python -m pip install ./fb-cli
```

Use `--project DIR` to select a project. Confirm current commands with `$FB schema --json` and `$FB <command> --help`.

## Common operations

```sh
$FB search rain --limit 20
$FB search rain --fuzzy --limit 20
$FB discover rain --view summary --json
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
$FB sync --directory notes
$FB cite '@rain#1' --id proof --locator '{"offset":0,"quote":"15","line":1}'
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline
$FB view-query relation --limit 20 --budget 100 --json
$FB rdf-export --json --namespace https://example.org/factbase/
```

Agent references use `factbase://ID#REV`. Results can include `total`, `truncated`, `next_offset`, `missing`, and `unindexed`; inspect them before claiming completeness.

## CLI tutorial

All commands use `$FB [global options] <operation> ...`. Global options include `--project DIR`, `--safe`, and JSON output where supported. The authoritative complete parameter list is `$FB schema --json` and `$FB <operation> --help`.

### 1. Initialize and inspect

```sh
$FB init
$FB schema --json
$FB --help
```

### 2. Create entities and documents

```sh
$FB put rain observation '{"value":"15","value_type":"decimal"}' --id rain
$FB write note --path notes/rain.md --body 'Rain: `= @rain.value`'
$FB sync --directory notes
$FB resource sources/report.pdf
$FB import-text sources/notes.txt
```

An OKF directory may contain Markdown and Python metadata. Markdown needs YAML `type`; Python needs a literal `FACTBASE_ENTITY` or `ENTITY` mapping. Scanning does not execute Python. Use `okf-import`, `okf-catalog`, and `okf-export` only after checking their help output.

### 3. Search and read

```sh
$FB ls
$FB tree files --depth 2
$FB glob '**/*.md' --limit 20
$FB grep 'revenue' --pattern '**/*.md' --context 2
$FB search rain --limit 20
$FB search rain --fuzzy --limit 20
$FB find --kind observation --where '{"value":"15"}'
$FB resolve rain
$FB read rain --json
$FB read '@rain#1' --field body --line 1 --count 20
$FB fetch resource-id --max-bytes 100000
```

### 4. Relations and evidence

```sh
$FB relate edge1 observes rain station
$FB link rain station observes
$FB cite 'https://example.org/source' --id proof
$FB cite '@rain#1' --id proof2 --locator '{"offset":0,"quote":"15","line":1}'
$FB path rain station --depth 3 --budget 100
$FB trace rain --direction out --relation observes
$FB infer rain --impact --budget 100
```

### 5. Formulas and validation

```sh
$FB eval '@rain.value * 2'
$FB render note
$FB read note --trace
$FB describe rain
$FB vocabulary --json
$FB check
```

FEL is decimal arithmetic with object-field references and a small function set; it is not general-purpose code.

### 6. Revisions, snapshots, and recovery

```sh
$FB update rain 1 '{"value":"16"}' --reason correction
$FB edit note '15' '16' 1
$FB history rain
$FB diff rain 1 2
$FB snapshot baseline
$FB read rain --as-of baseline
$FB revert rain 1 --expected 2
$FB delete rain --expected 2
$FB recover rain
```

Always use the latest revision as `expected`; on conflict, read again and decide explicitly.

### 7. Dynamic observations

```sh
$FB observe 'Revenue FY2024' Acme revenue 1250.000000 '{"type":"interval","start":"2024-01-01","end":"2024-12-31"}' USD million --quality-status verified
$FB derive-observation 'Revenue estimate' '1 + 2' --unit million
```

`valid_time` is distinct from revision/snapshot `--as-of`; these commands do not fetch or refresh external data.

### 8. Read-only views and bounded external data

```sh
$FB discover revenue --view summary --limit 20 --budget 500 --json
$FB view-schema relation --json
$FB view-query relation --limit 20 --budget 100 --json
$FB connector-describe --json
$FB connector-query 'SELECT name FROM sqlite_master' --budget 20 --json
```

Views and Connector results are bounded projections, not facts written to the store.

### 9. Vector search and RDF export

```sh
$FB semantic-search revenue --limit 20 --budget 100 --json
$FB rdf-export --json --namespace https://example.org/factbase/
$FB rdf-export --json --namespace https://example.org/factbase/ --include-body
```

Semantic search requires an embedding provider and returns candidates only. Factbase provides bounded RDFLib/OWL-RL and RDFS reasoning with explainable entailments; it does not provide full OWL-DL, full SHACL validation, or SPARQL execution. RDF export is bounded Turtle with `losses`; broader standards processing belongs to external tools.

### 10. Drafts and atomic application

```sh
$FB draft observation
$FB apply '{"kind":"observation","name":"rain","content":{"value":"15"}}'
```

Use `--help` to confirm draft fields and apply payloads before automation.

## Python and architecture

See the [architecture map](docs/architecture.md) · [中文](docs/architecture_CN.md) for the `Locator`/`ObjectRef` model and the deliberately limited layer boundaries.

The import package is `factbase_cli`; CLI and SDK share `Factbase`. See [Python SDK](references/sdk.md). Core storage is SQLite under the project’s `.factbase/facts.sqlite`. Extensions live in `.factbase/app.py`, run with current permissions, and require review plus `fingerprint`/`trust`; `--safe` bypasses them.

The core is headless: domain/application service, adapters, SQLite store, OKF providers, bounded views, and optional vector/Connector boundaries. Future adapters must reuse the same service and transaction semantics; they are not implemented here.

## Development

```sh
cd fb-cli
python -m pip install -e '.[pdf]' pytest ruff
pytest
ruff check src tests
ruff format --check src tests
cd ..
git diff --check
```

- [AGENTS.md](AGENTS.md)
- [SKILL.md](SKILL.md)
- [Semantic contract](docs/semantic-contract.md) · [中文](docs/semantic-contract_CN.md)
- [Documentation audit](docs/documentation-audit.md) · [中文](docs/documentation-audit_CN.md)
- [SDK reference](references/sdk.md) · [中文](references/sdk_CN.md)