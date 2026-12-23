# factbase-cli

This directory contains the standalone Factbase CLI package. The project-level documentation is bilingual:

- [English project guide](../README.md)
- [中文项目指南](../README_CN.md)
- [Python SDK reference](../references/sdk.md)

Install from the repository root with:

```sh
python3.11 -m pip install ./fb-cli
factbase --help
```

The import package is `factbase_cli`; the console command is `factbase`. Confirm available operations with `factbase schema --json` and each operation's `--help`. Core storage is local SQLite; this package does not provide a hosted HTTP/MCP service.
