# Query facts by time

Use this project extension for events, observations and relationships that have their own evidence. A person, an organization and their ordinary graph edges can stay unchanged.

## Enable in a trusted project

Work at the project root after applying [Normal](../README.md). Set `FB` to the Factbase executable. Review `temporal/__init__.py` before enabling it. For a new project with no application, create `.factbase/app.py` containing this line.

```python
from temporal import app
```

If you already define an application, add these lines after creating it.

```python
import temporal
app.include(temporal.app)
```

Run `"$FB" register temporal/Fact.md` to use the example class. You can also use your own classes. The extension reserves the optional `temporal` record on each node. It validates time roles on writes. Safe mode skips project code, including validation and the command.

## Select a period or an instant

```sh
"$FB" write '{"value":{"temporal":{"period":{"start":"2025-07-01","through":"2025-09-30"}},"amount":"42"}}' \
  --id quarter --rdf-type temporal_fact --rdfs-label Quarter
"$FB" temporal --role period --when '{"start":"2025-07-01","end":"2025-10-01"}' --relation equals
"$FB" temporal --role period --when '{"at":"2025-09-30"}'
```

Both queries return `quarter`. The first selects the whole quarter, excluding a nine-month total with the same last day. The second finds facts intersecting that day. The amount still belongs to the quarter. Use `equals` with `{"at":"2025-09-30"}` for a closing count and with the whole quarter for an average. A one-day flow uses equal `start` and `through` dates and stays distinct from an instant.

In Python, call `kb.call("temporal", role="period", when={"at":"2025-09-30"})`. Filter by exact `rdf_type` if needed. Each hit gives the stored properties, ID and revision. Use `read` with that revision for content. Pages use `offset`, `limit` (1–1000) and `next_offset` after filtering. Hold `as_of` fixed across pages if the project is changing.

### Time roles and boundaries

Give each role its own value, for example `{"temporal":{"event":{"at":"2025-09"},"computed":{"at":"2025-10-01T08:00:00+08:00"}}}`. Choose a role explicitly in each query.

- Use a month (`YYYY-MM`), a calendar date (`YYYY-MM-DD`) or a timestamp with seconds, up to six fractional digits and `Z` or an explicit offset. Use the same precision for both boundaries. Queries skip other precisions. Timestamps compare by instant. Keep calendar values in one project calendar per role.
- Use `at` for a point. Intervals include `start` and exclude `end`. For an inclusive last day, use `through`. Comparison and export advance it to the next date. The original fields retain the source wording.
- With only `start`, only the start is confirmed. Add `confirmed` for evidence of continuous validity through that value. Later status remains unknown. Only complete intervals and instants can be query inputs.

For stored interval [a,b) and query [c,d), choose the relation from the stored fact's perspective.

| Relation | Meaning |
| --- | --- |
| `intersects` (default) | Any shared time, including containment and equality. Adjacent intervals share none. |
| `contains` | The fact covers the entire query, including equal boundaries. |
| `equals` | The same instant or the same complete interval. |
| `meets` | b = c, with both intervals complete. |
| `overlaps` | a < c < b < d, the directed `time:intervalOverlaps` relation between complete intervals. |

Each hit supplies a [W3C OWL-Time](https://www.w3.org/TR/2017/REC-owl-time-20171019/) fragment under `time:hasTime`. Use the response context for the prefixes and the hit's role to choose a project predicate during RDF export. `time:Instant` carries a typed date, year-month or timestamp. `time:ProperInterval` links two instants. An incomplete `time:Interval` omits `time:hasEnd`. Confirmation stays in project fields. No duration arithmetic, inference or persistent date nodes are involved.

## Trace a relationship

Create one record per continuous term. With existing participant and evidence IDs, run the following command.

```sh
"$FB" write '{"value":{"temporal":{"tenure":{"start":"2025-01-01","confirmed":"2025-06-30"}}}}' \
  --id term2 --rdf-type temporal_fact --rdfs-label Appointment \
  --dcterms-references '[{"id":"person","locator":{"role":"member"}},{"id":"org","locator":{"role":"organization"}},{"id":"chair","locator":{"role":"role"}},{"id":"notice","locator":{"role":"evidence"}}]'
"$FB" references term2 --rev 1
```

Read each returned ID at its pinned revision. Use a new ID for reappointment. Correct a term by writing to its ID with `--expected` and the revised evidence. Separate conflicting claims by ID. Fixed references preserve roles across revisions without creating triples. The time query never reads graph edges.

## Separate disclosure and local history

```sh
"$FB" write '{"value":{"temporal":{"published":{"at":"2026-03-20T10:00:00Z"}}}}' --id release --rdf-type source --rdfs-label Release
"$FB" write '{"value":{"temporal":{"year":{"start":"2025-01-01","through":"2025-12-31"}},"amount":100,"correction":0}}' \
  --id annual --rdf-type temporal_fact --rdfs-label Annual --dcterms-references '[{"id":"release","locator":{"role":"publication"}}]'
"$FB" write '{"value":{"temporal":{"published":{"at":"2026-05-10T10:00:00Z"}}}}' --id amendment --rdf-type source --rdfs-label Amendment
"$FB" write '{"value":{"temporal":{"year":{"start":"2025-01-01","through":"2025-12-31"}},"amount":95,"correction":1}}' \
  --id annual --expected 1 --dcterms-references '[{"id":"amendment","locator":{"role":"publication"}}]'
"$FB" temporal --role year --when '{"at":"2025-06-01"}' --public-by 2026-03-25T12:00:00Z
"$FB" log annual
```

The public query returns 100. At `2026-05-10T10:00:00Z` it returns 95. A nonempty `temporal` record plus an explicit `correction` opts a fact into public selection. Supply exactly one pinned reference with `locator.role` set to `publication` per edition. Use other roles for supporting evidence. A reference alone never opts a node in. For `public_by`, set `temporal.published.at` on the pinned source revision to a timestamp with an explicit offset. Selection skips editions whose source gives only a month, a date, an interval or no disclosure time. Ordinary time queries still match those intervals.

Use `--as-of` with the first log timestamp to replay the local value of 100. A bare date retains the core's UTC midnight meaning. Pass explicit timestamps across systems that use different day boundaries. Combine both options to restrict local revisions first, then select the highest visible nonnegative `correction` per ID, breaking ties by local revision. Deletion clears prior candidates. Business time and type filters apply to the selected edition. Without `public_by` the command uses local heads.

The extension streams session heads without caching them or joins revisions to pinned publications on the same connection. Use it for small projects. It depends on Factbase's internal revision format. It does not read external financial tables.
