# Python entities

A Python entity is a project file whose `get(context, params)` returns live data each time the entity is read. Use it for knowledge that is better queried than copied, such as rows of a database.

## Declare the entity

Follow [Install](../../README.md#install) to set `FB_ROOT`, `PYTHON` and `FB`. Use the `sqlite3` command to prepare a temporary project with one synthetic row. The helper runs under the project root and opens the database read-only.

```sh
DEMO=$(mktemp -d)
cd "$DEMO"
mkdir entities helpers
cp "$FB_ROOT/references/entities/db.py" helpers/
export SQLITE_PATH=knowledge.sqlite
sqlite3 knowledge.sqlite "CREATE TABLE china_revenue(fiscal_year TEXT, revenue TEXT);
INSERT INTO china_revenue VALUES ('FY2024','66.72');"
"$FB" init
```

Save the following as `entities/apple_china_revenue.py`. It declares one top-level `FACTBASE_ENTITY` literal and one `get` function.

```python
from helpers import db

FACTBASE_ENTITY = {
    "rdfs:label": "Apple China Revenue",
    "rdfs:comment": "Apple revenue in China by fiscal year",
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

- `rdfs:label`, `rdfs:comment`, and `url` are recommended and may be left out or empty. Whitespace around them is trimmed, and a blank or non-string value counts as absent. A declared `rdfs:label` names the entity and a declared `title` does not; without a `rdfs:label` the ID does. Data written with the entity may not give it another name: that fails with `entity name mismatch: NAME`. Results always report the registered path as `url`, and a declared `url` must equal that path.
- `rdfs:comment` says what knowledge the entity provides; `find` and `ls` return it when it is there. `keywords`, `aliases`, and `parameters` help discovery and reading. `aliases` must be a list of names: any other value, such as `null`, a string, or a list with a blank member, declares no alias and leaves every other entity resolvable. Keep aliases distinct: when two entities declare the same one, `resolve` returns both. Every other field is kept as given: `source` names where the data comes from and `author` who maintains the entity.
- Declare the type ID with `rdf:type`, which defaults to `entity`. The `register --rdf-type` option overrides it for that call only. A top-level `kind` field prevents registration, including during a directory scan.
- The declaration must be a dict literal. Factbase reads it with `ast.literal_eval` and never imports the file to learn what it declares.

## Register and revise

```sh
"$FB" register entities/apple_china_revenue.py --json
```

To choose a custom ID and type in a separate fresh project, use `"$FB" register entities/apple_china_revenue.py --id revenue --rdf-type dataset` as the first registration. Read `revenue` there and repeat `--rdf-type dataset` to retain the override. The remaining examples use the default ID and type.

`PATH` is the file's canonical project-relative path. An absolute path, `..`, a non-canonical form such as `./entities/x.py`, or a path through a symlink fails with `unsafe path`, `invalid resource path`, or `unsafe symlink`, and nothing is written.

Factbase plans the path, declaration, type, ID, expected revision and local ontology constraints before any policy hook, middleware, content handler or validator runs. Examples of rejected inputs include inline relations, invalid definition fields, missing required fields, an explicit empty `--rdf-type` or `--id`, and an ID that would take the place of an implicit type. Use `add` to connect registered IDs.

A project extension may extract a field such as `extracted` from the file. Factbase checks that field against the entity's type once the handler has returned, so a value the type does not accept refuses the registration and nothing is written.

The ID comes from `--id` or the declared `id`, which must agree. Subsequent registrations reuse the path binding, including a custom ID. A new file with neither uses the file stem. Registration records the SHA-256 of the bytes. Register again after an edit, optionally pinning the current revision as shown below.

```sh
"$FB" register entities/apple_china_revenue.py --expected 1
```

Use `--expected 0` to require creation. An unchanged file with unchanged metadata keeps its revision. To register a directory of Markdown and declared Python files together, use `$FB register entities --recursive`. Plain Python helpers are skipped. A missing or invalid declaration on a previously registered Python entity aborts the batch.

In the same project, run this with `"$PYTHON"` to register and read through the SDK.

```python
from factbase_cli import Factbase

kb = Factbase(".")
kb.register("entities/apple_china_revenue.py")
rows = kb.read("apple_china_revenue", params={"year": "FY2024"})["data"]["rows"]
print(rows)
```

## Read

A live `read` runs `get` once in a fresh child process and reports `refreshed_at` beside the value. Live reads accept `--format json` or `--format text`. Use `--view types` to inspect the pinned type chain without executing Python, and `--raw` for the stored registration.

```sh
"$FB" read apple_china_revenue --params '{"year": "FY2024"}' --json
```

Selected output fields are shown below.

```json
{
  "id": "apple_china_revenue",
  "ref": "factbase://apple_china_revenue#1",
  "rdfs:label": "Apple China Revenue",
  "rdf:type": "entity",
  "url": "entities/apple_china_revenue.py",
  "data": {"sql": "SELECT fiscal_year, revenue FROM china_revenue WHERE fiscal_year = ?", "rows": [{"fiscal_year": "FY2024", "revenue": "66.72"}]}
}
```

| Input to `get` | Value |
| --- | --- |
| `context["id"]` | Entity ID. |
| `context["project"]` | Absolute path of the project root. |
| `params` | The decoded `--params` object, `{}` when omitted. It must be a JSON object. Explicit `null` fails before the entity runs. |

Return a dict, a list, or a scalar; a value that is not a dict is returned as `{"data": value}`. Values are encoded to JSON in this order: `Decimal` as an exact decimal string, `date`/`datetime`/`time` as ISO 8601, sets as sorted lists, and any other object as `str(value)`. NaN and infinity are rejected.

| Option | Default | Effect |
| --- | --- | --- |
| `--timeout` | 10 | Positive integer number of seconds the child process may run. |
| `--max-rows` | 1000 | Nonnegative row count. Excess rows set `data.truncated` to true. |
| `--max-bytes` | 1000000 | Positive byte limit. A larger result fails with `result exceeds max_bytes=N`. |

A result is a live representation, not a stored fact. `read ID --raw` returns the stored registration with the declaration in `provenance.meta`. `--rev` and `--as-of` return the selected registration without executing it. If the file bytes for that revision are unavailable, use `--raw` to inspect its stored metadata. Only a live read accepts `--params`; anywhere else it fails with `params applies only to a live read of a Python entity`, so a stored registration is never mistaken for a result.

## What runs, and when

- The child uses the interpreter that runs Factbase, with the project root as working directory and first on `sys.path`. Import project helpers by their package path, as in `from helpers import db`, and install drivers such as `psycopg` or `pymysql` into that interpreter. A project module that has the name of a standard-library module shadows it.
- Only the registered revision is executed, taken from bytes that the Store has hash-verified. An edited file runs after it is registered again.
- `print()` output, tracebacks, and anything native libraries write goes to stderr. A failing `get` prints its traceback and the CLI reports `{"error": "provider ID failed: ErrorType: message"}` with exit code 2.
- `ls`, `find`, graph queries, field excerpts and `schema` never execute entities. Use `find --source-kind python` to inspect declarations.

## Execution permissions

Review the entity and its imported helpers before a live read. They run with the permissions of the Factbase process. The options above limit waiting time and result size. An arbitrary `.py` file is never executed: `register` answers `not a declared Python entity: PATH` unless the file carries a top-level `FACTBASE_ENTITY` dict literal (`FACTBASE_ENTITY must be a dict literal` when the literal is of another type), a registered Python entity that loses its declaration is refused the same way by `register` and by `write` with a `path`, and `--safe` refuses a live read with `python entity execution is skipped by --safe; add --raw for the stored registration`.
