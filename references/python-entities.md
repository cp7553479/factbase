# Python entities

A Python entity is a project file whose `get(context, params)` returns live data each time the entity is read. Use it for knowledge that is better queried than copied, such as rows of a database.

## Declare the entity

The file holds one top-level `FACTBASE_ENTITY` literal and one `get` function:

```python
from helpers import db

FACTBASE_ENTITY = {
    "name": "Apple China Revenue",
    "description": "Apple revenue in China by fiscal year",
    "url": "entities/apple_china_revenue.py",
    "keywords": ["Apple", "China", "revenue"],
    "aliases": ["china-revenue"],
    "parameters": {"year": "fiscal year to return, for example FY2024"},
    "source": {"name": "financial_db", "description": "Internal reporting database"},
    "author": "research-team",
}


def get(context, params):
    sql = "SELECT fiscal_year, revenue FROM china_revenue WHERE fiscal_year = ?"
    return {"sql": sql, "rows": db.query(context["project"], "sqlite", sql, (params["year"],))}
```

- `name`, `description`, and `url` are recommended and may be left out or empty. Whitespace around them is trimmed, and a blank or non-string value counts as absent. A declared `name` names the entity; without one the ID does. Results always report the registered path as `url`, and a declared `url` must equal that path.
- `description` says what knowledge the entity provides; `search` and `list` return it when it is there. `keywords`, `aliases`, and `parameters` help discovery and reading. Every other field is kept as given: `source` names where the data comes from and `author` who maintains the entity.
- A declared `type` is the entity's semantic type, as in a Markdown header, and `register --type` overrides it. Without one the type is `entity`. Do not declare `kind`: the Store would read it as the type, so `register` rejects it with `declare type, not kind, in FACTBASE_ENTITY`.
- The declaration must be a dict literal. Factbase reads it with `ast.literal_eval` and never imports the file to learn what it declares.

## Register and revise

```sh
$FB register entities/apple_china_revenue.py --json
$FB register entities/apple_china_revenue.py --id revenue --type dataset
```

The ID defaults to the file name without `.py` and names the entity when the file declares no `name`. The declared metadata is stored with the registration, which records the SHA-256 of the bytes. After editing the file, register it again with the current revision:

```sh
$FB register entities/apple_china_revenue.py --expected 1
```

`put NAME TYPE '{"path": "entities/apple_china_revenue.py"}'` registers the same file when the file declares no `name` or the same one, and `write ID --expected REV` re-registers a file that is already registered.

The SDK exposes the same two operations:

```python
from factbase_cli import Factbase

kb = Factbase("PROJECT")
kb.register("entities/apple_china_revenue.py")
rows = kb.read("apple_china_revenue", params={"year": "FY2024"})["data"]["rows"]
```

## Read

A live `read` runs `get` once in a fresh child process and returns its value:

```sh
$FB read apple_china_revenue --params '{"year": "FY2024"}' --json
{
  "id": "apple_china_revenue",
  "ref": "factbase://apple_china_revenue#1",
  "name": "Apple China Revenue",
  "type": "entity",
  "url": "entities/apple_china_revenue.py",
  "refreshed_at": "2026-12-23T10:15:04.512000+00:00",
  "data": {"sql": "SELECT ...", "rows": [{"fiscal_year": "FY2024", "revenue": "66.72"}]}
}
```

| Input to `get` | Value |
| --- | --- |
| `context["id"]` | Entity ID. |
| `context["project"]` | Absolute path of the project root. |
| `params` | The decoded `--params` object, `{}` when omitted. It must be a JSON object. |

Return a dict, a list, or a scalar; a value that is not a dict is returned as `{"data": value}`. Values are encoded to JSON in this order: `Decimal` as an exact decimal string, `date`/`datetime`/`time` as ISO 8601, sets as sorted lists, and any other object as `str(value)`. NaN and infinity are rejected.

| Option | Default | Effect |
| --- | --- | --- |
| `--timeout` | 10 | Seconds the child process may run. |
| `--max-rows` | 1000 | Rows of a `rows` list to keep; more rows are cut and `truncated: true` is added to `data`. |
| `--max-bytes` | 1000000 | Largest result accepted; a larger result fails with `result exceeds max_bytes=N`. |

A result is a live representation, not a stored fact. `read ID --raw` returns the stored registration with the declaration in `provenance.meta`; `--rev` and `--as-of` return the registration of that revision and never execute. Only a live read accepts `--params`; anywhere else it fails with `params applies only to a live read of a Python entity`, so a stored registration is never mistaken for a result.

## What runs, and when

- The child uses the interpreter that runs Factbase, with the project root as working directory and first on `sys.path`. Import project helpers by their package path, as in `from helpers import db`, and install drivers such as `psycopg` or `pymysql` into that interpreter. A project module that has the name of a standard-library module shadows it.
- Only the registered revision is executed, taken from bytes that the Store has hash-verified. An edited file runs after it is registered again.
- `print()` output, tracebacks, and anything native libraries write goes to stderr. A failing `get` prints its traceback and the CLI reports `{"error": "provider ID failed: ErrorType: message"}` with exit code 2.
- `search`, `list`, and `schema` never execute an entity. Search returns its metadata with `source_kind: "python"`, so the Agent chooses what to run.

## Trust

Registering a Python entity trusts it. The code runs with the permissions of the Factbase process; the options above bound waiting time and result size, not what the code can do. An arbitrary `.py` file is never executed: `register` answers `not a declared Python entity: PATH` unless the file carries a top-level `FACTBASE_ENTITY` dict literal (`FACTBASE_ENTITY must be a dict literal` when the literal is of another type), and `--safe` refuses a live read with `python entity execution is skipped by --safe; add --raw for the stored registration`.
