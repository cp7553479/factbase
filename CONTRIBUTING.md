# Contributing to Factbase

Issues and pull requests are welcome. This guide states the requirements for filing an issue; the pull request workflow follows the engineering rules referenced at the end.

## Before filing

1. Search existing open and closed issues. If a report covers the same command, page or behavior, add your details to that issue instead of opening a new one.
2. Consult the relevant documentation page first. The [documentation index](docs/README.md) lists the guides for registration, retrieval, references and [Normal](templates/Normal/README.md).
3. File one problem per issue. Unrelated failures belong in separate issues.

## What belongs in an issue

- A command fails, returns output that contradicts its documentation, or leaves the project in a state the documentation does not describe.
- A documentation page is outdated, incorrect or unclear.
- A capability is missing for a problem that the current operations, types or extensions cannot express.

If the documentation does not answer a usage question, the question may be filed as an issue. State what you tried and where the documentation fell short.

## Bug reports

A bug report must contain the following. Reports missing the reproduction or the full output cannot be acted on and may be closed until the information is added.

1. **Steps to reproduce.** The exact commands, copy-pasted, starting from a clean project directory. Do not summarize or paraphrase.
2. **Expected result** and **actual result**, stated separately.
3. **Full output**, including JSON and standard error. Do not excerpt only the error line.
4. **Environment.** Operating system, Python version (`.venv/bin/python --version`), package version (`.venv/bin/python -c "from importlib.metadata import version; print(version('factbase'))"`), and whether `--safe` was used.
5. **Scope.** Where the commands ran: the project directory, `--project DIR`, and whether the failure involves a template.
6. **A minimal reproduction.** Use fictional data only. Remove credentials, private paths and real research material before pasting.

## Documentation issues

1. The page path and section heading, for example `references/retrieval/retrieval.md` under "Paging".
2. The sentence that is wrong, quoted exactly.
3. What is wrong: outdated, incorrect or unclear.
4. The correction you expect, or the result you measured. A report that includes the output of the documented commands is resolved fastest.

## Feature requests

1. The problem you need to solve, stated before any proposed solution.
2. What you already tried: the operations, types or extensions, with the exact command or definition.
3. The behavior you expect, with an example command where possible.
4. Why the existing mechanisms cannot express the need, referencing the [operation reference](references/sdk/api-reference.md) or `--safe schema --json` where relevant.

## Security

Do not report behavior that appears exploitable in a public issue. Use GitHub's private security advisory, available under this repository's Security tab, or contact the maintainer directly. Include the reproduction detail a bug report requires.

## Scope

Issues on this repository cover its code, templates and documentation. Questions concerning the contents of a specific knowledge base, its data quality or its research conclusions belong to the project that owns the data and are out of scope here.

## Pull requests

Pull requests follow the [engineering rules](AGENTS.md) and the checks described in the [development section](README.md#development) of the README. Keep a change focused, update affected examples and documentation, and include the checks you ran.
