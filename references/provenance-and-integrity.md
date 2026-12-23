# Provenance and integrity boundaries


## Store and revisions



## Source, evidence, and locator


`locator` identifies a bounded position in a source or resource. URLs can be registered as citations, but Factbase does not fetch them. Pinned object references and evidence revisions must remain pinned when the contract requires historical reproducibility.

## Hashes and files

Node `content_hash` covers normalized knowledge content. A registered file's SHA-256 covers its original bytes. These hashes are distinct. Store verifies registered bytes before reading them, stages changes, and uses atomic replacement/reconciliation. Do not read around Store or mutate managed files outside its file boundary.

`check` audits references, citations, formulas, integrity, and document drift. Diagnostics are bounded and must remain visible. A failed or missing resource is not silently substituted with different historical content.

## Single truth boundary
