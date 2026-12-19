import hashlib
import json
import operator
from collections import defaultdict
from datetime import UTC, datetime
from decimal import Decimal, Inexact, localcontext

SCHEMA = """
create table events(n integer primary key,id text not null,rev integer,k text,s text,p text,target text,at text,data text,unique(id,rev));
create index subject on events(s,p);
create index predicate_kind on events(p,k);
create index outgoing on events(s) where target is not null;
create index kinds on events(k);
create index reverse on events(target);
create table deps(src text,dst text,rev integer);
create index back on deps(dst);
create table files(bundle text,path text,raw blob,meta text,primary key(bundle,path));
pragma user_version=1;
"""


def dump(x):
    return json.dumps(
        x, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def uid(x):
    return hashlib.sha256(dump(x).encode()).hexdigest()


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def instant(s):
    d = datetime.fromisoformat(s)
    require(d.tzinfo or len(s) == 10, "timezone required")
    return (
        (d if d.tzinfo else d.replace(tzinfo=UTC))
        .astimezone(UTC)
        .isoformat(timespec="microseconds")
    )


def number(v):
    require(type(v) in (str, int), "use decimal strings or integers")
    d = Decimal(v)
    require(d.is_finite(), "nonfinite")
    return d


def binding(x):
    keys = ("s", "p", "q", "period", "unit", "start", "end", "value", "target", "missing")
    return {key: x[key] for key in keys if key in x}


def basis(x):
    # A row identifies the metric, not the population being measured.
    q = {k: v for k, v in x.get("q", {}).items() if k != "row"}
    return [x["s"], q, x.get("start"), x.get("end")]


def refs(x):
    return (
        x.get("args", [])
        + x.get("evidence", [])
        + ([x["source"]] if "source" in x else [])
    )


class Ledger:
    def __init__(self, db, asof=None):
        self.db = db
        self.asof = instant(asof) if asof else "z"
        self.recorded = datetime.now(UTC).isoformat(timespec="microseconds")

    def query(
        self, history=False, valid=None, known=None, *, edges_only=False, **filters
    ):
        where = ["at<=?"]
        if edges_only:
            where.append("target is not null")
        params = [self.asof]
        for key, v in filters.items():
            if v is not None:
                require(key in ("id", "s", "p", "target", "k"), "unknown filter")
                where.append(key + "=?")
                params.append(v)
        if not history:
            where.append(
                "not exists(select 1 from events b where b.id=e.id and b.rev>e.rev and b.at<=?)"
            )
            params.append(self.asof)
        for n, at, data in self.db.execute(
            "select n,at,data from events e where "
            + " and ".join(where)
            + " order by n",
            params,
        ):
            x = json.loads(data)
            if valid and not (
                instant(x.get("start", "0001-01-01"))
                <= instant(valid)
                < instant(x.get("end", "9999-12-31"))
            ):
                continue
            if known and (
                not x.get("disclosed") or instant(x["disclosed"]) > instant(known)
            ):
                continue
            yield dict(x, recorded=at, seq=n)

    def get(self, i, k=None):
        x = next(self.query(id=i), None)
        require(x and (not k or x["kind"] == k), f"missing {k or 'record'}: {i}")
        return x

    def isa(self, types, stack=()):
        result = set(types)
        for t in types:
            require(t not in stack, "inheritance cycle")
            result.update(
                self.isa(self.get(t, "type").get("parents", []), stack + (t,))
            )
        return result

    def validate(self, x):
        k = x["kind"]
        i = x["id"]
        if k == "type":
            self.isa([i])
        elif k == "entity":
            self.isa(x.get("types", []))
        elif k == "predicate":
            if "domain" in x:
                self.get(x["domain"], "type")
            if x.get("range") not in (None, "text", "decimal"):
                self.get(x["range"], "type")
        elif k in ("claim", "fact", "inference"):
            subject = self.get(x["s"], "entity")
            rule = next(self.query(k="predicate", id=x["p"]), {})
            if "domain" in rule:
                require(
                    rule["domain"] in self.isa(subject.get("types", [])),
                    "domain mismatch",
                )
            require(
                set(rule.get("required", [])) <= x.get("q", {}).keys(),
                "missing qualifiers",
            )
            r = rule.get("range")
            require(("target" in x) != ("value" in x), "one target or value required")
            if "target" in x:
                t = self.get(x["target"], "entity")
                require(
                    not r or r in self.isa(t.get("types", [])), "target range mismatch"
                )
            elif x["value"] is None:
                require(x.get("missing"), "missing reason required")
            elif r == "decimal" or "unit" in x:
                v = number(x["value"])
                require(
                    r in (None, "decimal")
                    and ("min" not in rule or v >= number(rule["min"]))
                    and ("max" not in rule or v <= number(rule["max"])),
                    "numeric range mismatch",
                )
            elif r:
                require(r == "text" and isinstance(x["value"], str), "range mismatch")
            require("scope" not in x, "put scope in q.scope")
            require(
                k == "inference" or "args" not in x, "only inference takes inputs"
            )
            for e in x.get("evidence", []):
                citation = self.get(e, "evidence")
                if k == "fact" or "binding" in citation:
                    require(
                        dump(citation.get("binding")) == dump(binding(x)),
                        "unbound or mismatched evidence",
                    )
            if k == "fact":
                require(
                    x.get("evidence") and x.get("reason"),
                    "fact needs evidence and rationale",
                )
            if k == "inference":
                require(
                    x.get("args") and x.get("reason"),
                    "inference needs inputs and rationale",
                )
                self.trace(i)
        elif k == "decision":
            require(
                x.get("reason") and x.get("actor") and len(x["args"]) >= 2,
                "decision needs actor, reason and alternatives",
            )
            if "seq" not in x:
                ids = set(x["args"])
                require(
                    len(ids) == len(x["args"])
                    and any(ids == set(g["ids"]) for g in conflicts(self)),
                    "decision must cover one complete conflict",
                )
        elif k == "formula":
            self.calc(i)
        elif k == "evidence":
            doc = self.get(x["source"], "document")
            require(
                x["url"] == doc["url"]
                and x.get("page") == doc.get("page")
                and x["quote"]
                and x["offset"] >= 0
                and doc["text"].startswith(x["quote"], x["offset"]),
                "citation mismatch",
            )
        elif k == "document":
            require(x["url"] and isinstance(x["text"], str), "bad document")
        else:
            raise ValueError("unknown kind " + k)

    def put(self, x, migrate=False):
        require(not {"seq", "recorded"} & x.keys(), "reserved fields")
        k = x["kind"]
        if "id" not in x:
            x["id"] = uid(x)
        i = x["id"]
        for field in ("args", "parents", "types", "required", "evidence"):
            if field in x:
                require(
                    isinstance(x[field], list)
                    and all(isinstance(a, str) and a for a in x[field]),
                    "expected list of identifiers: " + field,
                )
        if k in ("claim", "fact", "inference"):
            require(
                isinstance(x["p"], str) and x["p"] and isinstance(x.get("q", {}), dict),
                "invalid predicate or qualifiers",
            )
            if "currency" in x:
                require(
                    "unit" not in x
                    and len(x["currency"]) == 3
                    and x["currency"].isalpha()
                    and x["currency"].isupper(),
                    "use one currency code or unit",
                )
                x["unit"] = x.pop("currency")
            for f in ("period", "unit"):
                if f in x:
                    require(isinstance(x[f], str) and x[f], "invalid " + f)
            if isinstance(x.get("value"), float):
                raise ValueError("use decimal strings")
        if k == "formula":
            require("version" in x, "formula version required")
        require(isinstance(i, str) and i, "invalid id")
        for field in ["start", "end", "disclosed"]:
            if field in x:
                instant(x[field])
        if "start" in x and "end" in x:
            require(instant(x["start"]) < instant(x["end"]), "empty interval")
        rev = x.get("version", 1)
        require(type(rev) == int and rev >= 1, "invalid version")
        raw = dump(x)
        old = self.db.execute(
            "select rev,k,data from events where id=? order by rev desc limit 1", (i,)
        ).fetchone()
        if old and old[2] == raw:
            return i
        if old:
            require(
                old[1] == k
                and rev == old[0] + 1
                and (
                    k == "formula" or (migrate and k in ("type", "entity", "predicate"))
                ),
                "immutable id or version conflict",
            )
        else:
            require(rev == 1, "first version must be 1")
        self.db.execute(
            "insert into events values(null,?,?,?,?,?,?,?,?)",
            (
                i,
                rev,
                k,
                x.get("s"),
                x.get("p"),
                x.get("target"),
                self.recorded,
                raw,
            ),
        )
        self.validate(x)
        if old and k == "formula":
            self.validate_dependents(i)
        for a in refs(x):
            self.db.execute("insert into deps values(?,?,?)", (i, a, rev))
        if k == "predicate" and not migrate:
            for y in self.query(p=i):
                self.validate(y)
        return i

    def trace(self, i, reverse=False, stack=()):
        require(i not in stack, "dependency cycle")
        x = self.get(i)
        ids = refs(x)
        if reverse:
            ids = [
                a
                for a, v in self.db.execute(
                    "select d.src,d.rev from deps d join events e "
                    "on e.id=d.src and e.rev=d.rev where d.dst=? and e.at<=? order by d.rowid",
                    (i, self.asof),
                )
                if self.get(a).get("version", 1) == v
            ]
        return {
            "id": i,
            "version": x.get("version", 1),
            "edges": [self.trace(a, reverse, stack + (i,)) for a in ids],
        }

    def validate_dependents(self, i):
        # Only revalidate live formula edges; stored inferences become stale.
        for src, rev in self.db.execute("select src,rev from deps where dst=?", (i,)):
            item = self.get(src)
            if item["kind"] == "formula" and item["version"] == rev:
                self.calc(src, rejected=set())
                self.validate_dependents(src)

    def check_inputs(self, x, cutoff, rejected):
        for ref in x.get("args", []):
            item = self.get(ref)
            require(
                ref not in rejected and item["seq"] <= cutoff, "stale inference: " + ref
            )
            limit = item["seq"] if item["kind"] == "inference" else cutoff
            self.check_inputs(item, limit, rejected)

    def calc(self, i, stack=(), rejected=None):
        if rejected is None:
            rejected = set()
            if next(self.query(k="decision"), None):
                for group in conflicts(self):
                    if group["decision"]:
                        rejected.update(group["decision"]["args"][1:])
                    elif group["previously_decided"]:
                        rejected.update(group["ids"])
        require(i not in rejected, "input rejected or decision stale: " + i)
        require(i not in stack, "formula cycle")
        x = self.get(i)
        if x["kind"] != "formula":
            if x["kind"] == "inference":
                self.check_inputs(x, x["seq"], rejected)
            require(
                x["kind"] in ("claim", "fact", "inference")
                and x.get("value") is not None,
                "missing numeric input " + i,
            )
            return (
                number(x["value"]),
                {x["unit"]: 1} if x.get("unit") else {},
                x.get("period"),
                basis(x),
            )
        a, b = x["args"]
        v, u, p, left = self.calc(a, stack + (i,), rejected)
        w, t, q, right = self.calc(b, stack + (i,), rejected)
        require(dump(left) == dump(right), "subject, scope or validity mismatch")
        op = x["op"]
        if op == "growth":
            require(
                p and q and p != q and x.get("periods") == [p, q], "period mismatch"
            )
            require(u == t, "unit mismatch")
            require(w > 0, "growth requires a positive baseline")
            with localcontext() as ctx:
                ctx.prec = x.get("precision", 64)
                ctx.traps[Inexact] = "precision" not in x
                return (v - w) * 100 / w, {"%": 1}, p, left
        require(p == q, "period mismatch")
        if op in ("+", "-"):
            require(u == t, "unit mismatch")
        else:
            for key, n in t.items():
                u[key] = u.get(key, 0) + (n if op == "*" else -n)
        with localcontext() as ctx:
            ctx.prec = x.get("precision", 64)
            ctx.traps[Inexact] = "precision" not in x
            return (
                {
                    "+": operator.add,
                    "-": operator.sub,
                    "*": operator.mul,
                    "/": operator.truediv,
                }[op](v, w),
                {k: d for k, d in u.items() if d},
                p,
                left,
            )


def slot(x):
    return dump(
        [x["s"], x["p"], x.get("q", {}), x.get("period"), x.get("unit"), x.get("start"), x.get("end")]
    )


def conflicts(ledger):
    groups = defaultdict(dict)
    decisions = {}
    for x in ledger.query():
        if x["kind"] in ("claim", "fact"):
            value = x.get("target", x.get("value"))
            if "unit" in x and x.get("value") is not None:
                value = number(value)
            else:
                value = dump(["target" in x, value])
            groups[slot(x)][x["id"]] = value
        if x["kind"] == "decision":
            decisions[slot(ledger.get(x["args"][0]))] = x
    for key, g in groups.items():
        if len(set(g.values())) > 1:
            d = decisions.get(key, {})
            yield {
                "ids": list(g),
                "previously_decided": bool(d),
                "decision": d if set(g) == set(d.get("args", [])) else None,
            }
