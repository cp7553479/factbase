# Directory browsing

`ls` shows registered children of a directory. Use `find` to select nodes by stored fields or body. Run these commands in the [quick start](../README.md#quick-start) project.

```sh
"$FB" ls --json
"$FB" ls /files --json
"$FB" ls /files/notes --depth 2 --json
"$FB" ls /types/company --offset 50 --limit 50 --json
```

## Roots

| Path | Holds |
| --- | --- |
| `/files` | Registered files in their project directories. |
| `/entities` | Knowledge nodes by ID. Type definitions are listed under `/types`. |
| `/types` | Type definitions; `/types/TYPE` lists the nodes of that type. |
| `/topics` | The topic hierarchy and its members. |
| `/views` | Read-only projections of every node. |

## Children

Each child carries the fields that let the Agent decide the next step without a read:

```json
{
  "name": "Apple China Revenue",
  "description": "Apple revenue in China by fiscal year",
  "url": "entities/apple_china_revenue.py",
  "directory": false,
  "id": "apple_china_revenue",
  "type": "entity",
  "ref": "@apple_china_revenue#1"
}
```

- `directory` is `true` for a directory the Agent can list and `false` for an entity the Agent can `read` by `id`.
- `url` is the project-relative path of a file, or the virtual path of a directory.
- `description` is the entity's declared description. For a project directory, `ls` uses the registered file named exactly `README.md` directly inside that directory. Its declared description takes precedence over the first text line of its body.
- Python entities carry `source_kind: "python"`; listing them never executes them.

## Bounds

`path` defaults to `/`. `depth` selects 1 through 32 levels in breadth-first order and defaults to one. `ls notes` is shorthand for `ls /files/notes`. When a real directory shares a virtual root name, use `ls /files/entities` to browse the registered files under `entities/`. Use `limit` (default 50) and `offset` to page results, or `as_of` to select the tree at an ISO timestamp. Read `total`, `truncated`, and `next_offset` and follow `next_offset` until `truncated` is `false`. A directory is listed only when it holds registered knowledge, and an unknown path answers `unknown virtual path: PATH`.
