# Pin a reference to a source revision

A node ID identifies an object. An `ObjectRef` can fix its revision. A reference stores the target, its revision and a locator that selects a position inside the referenced content. Run the example in an empty project after [installing Factbase](../../README.md#install). Review the [measurement types](observation-types.md) before registering them.

```sh
"$FB" init
mkdir -p types
cp -n "$FB_ROOT/references/modeling/Observation.md" "$FB_ROOT/references/modeling/MoneyObservation.md" types/
"$FB" register types/Observation.md --expected 0
"$FB" register types/MoneyObservation.md --expected 0
printf '%s\n' 'Sample revenue 125.00 USD million for Example Co, FY2024.' > statement.md
"$FB" register statement.md
"$FB" write '{"value":{"subject":"Example Co","metric":"revenue","period":"FY2024","value":"125.00","currency":"USD","unit":"百万美元"}}' --rdf-type money_observation --id revenue --rdfs-label 'Sample revenue' --dcterms-references '[{"id":"statement","rev":1,"locator":{"field":"body","line":1,"offset":15,"quote":"125.00"}}]'
"$FB" add statement supports revenue
"$FB" read '@revenue#1' --field value --json
"$FB" references '@revenue#1' --json
"$FB" log revenue --json
"$FB" read '@statement#1' --field body --line 1 --count 1 --json
"$FB" check --json
```

The reference pins `statement#1`. Its quote starts at character offset 15 of the body, counting from zero. Lines and pages start at one. Removing the current `supports` triple leaves the revision and its reference intact.

A URL source is a record that keeps the URL. Factbase records a URL without fetching or verifying the page. See the [source guide](../../docs/source-evidence-guide.md) for a URL example and conflicting sources.

## Files and history

The content hash describes normalized content. The separate file SHA-256 covers the original bytes. After external edits, register the same path again. A historical file read can fail when its bytes are unavailable. For a Python entity, use `--raw` to inspect stored registration metadata without executing code.

Back up project files together with `.factbase/facts.sqlite`. The Store owns immutable node revisions and the current graph. A fixed read omits live triples. `check` reports broken references, drift and constraint violations. A locator is recorded as written; Factbase checks that the target and its revision exist and leaves the locator for the reader to compare with the source. Use [the architecture guide](../../docs/architecture.md#state-and-identity) for storage and recovery boundaries.
