# Directory browsing

`list` shows one directory level at a time. Use it when the Agent knows where to look, and `search` when it knows what to look for; the two never substitute for each other.

```sh
$FB list --json
$FB list /files --json
$FB list /files/entities --json
$FB list /types/company --offset 50 --limit 50 --json
```

## Roots

| Path | Holds |
| --- | --- |
| `/files` | Registered files in their project directories. |
| `/entities` | Knowledge nodes by ID. Type definitions are listed under `/types`. |
| `/relations` | Relations by ID. |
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
- `description` is the entity's declared description. A directory has one when a `README.md` directly inside it is registered: its `description`, else the first text line of its body.
- Python entities carry `source_kind: "python"`; listing them never executes them.

## Bounds

`path` defaults to `/`. `depth` (default 1) sets how many levels one call returns, `limit` (default 50) and `offset` page the result, and `as_of` lists the tree as it stood at an ISO timestamp. Read `total`, `truncated`, and `next_offset` and follow `next_offset` until `truncated` is `false`. A directory is listed only when it holds registered knowledge, and an unknown path answers `unknown virtual path: PATH`.
