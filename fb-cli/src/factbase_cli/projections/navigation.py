"""Virtual paths are projections, never filesystem access."""

import re
from collections import defaultdict, deque
from graphlib import CycleError, TopologicalSorter

from ..integrations.okf import parse_ref
from ..reasoning.graph import active, authored
from ..reasoning.ontology import aliases, properties
from ..records import integer_in, require
from ..store import ID, is_id
from .catalog import group, identity, paginate
from .text import select_text
from .triples import bounds

ROOTS = {
    "files": "Registered files in their project directories",
    "entities": "Knowledge nodes by ID; type definitions are under types",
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
    if links is None:
        links = (edge for predicate in ("topic", "broader", "narrower", "alias", "related") for edge in authored(store, predicate=predicate))
    for e in links:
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


def browse(store, path, depth, offset, limit):
    bounds(offset, limit)
    require(integer_in(depth, 1, 32), "invalid directory depth (1–32)")
    path = path.strip("/").removeprefix("./")
    if path == ".":
        path = ""
    if path and path.split("/", 1)[0] not in ROOTS:
        path = "files/" + path
    tree = defaultdict(dict)

    def add(base, key, row=None):
        if key in tree[base]:
            return tree[base][key]["virtual"]
        full = (base + "/" + key).strip("/")
        if row:
            item = dict(identity(row), directory=False)
        else:
            readme = readmes.get(full.removeprefix("files/")) if base.startswith("files") else None
            description = ROOTS.get(key, "") if not base else directory_summary(readme) if readme else ""
            item = {"name": key, "url": "/" + full, "directory": True}
            if description:
                item["description"] = description
        tree[base][key] = dict(item, virtual=full, field=None)
        return full

    for key in ROOTS:
        add("", key)
    rows = [] if not path and depth == 1 else active(store)
    readmes = {file.removesuffix("/README.md"): row for row in rows if (file := row["path"]) and file.endswith("/README.md") and row["body"] is not None}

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
            add(root, row["id"], row)
        if descend("types/" + row["type"]):
            add("types/" + row["type"], row["id"], row)
    branches = set()
    warnings = []
    if descend("topics"):
        parents, children, members, warnings = taxonomy(store)
        for row in rows:
            if row["type"] == "topic" and not parents[row["id"]]:
                branches.add(add("topics", row["id"], row))

    def expand(base):
        if base not in branches:
            return
        key = base.split("/")[-1]
        for child in sorted(children[key]):
            if child in store.rows and not store.rows[child]["deleted"]:
                branches.add(add(base, child, store.get(child)))
        for member in sorted(members[key]):
            if member in store.rows and not store.rows[member]["deleted"]:
                add(base, member, store.get(member))

    base = ""
    for name in path.split("/") if path else []:
        expand(base)
        require(name in tree[base], "unknown virtual path: " + path)
        item = tree[base][name]
        base = item["virtual"]
    description = item.get("description") if path else None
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
    result = paginate(items, offset, limit, total=total, warnings=warnings, depth=depth)
    if description:
        result["description"] = description
    return result


def named(store, name):
    """Return all exact display-name and alias hits, preserving distinct IDs."""
    if store.historical:
        return [row for row in active(store) if not row["data"].get("implicit") and (row["name"] == name or name in aliases(row))]
    ids = {key for (key,) in store.db.execute("select id from nodes where name=? and not deleted", (name,))}
    linked = {e.target for key in ids for e in authored(store, subject=key, predicate="alias")}
    ids.update(linked)
    ids.update(key for (key,) in store.db.execute("select id from aliases where name=?", (name,)))
    rows = (store.get(key) for key in ids)
    return sorted((row for row in rows if not row["data"].get("implicit")), key=lambda row: row["seq"])


def virtual_item(store, key, rev):
    """Resolve a virtual path against the selected revision, without enumerating the tree."""
    path = key.removeprefix("/")
    error = "unknown virtual path: " + path
    if not key.startswith("/"):
        require(not store.registrations((key,), rev), "ambiguous path; use @ID#REV or /files/PATH")
    root, name, *tail = path.split("/")
    if root == "views":
        require(len(tail) == 1 and name, error)
        return tail[0], rev, None, name
    require(is_id(name), error)
    if root == "topics":
        fixed = rev is not None or store.historical
        require(not (fixed and tail) and store.get(name, rev)["type"] == "topic", error)
        if fixed:
            return name, rev, None, None
        parents, children, members, _ = taxonomy(store)
        require(not parents[name], error)
        while tail and tail[0] in children[name]:
            name, *tail = tail
        if not tail:
            return name, rev, None, None
        require(tail[0] in members[name], error)
        name, *tail = tail
        row = store.get(name)
    elif root == "types" and tail:
        member, *tail = tail
        row = store.get(member, rev)
        require(row["type"] == name, error)
    else:
        row = store.get(name, rev)
        require(group(row) == root, error)
    if not tail:
        return row["id"], rev, None, None
    require(len(tail) == 1 and tail[0], error)
    field = tail[0]
    if field.startswith("@") and field[1:] in row["data"].get("evidence", ()):
        proof = field[1:]
        return proof, row["data"]["evidence_revs"][proof], None, None
    return row["id"], rev, field, None


def select(store, key, rev=None):
    """Return the object ID, revision and optional field or view of a read."""
    require(isinstance(key, str) and key, "expected object path")
    if key.startswith(("@", "factbase://")):
        if key.startswith("@"):
            match = re.fullmatch(rf"@({ID})(?:#([1-9]\d*))?", key)
            require(match, "invalid reference")
            key, fragment = match.groups()
            pin = int(fragment) if fragment else None
        else:
            key, pin = parse_ref(key)
        require(pin is None or rev is None or rev == pin, "revision mismatch")
        if rev is None:
            rev = pin
        if "/" in key:
            path = key.split("/", 1)[1]
            ids = store.registrations((path, "/" + path), rev, alias=path)
            require(len(ids) == 1, "missing or ambiguous: factbase://" + key)
            key = ids.pop()
    elif key.removeprefix("/").startswith(("entities/", "types/", "topics/", "views/")):
        return virtual_item(store, key, rev)
    elif "/" in key or key not in store.rows:
        path = key.removeprefix("/").removeprefix("files/")
        found = store.registrations((key, path), rev)
        require(len(found) <= 1, "ambiguous path; use @ID#REV or /files/PATH")
        require(found, "missing: " + key)
        key = found.pop()
    return key, rev, None, None


def resolve(store, key, rev=None):
    key, rev, field, view = select(store, key, rev)
    require(field is None, "expected object path")
    require(view is None or view in VIEWS or view in store.app.entries["view"], "unknown view")
    return key, rev


def excerpt(store, row, field, page, line, count):
    require(integer_in(line, 1), "invalid line")
    bounds(line - 1, count)
    field, value = select_text(store, row, field, page)
    lines = value.splitlines()
    result = paginate(lines, line - 1, count)
    return dict(identity(row), field=field, page=page, line=line, **result)
