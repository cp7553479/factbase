"""Virtual paths are projections, never filesystem access."""

import re
from collections import defaultdict, deque
from graphlib import CycleError, TopologicalSorter

from ..reasoning.graph import active, edges
from ..reasoning.ontology import properties
from ..records import require
from .catalog import group, identity, paginate
from .text import fields, select_text

ROOTS = {
    "files": "Registered files in their project directories",
    "entities": "Knowledge nodes by ID; type definitions are under types",
    "relations": "Relations by ID",
    "types": "Type definitions and the nodes of each type",
    "topics": "Topic hierarchy and members",
    "views": "Read-only projections of every node",
}
VIEWS = ("overview", "table", "timeline", "dependencies", "evidence")


def directory_summary(row):
    """A directory README's declared description, else its first text line."""
    declared = properties(row).get("description")
    if declared:
        return declared
    for line in row["body"].splitlines():
        text = line.strip()
        if text and not text.startswith(("#", "<", "|", "!", "`")):
            return text[:200]
    return ""


def taxonomy(store, links=None):
    parents = defaultdict(set)
    children = defaultdict(set)
    members = defaultdict(set)
    warnings = []
    for e in edges(store, []) if links is None else links:
        a, b = e.source, e.target
        if e.relation == "topic":
            members[b].add(a)
        elif e.relation in ("broader", "narrower"):
            if e.relation == "narrower":
                a, b = b, a
            parents[a].add(b)
            children[b].add(a)
        elif e.relation in ("alias", "related"):
            if a == b:
                warnings.append("self " + e.relation + ": " + a)
            continue
        else:
            continue
        for key in [b] if e.relation == "topic" else [a, b]:
            if store.rows.get(key, {}).get("type") != "topic":
                warnings.append("expected topic: " + key)
    try:
        TopologicalSorter(parents).prepare()
    except CycleError as exc:
        raise ValueError("topic cycle: " + " -> ".join(exc.args[1])) from exc
    return parents, children, members, sorted(set(warnings))


def browse(store, path, depth, offset, limit, *, lookup=False):
    require(0 <= depth <= 32, "invalid file depth")
    path = path.strip("/")
    if path == ".":
        path = ""
    tree = defaultdict(dict)

    def add(base, key, row=None, field=None):
        full = (base + "/" + key).strip("/")
        if row:
            item = dict(identity(row), directory=False)
        else:
            readme = (
                readmes.get(full.removeprefix("files/")) if base.startswith("files") else None
            )
            description = (
                ROOTS.get(key, "") if not base else directory_summary(readme) if readme else ""
            )
            item = {"name": key, "url": "/" + full, "directory": True}
            if description:
                item["description"] = description
        tree[base][key] = dict(item, virtual=full, field=field)
        return full

    leaves = {}

    def leaf(base, row):
        leaves[add(base, row["id"], row)] = row

    def add_fields(branch, row):
        for name, _ in fields(row):
            if "/" not in name:
                add(branch, name, row, name)
        for ref in row["data"].get("evidence", []):
            proof = store.get(ref, row["data"]["evidence_revs"][ref])
            add(branch, "@" + ref, proof)

    for key in ROOTS:
        add("", key)
    rows = active(store)
    readmes = {
        r["path"].removesuffix("README.md").rstrip("/"): r
        for r in rows
        if r["path"] and r["path"].endswith("README.md") and r["body"] is not None
    }

    def descend(base):
        """Only populate ancestors and directories inside the depth window."""
        if path == base or path.startswith(base + "/"):
            return True
        if path and not base.startswith(path + "/"):
            return False
        distance = base.count("/") - path.count("/") + int(not path)
        return distance < depth

    for view in (*VIEWS, *store.app.entries["view"]):
        if not descend("views"):
            break
        branch = add("views", view)
        if descend(branch):
            for row in rows:
                add(branch, row["id"], row)
    for row in rows:
        if row["path"] and descend("files"):
            base = "files"
            parts = row["path"].split("/")
            for name in parts[:-1]:
                base = add(base, name)
                if not descend(base):
                    break
            else:
                add(base, parts[-1], row)
        root = group(row)
        if descend(root):
            if root == "types":
                # A type lists its members, so the definition is not expanded into fields.
                add(root, row["id"], row)
            else:
                leaf(root, row)
        if descend("types/" + row["type"]):
            leaf("types/" + row["type"], row)
    parents, children, members, warnings = taxonomy(store)
    branches = set()
    for row in rows:
        if row["type"] == "topic" and descend("topics") and not parents[row["id"]]:
            branches.add(add("topics", row["id"], row))

    def expand(base):
        if base in leaves:
            add_fields(base, leaves.pop(base))
        if base not in branches:
            return
        key = base.split("/")[-1]
        for child in sorted(children[key]):
            if child in store.rows and not store.rows[child]["deleted"]:
                branches.add(add(base, child, store.get(child)))
        for member in sorted(members[key]):
            if member in store.rows and not store.rows[member]["deleted"]:
                leaf(base, store.get(member))

    base = ""
    for name in path.split("/") if path else []:
        expand(base)
        require(name in tree[base], "unknown virtual path: " + path)
        item = tree[base][name]
        base = item["virtual"]
    if lookup:
        require(path and "ref" in item, "expected object path")
        return item
    items = []
    total = 0
    queue = deque([(path, 0)])
    while queue:
        base, n = queue.popleft()
        if n >= depth:
            continue
        expand(base)
        for key, item in sorted(tree[base].items()):
            require(total < 50000, "tree too large; narrow the path or depth")
            if offset <= total < offset + limit:
                items.append(dict(item, virtual="/" + item["virtual"], depth=n + 1))
            total += 1
            if n + 1 < depth:
                queue.append((item["virtual"], n + 1))
    return paginate(items, offset, limit, total=total, warnings=warnings)


def virtual_item(store, key):
    path = key.removeprefix("/")
    if not path.startswith(("entities/", "relations/", "types/", "topics/", "views/")):
        return None
    require(
        key.startswith("/") or not any(r["path"] == key for r in active(store)),
        "ambiguous path; use @ID#REV or /files/PATH",
    )
    return browse(store, path, 0, 0, 1, lookup=True)


def resolve(store, key, rev=None):
    if isinstance(key, str) and key.startswith("factbase://"):
        from ..integrations.okf import parse_ref

        key, uri_rev = parse_ref(key)
        rev = uri_rev if rev is None else rev
        if "/" in key and key not in store.rows:
            namespace, path = key.split("/", 1)
            matches = [
                r
                for r in active(store)
                if r["path"] == path
                or r["path"] == "/" + path
                or r["meta"].get("namespace") == namespace
            ]
            exact = [r for r in matches if r["path"] in (path, "/" + path)]
            if len(exact) == 1:
                key = exact[0]["id"]
            elif not exact:
                candidates = [
                    r
                    for r in active(store)
                    if r["id"] == path or path in properties(r).get("aliases", [])
                ]
                require(len(candidates) == 1, "missing: factbase://" + key)
                key = candidates[0]["id"]
    if key.startswith("@"):
        match = re.fullmatch(r"@([\w:-]+)(?:#([1-9]\d*))?", key)
        require(match, "invalid reference")
        key, pin = match.groups()
        if pin:
            require(rev is None or rev == int(pin), "revision mismatch")
            rev = int(pin)
    elif "/" in key or key not in store.rows and not key.startswith("auto:"):
        item = virtual_item(store, key)
        if item:
            require(not item["field"], "expected object path")
            return resolve(store, item["ref"], rev)
        path = key.removeprefix("/").removeprefix("files/")
        found = [r["id"] for r in active(store) if r["path"] in (key, path)]
        require(len(found) <= 1, "ambiguous path; use @ID#REV or /files/PATH")
        require(found, "missing: " + key)
        key = found[0]
    return key, rev


def excerpt(store, row, field, page, line, count):
    field, value = select_text(store, row, field, page)
    require(line >= 1, "invalid line")
    lines = value.splitlines()
    result = paginate(lines, line - 1, count)
    return dict(identity(row), field=field, page=page, line=line, **result)
