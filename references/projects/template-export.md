# Template export

`scripts/export_template.py` reads a project directory and writes a reusable template without opening the Store. It clears instance values in entity declarations and preserves the project's helpers and page sources.

After [installation](../../README.md#install), export a [SQLite query](../entities/sqlite_example.py) and its helper, then try the result in a separate project. The example creates a custom template under `$DEMO/templates/`. Only `init` uses `$DEMO` as its Skill root.

```sh
DEMO=$(mktemp -d)
SOURCE="$DEMO/source"
mkdir -p "$SOURCE/entities" "$SOURCE/helpers"
cp "$FB_ROOT/references/entities/sqlite_example.py" "$SOURCE/entities/"
cp "$FB_ROOT/references/entities/db.py" "$SOURCE/helpers/"
DEST="$DEMO/templates/example"
"$PYTHON" "$FB_ROOT/scripts/export_template.py" "$SOURCE" "$DEST" --redact Apple AAPL
FB_ROOT="$DEMO" "$FB" --project "$DEMO/project" init --template example
"$FB" --project "$DEMO/project" register entities --recursive
"$FB" --project "$DEMO/project" find tables --source-kind python --json
```

The export lists `files` and `skipped`. Expect one Python entity named `sqlite_example` in the new project. The [directory summary](../entities/directory-readme.md) is optional. To export a working project, set `SOURCE` to its root and choose a fresh `DEST` outside it. Use `--include .yaml .toml` only for text you intend to copy verbatim. Redaction checks run before writing and report the files or paths that blocked the export.

## What is kept

| Content | Result |
| --- | --- |
| Directory structure | Preserved, with relative paths. |
| `.py` files | Kept as they are, except the `FACTBASE_ENTITY` declaration. |
| `.md` files | YAML field names kept at every level, comments removed, every value cleared, body removed. A file without a YAML header, or with a header of comments only, is exported empty; a header that is not a mapping fails with `FILE: expected YAML mapping`. |
| `.env`, `.env.example` | Merged into `.env.example` with variable names only. |
| `.factbase/web/` | Page sources, templates and static files keep their original bytes, including binary assets. The local file exclusions below still apply. |
| Local files | Skip the rest of `.factbase/`, other hidden paths, virtual environments, caches, `node_modules`, `repositories.json`, SQLite files, `.log`, `.key`, `.pem`, `credentials.json` and `secrets.json`. |
| Symlinks | Skipped and never followed. |
| Other files outside `.factbase/web/` | Skipped unless `--include` names their suffix. Included files must be UTF-8 text. |

`--include` does not override local file exclusions. An empty directory such as `data/` survives without its database. Check that page code and assets contain only content intended for reuse.

## Template metadata

Mark a file whose `rdfs:label` and `rdfs:comment` describe the template's role with `template: true`. Export then keeps the fields that let a reader discover what the file is for.

| Field | `template: true` | Otherwise |
| --- | --- | --- |
| `url`, `parameters`, `template` | kept | kept |
| `rdfs:label`, `rdfs:comment`, `rdf:type`, `keywords`, `aliases` | kept | cleared |
| every other field, at any depth | key kept, value cleared | key kept, value cleared |

Cleared values become `''` for scalars and `[]` for lists. A cleared top-level `id` or `rdf:type` is left out instead, because `register` can infer an ID and the Store rejects an empty type. Company names, tickers, amounts, dates, identifiers, people, and data sources are instance values: keep them out of the role fields and store them in their own field or in the body. See the [SQLite declaration](../entities/sqlite_example.py) for an example.

Python code is not rewritten. A company name inside a query or a condition stays in the exported script, so remove such values before exporting or name them with `--redact`, which aborts the export when an exported file's text or name contains the term in any letter case. A matching directory or file name is reported as `PATH contains TERM`; the script never renames a path, because Python entities declare their `url`.

## Credential check

Before writing, every line of the template, page code included, is checked for a quoted value assigned to a name such as `PASSWORD`, `API_KEY`, `TOKEN`, or `SECRET`, a URL with an embedded `password`, and known key formats such as an AWS access key ID, a `sk-` key, a GitHub token, or a private key block. A match aborts the export; there is no override. Reword or remove the line. The check is a safety net for common shapes, not a proof that a template is free of secrets: review the result before publishing it.

## Use an exported template

To use `init --template NAME`, export to `$FB_ROOT/templates/NAME/` or set `FB_ROOT` for that command as shown above. The command [copies missing files](web-server.md#templates), including any pages. For a template outside a `templates/` directory, copy the helper modules, entity files, `.factbase/web` and `.env.example` into the project manually.

Fill in the Markdown and Python declarations, then use `register PATH` for a single file or `register entities --recursive` for the directory. Registration leaves existing files in place. The template excludes the project graph, so add the supported relations for this project explicitly.

If the template includes `.factbase/web/`, [register the new project](web-server.md#register) in `$FB_ROOT/fb-cli/repositories.json` under the Skill you use to run `serve`. The SQLite example has no web app.
