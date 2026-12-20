"""Data-only instance templates. Renderers receive no store or Python objects."""

import json
import re
from collections import deque

from .records import dump, require, uid

DEFAULTS = {
    "input": "{}",
    "output": "{{name}} · {{type}} [{{ref}}]\n{{value}}",
    "context": "{{ref}} {{name}} · {{type}}\n{{rows}}\n{{provenance}}",
}


def select(store, channel, kind, pin, template, *, view="overview"):
    require(channel in DEFAULTS, "invalid template channel")
    if template:
        candidates = [template]
    else:
        queue = deque([(kind, pin)])
        candidates = []
        while queue:
            key, rev = queue.popleft()
            if key in candidates:
                continue
            candidates.append(key)
            if key in store.rows:
                queue.extend(store.get(key, rev or None)["parents"].items())
        candidates.append("default")
    suffix = ".json" if channel == "input" else ".md"
    for key in candidates:
        require(re.fullmatch(r"[\w:-]+", key), "invalid template name")
        if store.safe:
            continue
        path = store.folder / "templates" / channel / (key + suffix)
        require(path.resolve() == path, "unsafe template path")
        if path.is_file():
            require(path.stat().st_size <= 65536, "template too large")
            return key, path.read_text(encoding="utf8")
    require(not template, "template unavailable: " + str(template))
    if channel == "output" and view != "overview":
        return "builtin", "{{rows}}"
    return "builtin", DEFAULTS[channel]


def draft(store, kind, relation, template):
    key, source = select(store, "input", kind, None, template)
    data = json.loads(source)
    require(isinstance(data, dict), "expected JSON object")
    base = {"id": "", "source": "", "target": ""} if relation else {"name": ""}
    return {
        "template": key,
        "version": uid(source),
        "operation": "relate" if relation else "put",
        "params": {**base, "content": {}, **data, "type": kind, "expected": 0},
    }


def render(source, data):
    remaining = 2_000_000

    def replace(match):
        nonlocal remaining
        value = data
        for key in match[1].strip().split("."):
            require(
                not key.startswith("_") and isinstance(value, dict) and key in value,
                "unknown template field: " + key,
            )
            value = value[key]
        rendered = value if isinstance(value, str) else dump(value)
        remaining -= len(rendered)
        require(remaining >= 0, "template output too large")
        return rendered

    return re.sub(r"{{([^{}]*)}}", replace, source)


def present(store, result, projection, channel, template):
    require(channel in ("output", "context"), "invalid presentation channel")
    obj = result.to_dict()["entity"]
    row = store.get(obj["id"], obj["rev"])
    key, source = select(
        store, channel, row["type"], row["type_rev"], template, view=projection.name
    )
    context = {
        **obj,
        "ref": f"@{obj['id']}#{obj['rev']}",
        "value": projection.context.get("value", obj["content"].get("value")),
        "rows": projection.rows,
        "context": projection.context,
        "provenance": result.provenance,
        "diagnostics": projection.diagnostics,
    }
    return {
        "template": key,
        "version": uid(source),
        "channel": channel,
        "ref": context["ref"],
        "components": projection.context["components"],
        "text": render(source, json.loads(dump(context))),
    }
