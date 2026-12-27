"""Optional time roles for project records."""

import re
from datetime import date, datetime, timedelta
from itertools import groupby
from typing import NamedTuple

from factbase_cli import Application
from factbase_cli.persistence.index import revision
from factbase_cli.projections.catalog import attributes
from factbase_cli.projections.triples import bounds, page
from factbase_cli.records import require

app = Application()


def position(value):
    require(isinstance(value, str), "expected a month, date or timestamp")
    if re.fullmatch(r"\d{4}-\d\d", value):
        date.fromisoformat(value + "-01")
        return "gYearMonth", value
    if re.fullmatch(r"\d{4}-\d\d-\d\d", value):
        return "date", date.fromisoformat(value)
    timestamp = r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-](?:0\d|1[0-3]):[0-5]\d|[+-]14:00)"
    require(re.fullmatch(timestamp, value), "expected YYYY-MM, YYYY-MM-DD or timestamp with offset")
    return "dateTimeStamp", datetime.fromisoformat(value)


class Span(NamedTuple):
    precision: str
    start: date | str
    end: date | str
    point: bool
    complete: bool

    @property
    def closed(self):
        return self.point or not self.complete and self.precision != "date"

    def matches(self, query, relation):
        if self.precision != query.precision:
            return False
        a, b = self.start, self.end
        c, d = query.start, query.end
        if relation == "equals":
            return self == query
        if query.point:
            return relation in ("contains", "intersects") and a <= c and (c < b or self.closed and c == b)
        if relation == "intersects":
            return a < d and (c < b or self.closed and c == b)
        if relation == "contains":
            return a <= c and d <= b
        if self.point or not self.complete:
            return False
        if relation == "meets":
            return b == c
        return a < c < b < d

    def owl(self):
        def instant(value):
            literal = value if isinstance(value, str) else value.isoformat()
            term = {"date": "Date", "dateTimeStamp": "DateTimeStamp", "gYearMonth": "gYearMonth"}[
                self.precision
            ]
            return {
                "@type": "time:Instant",
                "time:inXSD" + term: {"@type": "xsd:" + self.precision, "@value": literal},
            }

        if self.point:
            return instant(self.start)
        result = {
            "@type": "time:ProperInterval" if self.complete else "time:Interval",
            "time:hasBeginning": instant(self.start),
        }
        if self.complete:
            result["time:hasEnd"] = instant(self.end)
        return result


def span(value):
    require(isinstance(value, dict), "expected a time record")
    if value.keys() == {"at"}:
        precision, at = position(value["at"])
        return Span(precision, at, at, True, True)
    require(
        "start" in value and len(value) <= 2 and value.keys() <= {"start", "end", "through", "confirmed"},
        "expected start with optional end, through or confirmed",
    )
    precision, start = position(value["start"])
    boundary = next(iter(value.keys() - {"start"}), "start")
    unit, end = position(value[boundary])
    require(precision == unit, "mixed time precision")
    complete = boundary in ("end", "through")
    if boundary == "through" or not complete and unit == "date":
        require(unit == "date" and end < date.max, "inclusive day needs a representable next date")
        end += timedelta(days=1)
    require(start < end if complete or unit == "date" else start <= end, "invalid interval order")
    return Span(precision, start, end, False, complete)


def edition(fields):
    if not fields.get("temporal") or "correction" not in fields:
        return None
    number = fields["correction"]
    require(type(number) is int and number >= 0, "expected nonnegative correction")
    sources = sum(
        (ref.get("locator") or {}).get("role") == "publication"
        for ref in fields.get("dcterms:references", ())
    )
    require(sources == 1, "expected exactly one publication reference per edition")
    return number


@app.validator("temporal")
def validate(kind, fields):
    roles = fields.get("temporal", {})
    require(isinstance(roles, dict), "expected temporal roles")
    for role, value in roles.items():
        require(isinstance(role, str) and role.strip(), "empty time role")
        span(value)
    edition(fields)


def published(store, cutoff):
    # Join pinned sources once for the snapshot. A later import can describe an earlier edition.
    rows = store.db.execute(
        """
        select f.id, f.seq, f.payload, coalesce(json_extract(s.payload, '$.data.temporal.published.at'),
                                              json_extract(s.payload, '$.meta.temporal.published.at'))
        from revisions f left join json_each(f.payload, '$.data."dcterms:references"') ref
          on ref.value->>'$.locator.role'='publication'
        left join revisions s on s.id=ref.value->>'id' and s.rev=ref.value->>'rev'
          and s.seq<=?
        where f.seq<=? and (ref.value is not null or json_extract(f.payload, '$.deleted'))
        order by f.id, f.rev
    """,
        (store.cutoff, store.cutoff),
    )
    for _, versions in groupby(rows, lambda row: row[0]):
        best = None
        for _, seq, payload, release in versions:
            row = revision((seq, payload))
            if row["deleted"]:
                best = None
                continue
            number = edition(attributes(row))
            if number is None:
                continue
            require(release, f"{row['id']}: missing pinned publication time")
            unit, at = position(release)
            if unit == "dateTimeStamp" and at <= cutoff and (best is None or number >= best[0]):
                best = number, row
        if best:
            yield best[1]


@app.command("temporal")
def temporal(
    tx,
    role: str,
    when: dict,
    relation: str = "intersects",
    rdf_type: str | None = None,
    public_by: str | None = None,
    as_of: str | None = None,
    offset: int = 0,
    limit: int = 50,
):
    """Match a named time role against an instant or interval. Select source editions with public_by and local revisions with as_of."""
    bounds(offset, limit)
    require(
        relation in ("intersects", "contains", "equals", "meets", "overlaps"), "invalid temporal relation"
    )
    query = span(when)
    require(query.complete, "query needs an instant or complete interval")
    store = tx._store
    if public_by is None:
        rows = store.rows.scan()
    else:
        unit, cutoff = position(public_by)
        require(unit == "dateTimeStamp", "public_by requires an offset timestamp")
        rows = published(store, cutoff)

    def hits():
        for row in rows:
            if row["deleted"] or rdf_type is not None and row["rdf:type"] != rdf_type:
                continue
            fields = attributes(row)
            roles = fields.get("temporal", {})
            if role not in roles:
                continue
            fact = span(roles[role])
            if fact.matches(query, relation):
                yield {
                    "id": row["id"],
                    "rev": row["rev"],
                    "rdf:type": row["rdf:type"],
                    "rdfs:label": row["rdfs:label"],
                    "properties": fields,
                    "role": role,
                    "time:hasTime": fact.owl(),
                }

    return page(hits(), offset, limit) | {
        "@context": {"time": "http://www.w3.org/2006/time#", "xsd": "http://www.w3.org/2001/XMLSchema#"}
    }
