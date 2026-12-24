# Template export

`scripts/export_template.py` turns a finished project into a template that keeps its directories, Python entities, and helper modules while removing instance values and secrets. It is a Skill script, not a Factbase operation: it reads the project directory and never opens the Store.

```sh
.venv/bin/python scripts/export_template.py PROJECT NEW_TEMPLATE
.venv/bin/python scripts/export_template.py PROJECT NEW_TEMPLATE --include .yaml .toml --redact Apple AAPL
```

Run it with an interpreter that has Factbase installed. `NEW_TEMPLATE` must be absent or empty. The report lists `files` written and `skipped` paths; an error names every `file:line` or path that blocked the export and nothing is written.

## What is kept

| Content | Result |
| --- | --- |
| Directory structure | Preserved, with relative paths. |
| `.py` files | Kept as they are, except the `FACTBASE_ENTITY` declaration. |
| `.md` files | YAML field names kept at every level, comments removed, every value cleared, body removed. A file without a YAML header, or with a header of comments only, is exported empty; a header that is not a mapping fails with `FILE: expected YAML mapping`. |
| `.env`, `.env.example` | Merged into `.env.example` with variable names only. |
| Dot-directories, `venv`, `node_modules`, `__pycache__` | Skipped: `.git`, `.factbase`, and `.claude` never leave the project. |
| Symlinks | Skipped and never followed. |
| Any other file | Skipped unless its suffix is given with `--include`, which copies the text file verbatim. |

Databases and activity logs are excluded by default: a SQLite file or a `.jsonl` log leaves only through an explicit `--include`. Git history and Factbase revisions live in `.git/` and `.factbase/`, which are never exported. An empty directory is kept, so a path such as `data/` survives without its database.

## Template metadata

Mark a file whose `name` and `description` describe the template's role with `template: true`. Export then keeps the fields that let a reader discover what the file is for.

| Field | `template: true` | Otherwise |
| --- | --- | --- |
| `url`, `parameters`, `template` | kept | kept |
| `name`, `description`, `type`, `keywords`, `aliases` | kept | cleared |
| every other field, at any depth | key kept, value cleared | key kept, value cleared |

Cleared values become `''` for scalars and `[]` for lists. A cleared top-level `id` or `type` is left out instead, because `write` supplies the ID of a Markdown file and the Store rejects an empty type. Company names, tickers, amounts, dates, identifiers, people, and data sources are instance values: keep them out of the role fields and store them in their own field or in the body. The reference template under [`references/templates/research-project/`](templates/research-project/) is written in this form.

Python code is not rewritten. A company name inside a query or a condition stays in the exported script, so remove such values before exporting or name them with `--redact`, which aborts the export when an exported file's text or name contains the term in any letter case. A matching directory or file name is reported as `PATH contains TERM`; the script never renames a path, because Python entities declare their `url`.

## Credential check

Before writing, every line of the template is checked for a quoted value assigned to a name such as `PASSWORD`, `API_KEY`, `TOKEN`, or `SECRET`, a URL with an embedded `password`, and known key formats such as an AWS access key ID, a `sk-` key, a GitHub token, or a private key block. A match aborts the export; there is no override. Reword or remove the line. The check is a safety net for common shapes, not a proof that a template is free of secrets: review the result before publishing it.

## Use an exported template

Copy `helpers/`, the Python entities, and `.env.example` into the project and register the entities with `register PATH`. A Markdown file in the template is a form: fill in its values and register it with `write ID --path PATH --body`, which creates the file. `write` fails with `changed or occupied` when a file already sits at that path, so do not copy Markdown skeletons into the project before registering them.
