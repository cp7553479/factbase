# factbase-cli

This directory contains the standalone Factbase CLI package. The project-level documentation is bilingual:

- [English project guide](../README.md)
- [中文项目指南](../README_CN.md)
- [Python SDK reference](../references/sdk/README.md)

From the repository root, use the [installation steps](../README.md#install) with Python 3.11 or later. The distribution is `factbase-cli`, the Python import is `factbase_cli` and the installed command is `factbase`. Choose the `pdf` extra for PDF text and the `web` extra for `factbase serve`.

Run in an empty project directory to inspect the installed contract.

```sh
"$FB" schema --json
"$FB" register --help
```

The CLI and SDK use local SQLite storage. For [project pages](../references/projects/web-server.md), export `FB_ROOT` pointing to the Skill directory so the installed command can find `fb-cli/repositories.json` and [`templates/`](../templates/). Use `factbase serve --registry FILE` for a standalone registry.
