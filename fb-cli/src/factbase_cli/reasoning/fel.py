"""FEL: a closed decimal expression grammar, without a host-language evaluator."""

import re
from copy import copy
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Context, Decimal, DecimalException, localcontext

from markdown_it import MarkdownIt

from ..provenance import locate
from ..records import number, require, verify_binding
from ..store import ID
from .ontology import properties

REF = re.compile(r"@(" + ID + r")(?:#(\d+))?\.(\w+)")
TOKEN = re.compile(REF.pattern + r"|\d+(?:\.\d+)?|[a-zA-Z_]\w*|[-+*/(),]")
SPAN = re.compile(r"(?<![`\\])`(?!`)([^`]+)`(?!`)")


def diagnose(exc, formula=None):
    """Return the stable, deliberately short diagnostic for a FEL failure."""
    message = str(exc).lower()
    if isinstance(exc, DecimalException) or "division by zero" in message:
        code = "division_by_zero"
    elif (
        "missing field" in message
        or "unknown name" in message
        or "missing:" in message
        or "not found" in message
    ):
        code = "missing_field"
    elif "incompatible unit" in message or "incompatible dimension" in message:
        code = "unit_mismatch"
    elif "cycle" in message or "depth limit" in message:
        code = "cycle/limit"
    elif "token" in message or "syntax" in message or "unexpected" in message:
        code = "invalid_token"
    else:
        code = "invalid_token"
    result = {"code": code, "message": code}
    if formula is not None:
        result["formula"] = formula
    return result


def markdown_body(row):
    if row["body"] is not None:
        return row["body"]
    if row["format"] == "markdown" and not row["path"]:
        value = row["data"].get("value")
        require(isinstance(value, str), "expected Markdown text")
        return value
    return None


def analyze(body):
    lines = body.splitlines(keepends=True)
    offset = [0]
    for line in lines:
        offset.append(offset[-1] + len(line))
    named = {}
    spans = []
    links = []
    for token in MarkdownIt().parse(body):
        if token.type == "fence" and token.info.strip() == "fel":
            for line in token.content.splitlines():
                if not line.strip():
                    continue
                name, eq, expr = line.partition("=")
                name = name.strip()
                require(
                    eq and name.isidentifier() and name not in named,
                    "invalid or duplicate formula: " + name,
                )
                named[name] = expr.strip()
        if token.type != "inline" or not token.map or not token.children:
            continue
        start, end = map(offset.__getitem__, token.map)
        codes = [
            c.content.strip()[1:].strip()
            for c in token.children
            if c.type == "code_inline"
            and c.markup == "`"
            and c.content.strip().startswith("=")
        ]
        for match in SPAN.finditer(body, start, end):
            text = match[1].strip()
            if codes and text.startswith("=") and text[1:].strip() == codes[0]:
                spans.append((*match.span(), codes.pop(0)))
        for child in token.children:
            if child.type in ("link_open", "image"):
                links.append(child.attrGet("href") or child.attrGet("src"))
    return named, spans, links


@dataclass(frozen=True)
class Quantity:
    value: Decimal
    unit: str = ""
    period: object = None
    dimensions: object = None
    places: int | None = None

    def show(self):
        return format(self.value, "f" if self.places is None else f".{self.places}f")

    def combine(self, op, b):
        a = self
        for name in ("period", "dimensions"):
            x, y = getattr(a, name), getattr(b, name)
            require(
                x == y or (op in ("*", "/") and (x is None or y is None)),
                "incompatible " + name,
            )
        unit = a.unit or b.unit
        if op in ("+", "-", "min", "max"):
            require(a.unit == b.unit, "incompatible units")
            v = {
                "+": lambda: a.value + b.value,
                "-": lambda: a.value - b.value,
                "min": lambda: min(a.value, b.value),
                "max": lambda: max(a.value, b.value),
            }[op]()
        elif op == "*":
            require(not (a.unit and b.unit), "compound units unsupported")
            v = a.value * b.value
        else:
            require(not b.unit or a.unit == b.unit, "incompatible units")
            v = a.value / b.value
            if b.unit:
                unit = ""
        return Quantity(
            v,
            unit,
            a.period if a.period is not None else b.period,
            a.dimensions if a.dimensions is not None else b.dimensions,
        )


class Engine:
    def __init__(self, store):
        self.store = store
        self.trace = []
        self.components = {}
        self.steps = 0

    def resolve(self, key, rev=None):
        if key not in self.store.rows:
            matches = [
                i
                for i, r in self.store.rows.items()
                if not r["deleted"] and key in properties(r).get("aliases", [])
            ]
            require(len(matches) <= 1, "ambiguous alias: " + key)
            if matches:
                key = matches[0]
        return self.store.get(key, rev)

    def field(self, row, name, stack):
        key = (row["id"], row["rev"], name)
        require(key not in stack and len(stack) < 40, "formula cycle or depth limit")
        data = properties(row)
        named = analyze(markdown_body(row) or "")[0]
        self.trace.append(
            {
                "id": key[0],
                "rev": key[1],
                "field": name,
                "origin": "calculated"
                if name in named or "expression" in data
                else "disclosed"
                if data.get("evidence")
                else "stored",
                "type": row["type"],
                "type_rev": row["type_rev"],
                "citations": [],
                "evidence": data.get("evidence", []),
            }
        )
        if name in named:
            require(name not in data, "ambiguous field: " + name)
            return self.compute(named[name], row, stack + (key,))
        if name == "value" and "expression" in data:
            return self.compute(data["expression"], row, stack + (key,))
        if "_ends" in data:
            require(name in data.get("_fields", ("value",)), "missing field: " + name)
        value = data.get(name)
        require(value is not None, "missing field: " + name)
        require(not isinstance(value, list), "ambiguous field: " + name)
        meta = data
        if isinstance(value, dict):
            meta = data | value
            value = value.get("value")
        if "unit" in meta:
            require(
                isinstance(meta["unit"], str) and meta["unit"].strip(), "invalid unit"
            )
        require(isinstance(meta.get("q", {}), dict), "invalid qualifiers")
        self.trace[-1]["evidence"] = meta.get("evidence", [])
        for evidence in meta.get("evidence", []):
            proof = self.store.get(
                evidence, meta.get("evidence_revs", {}).get(evidence)
            )
            citation = proof["data"]
            require(citation.get("kind") == "evidence", "invalid evidence")
            if "binding" in citation:
                verify_binding(meta, citation["binding"])
            self.trace[-1]["citations"].append(
                {"id": evidence, "rev": proof["rev"], **locate(self.store, citation)}
            )
        q = {k: v for k, v in meta.get("q", {}).items() if k != "row"}
        amount = number(value)
        require(
            abs(amount.adjusted()) <= 500 and len(amount.as_tuple().digits) <= 100,
            "numeric limit",
        )
        period = meta.get("period")
        if "start" in meta or "end" in meta:
            period = [period, meta.get("start"), meta.get("end")]
        dimensions = meta.get("dimensions", q or None)
        if "s" in meta:
            dimensions = {"subject": meta["s"], "dimensions": dimensions}
        return Quantity(amount, meta.get("unit", ""), period, dimensions)

    def compute(self, expr, row=None, stack=()):
        require(len(expr) <= 4096, "expression limit")
        tokens = []
        i = 0
        while i < len(expr):
            if expr[i].isspace():
                i += 1
                continue
            match = TOKEN.match(expr, i)
            if not match:
                raise ValueError("invalid FEL token")
            tokens.append(match[0])
            i = match.end()
        tokens.reverse()

        def take():
            require(tokens, "incomplete FEL")
            return tokens.pop()

        def parse(level=0, depth=0):
            self.steps += 1
            require(self.steps <= 4000 and depth < 50, "expression limit")
            t = take()
            ref = REF.fullmatch(t)
            if ref:
                target = self.resolve(ref[1], int(ref[2]) if ref[2] else None)
                live = self.store
                try:
                    if ref[2]:
                        self.store = copy(live)
                        self.store.freeze(target)
                    v = self.field(target, ref[3], stack)
                finally:
                    self.store = live
            elif t[0].isdigit():
                require(len(t) <= 101, "numeric limit")
                v = Quantity(number(t))
            elif t == "(":
                v = parse(0, depth + 1)
                require(take() == ")", "missing )")
            elif t in ("+", "-"):
                v = parse(3, depth + 1).combine("*", Quantity(Decimal(t + "1")))
            elif tokens and tokens[-1] == "(":
                versions = self.store.versions(row)
                app = self.store.app
                fn = app.resolve("function", t, versions)
                aggregate = app.resolve("aggregate", t, versions)
                kind = "aggregate" if aggregate else "function"
                key = f"{kind}:{t}"
                self.components[key] = app.versions().get(key, "core:1")
                require(
                    fn
                    or aggregate
                    or t in ("sum", "min", "max", "abs", "round", "format"),
                    "unknown function: " + t,
                )
                take()
                v = parse(0, depth + 1)
                if fn or aggregate:
                    values = [v]
                    while tokens and tokens[-1] == ",":
                        take()
                        values.append(parse(0, depth + 1))
                    v = fn.fn(*values) if fn else aggregate.fn(values)
                    require(
                        isinstance(v, Quantity) and v.value.is_finite(),
                        "expected finite Quantity",
                    )
                elif t in ("round", "format"):
                    require(take() == ",", "precision required")
                    places = int(take())
                    require(0 <= places <= 18, "invalid precision")
                    v = Quantity(
                        v.value.quantize(Decimal(1).scaleb(-places)),
                        v.unit,
                        v.period,
                        v.dimensions,
                        places,
                    )
                elif t == "abs":
                    v = Quantity(abs(v.value), v.unit, v.period, v.dimensions)
                else:
                    while tokens and tokens[-1] == ",":
                        take()
                        v = v.combine("+" if t == "sum" else t, parse(0, depth + 1))
                require(take() == ")", "missing )")
            else:
                require(row and t.isidentifier(), "unknown name: " + t)
                v = self.field(row, t, stack)
            while (
                tokens
                and (prec := {"+": 1, "-": 1, "*": 2, "/": 2}.get(tokens[-1], 0))
                > level
            ):
                op = take()
                v = v.combine(op, parse(prec, depth + 1))
            return v

        with localcontext(
            Context(prec=220, rounding=ROUND_HALF_UP, Emax=1000, Emin=-1000)
        ):
            result = parse()
            require(not tokens, "unexpected token")
            return result

    def render(self, row, tolerant=False):
        body = markdown_body(row) or ""
        named, spans, _ = analyze(body)
        values = {}
        diagnostics = []
        for name, expr in named.items():
            try:
                values[name] = self.field(row, name, ()).show()
            except Exception as exc:
                if not tolerant:
                    raise
                diagnostic = diagnose(exc, expr)
                diagnostic["name"] = name
                diagnostics.append(diagnostic)
                values[name] = f"[{diagnostic['code']}]"
        replacements = []
        for start, end, expr in spans:
            try:
                replacement = self.compute(expr, row).show()
            except Exception as exc:
                if not tolerant:
                    raise
                diagnostics.append(diagnose(exc, expr))
                replacement = f"[{diagnostics[-1]['code']}]"
            replacements.append((start, end, replacement))
        for start, end, replacement in reversed(replacements):
            body = body[:start] + replacement + body[end:]
        return {
            "body": body,
            "values": values,
            "trace": self.trace,
            "diagnostics": diagnostics,
        }
