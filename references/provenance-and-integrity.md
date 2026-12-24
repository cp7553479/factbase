# Pin evidence to a source revision

A node ID identifies an object. An `ObjectRef` can fix its revision. A locator selects a position inside the cited content. Run the example in an empty project after [installing Factbase](../README.md#install).

```sh
"$FB" init
printf '%s\n' 'Sample revenue 125.00 USD.' > statement.md
"$FB" register statement.md
"$FB" cite '@statement#1' --id revenue_line --locator '{"field":"body","line":1,"offset":15,"quote":"125.00"}'
"$FB" put 'Sample revenue' claim '{"value":{"amount":"125.00","currency":"USD"}}' --id revenue --evidence '["revenue_line"]'
"$FB" add revenue_line supports revenue
"$FB" read revenue --trace --json
"$FB" read '@statement#1' --field body --line 1 --count 1 --json
"$FB" check --json
```

The citation pins `statement#1`. Its quote starts at character offset 15, counting from zero. Lines and pages start at one. The claim pins the citation revision. Removing the current `supports` triple leaves the revision and its evidence intact.

For a URL, `cite` records the supplied locator and metadata without fetching or verifying the page. See the [source guide](../docs/source-evidence-guide.md) for URL examples and conflicting sources.

## Files and history

The content hash describes normalized content. The separate file SHA-256 covers the original bytes. After external edits, register the same path again. A historical file read can fail when its bytes are unavailable. For a Python entity, use `--raw` to inspect stored registration metadata without executing code.

Back up project files together with `.factbase/facts.sqlite`. The Store owns immutable node revisions and the current graph. A fixed read omits live triples. `check` reports broken references, citation mismatches, drift, constraint violations and formula errors. Use [the architecture guide](../docs/architecture.md#state-and-identity) for storage and recovery boundaries.
