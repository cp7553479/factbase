"""Render stored Markdown, exact financial amounts and a two-period bridge."""

from decimal import Decimal, InvalidOperation

from factbase_cli.integrations.okf import cite
from jinja2 import pass_context
from markdown_it import MarkdownIt
from markupsafe import Markup

_md = MarkdownIt().use(cite)
_md.renderer.rules.update(html_block=_md.renderer.text, html_inline=_md.renderer.text)


def target(node):
    if node["rev"] is None:
        return Markup('<span class="unresolved">{}（未解析）</span>').format(node["id"])
    return Markup('<a href="{}" title="{}#{}">{}</a>').format(node["url"], node["id"], node["rev"], node["rdfs:label"])


def render_cite(renderer, tokens, index, options, env):
    key = tokens[index].content
    if env["deferred"]:
        return Markup('<span data-cite="{}">{}</span>').format(key, key)
    if not env["source"]:
        return Markup("[[cite:{}]]").format(key)
    return target(env["outgoing"](env["source"], env["rev"])[key])


_md.add_render_rule("cite", render_cite)


@pass_context
def markdown(context, text, source=None, rev=None, *, deferred=False):
    return Markup(_md.render(text, {"source": source, "rev": rev, "deferred": deferred, "outgoing": context["outgoing"]}))


def external(url):
    return url if isinstance(url, str) and url.startswith(("https://", "http://")) else None


def amount(value):
    try:
        n = Decimal(str(value))
    except InvalidOperation:
        return None
    return n if n.is_finite() else None


def number(value):
    n = amount(value)
    if n is None:
        return "—" if value in (None, "") else str(value)
    return f"{n:,f}".replace("-", "−")


def kpis(site, metrics):
    for key in site.get("kpis", []):
        if key in metrics:
            metric = metrics[key]
            rows = metric["rows"]
            yield dict(
                id=key,
                name=metric["rdfs:label"],
                error=metric["error"],
                latest=rows[-1],
                previous=rows[0] if len(rows) == 2 else None,
            )


def waterfall(site, metrics):
    bridge = site.get("bridge")
    if not bridge or bridge.get("total") not in metrics or not bridge.get("steps"):
        return None
    total = bridge["total"]
    rows = metrics[total]["rows"]
    units = {r.get("unit") for r in rows}
    periods = [r.get("period") for r in rows]
    values = [amount(r.get("amount")) for r in rows]
    if len(rows) != 2 or None in values or None in periods or len(units) != 1:
        return {"error": metrics[total]["error"] or "暂无可比较的两期数据。"}
    level, final = values
    bars = [(periods[0], total, 0, level)]
    for step in bridge["steps"]:
        key = step["metric"]
        pair = metrics.get(key, {}).get("rows", [])
        amounts = [amount(r.get("amount")) for r in pair]
        if (
            [r.get("period") for r in pair] != periods
            or None in amounts
            or {r.get("unit") for r in pair} != units
        ):
            return {"error": f"{step['label']} 缺少同期、同单位的数值。"}
        delta = step.get("sign", 1) * (amounts[1] - amounts[0])
        bars.append((step["label"], key, level, delta))
        level += delta
    if level != final:
        bars.append(("未列示差额", None, level, final - level))
    bars.append((periods[1], total, 0, final))
    levels = [0, *(start + delta for _, _, start, delta in bars)]
    high, low = max(levels), min(levels)
    scale = 215 / (high - low or Decimal(1))

    def y(value):
        return round(34 + (high - value) * scale, 2)

    return {
        "width": len(bars) * 94,
        "zero": y(0),
        "unit": rows[-1].get("unit"),
        "bars": [
            dict(
                label=label,
                key=key,
                delta=delta,
                top=y(max(start, start + delta)),
                height=round(abs(delta) * scale, 2),
                joint=y(start + delta),
            )
            for label, key, start, delta in bars
        ],
    }


def table(data):
    rows = data.get("rows") or []
    if not rows:
        return None
    fields = dict.fromkeys(k for row in rows for k in row if k != "metric")
    labels = {
        "period": "期间",
        "amount": "数值",
        "unit": "单位",
        "assurance": "口径",
        "basis": "性质",
        "pdf_page": "PDF 页",
        "footer": "页脚",
        "line": "行",
        "table_or_formula": "原表或公式",
        "url": "来源",
    }
    if "table_or_formula" in fields:
        fields.pop("url", None)
    columns = {k: v for k, v in labels.items() if k in fields} | {k: k for k in fields if k not in labels}
    amounts = [amount(row.get("amount")) for row in rows]
    peak = max(abs(n or 0) for n in amounts) or 1
    return {
        "columns": columns,
        "rows": [(row, round(n * 100 / peak, 1) if n is not None else 0) for row, n in zip(rows, amounts)],
    }
