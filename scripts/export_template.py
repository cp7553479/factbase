#!/usr/bin/env python3
"""Export a sanitized project template from an instantiated Factbase project.

Markdown keeps its YAML field names, Python entities keep their code and shared
helpers stay as they are: instance values, bodies and secrets do not. The page
sources under .factbase/web are copied byte for byte. The rules are documented
in references/projects/template-export.md.
"""

import argparse
import ast
import io
import json
import os
import pprint
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "fb-cli" / "src"))

from factbase_cli.integrations.okf import ENTITY, HEADER, assignment, declaration  # noqa: E402
from factbase_cli.skill import local_only  # noqa: E402
from ruamel.yaml import YAML, YAMLError  # noqa: E402

TEXT = {".py", ".md"}
ENV = {".env", ".env.example"}
KEPT = ("url", "parameters", "template")
ROLE = ("rdfs:label", "rdfs:comment", "rdf:type", "keywords", "aliases")
# Omit cleared ID and type so registration can infer them.
OMIT = ("id", "rdf:type")
SECRET = (
    re.compile(
        r"""\b\w*(?:password|passwd|pwd|secret(?:_?key)?|token"""
        r"""|api_?key|access_?key|credentials?)s?\b["']?\s*[:=]\s*["'][^"'\s]{3,}["']""",
        re.IGNORECASE,
    ),
    re.compile(r"[a-z][a-z0-9+.-]*://[^/\s:@]*:[^@\s{}$]{3,}@"),
    re.compile(
        r"AKIA[0-9A-Z]{16}|sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{36}"
        r"|-----BEGIN [A-Z ]*PRIVATE KEY-----"
    ),
)


def cleared(value):
    """Keep the keys, drop the data: scalars become empty strings, lists empty."""
    if isinstance(value, dict):
        return {key: cleared(item) for key, item in value.items()}
    return [] if isinstance(value, list) else ""


def metadata(meta):
    """Role fields survive only in a file that declares `template: true`."""
    role = meta.get("template") is True
    result = {}
    for key, value in meta.items():
        kept = key in KEPT or role and key in ROLE
        if kept or key not in OMIT:
            result[key] = value if kept else cleared(value)
    return result


def markdown(name, text):
    match = HEADER.match(text)
    if not match:
        return ""
    try:
        meta = YAML(typ="safe").load(match[1])
    except YAMLError as exc:
        raise ValueError(f"{name}: invalid YAML header: {exc}") from exc
    if meta is None:
        # A header of comments only has no field to keep.
        return ""
    if not isinstance(meta, dict):
        raise ValueError(f"{name}: expected YAML mapping")
    out = io.StringIO()
    yaml = YAML(typ="rt")
    yaml.indent(mapping=2, sequence=4, offset=2)
    yaml.dump(metadata(meta), out)
    return f"---\n{out.getvalue()}---\n"


def code(name, text):
    """Keep the module; replace only the entity declaration's instance values."""
    # Column offsets do not count a leading byte order mark, so it is set aside.
    bom = text.startswith("\ufeff")
    raw = text.removeprefix("\ufeff").encode("utf8")
    declared = declaration(name, raw)
    if declared is None:
        return text
    node = assignment(ast.parse(raw, filename=name))
    starts = [0] + [i + 1 for i, b in enumerate(raw) if b == 10]
    first = starts[node.lineno - 1] + node.col_offset
    last = starts[node.end_lineno - 1] + node.end_col_offset
    literal = pprint.pformat(metadata(declared), width=88, sort_dicts=False)
    literal = literal.replace("\n", "\n    ")
    spliced = raw[:first] + f"{ENTITY} = {literal}".encode("utf8") + raw[last:]
    return "\ufeff" * bom + spliced.decode("utf8")


def env_keys(text):
    return [line.split("=", 1)[0].strip().removeprefix("export ") for line in text.splitlines() if "=" in line and not line.lstrip().startswith("#")]


def flagged(text, redact):
    """Lines carrying a hard-coded credential or a term given with --redact."""
    for number, line in enumerate(text.splitlines(), 1):
        if any(pattern.search(line) for pattern in SECRET):
            yield number, "possible credential"
        for term in redact:
            if term.lower() in line.lower():
                yield number, "contains " + term


def export(source, destination, include=(), redact=()):
    """Build the whole template in memory, check it, then write it once."""
    if not source.is_dir():
        raise ValueError("source is not a directory: " + str(source))
    if destination.exists() and any(destination.iterdir()):
        raise ValueError("destination is not empty: " + str(destination))
    plan, skeleton, skipped, env = {}, set(), [], {}
    web = source / ".factbase" / "web"
    for base, dirs, files in os.walk(source):
        base = Path(base)
        drop = {d for d in dirs if local_only(base / d)}
        skipped += [(base / d).relative_to(source).as_posix() + "/" for d in drop]
        dirs[:] = [d for d in dirs if d not in drop]
        skeleton.update((base / d).relative_to(source).as_posix() for d in dirs)
        for name in sorted(files):
            path = base / name
            relative = path.relative_to(source).as_posix()
            page = path.is_relative_to(web)
            if local_only(path, export=True) or not (page or name in ENV or path.suffix in TEXT or path.suffix in include):
                skipped.append(relative)
                continue
            if page and name not in ENV:
                plan[relative] = path.read_bytes()
                continue
            try:
                text = path.read_text(encoding="utf8")
            except UnicodeDecodeError as exc:
                raise ValueError(f"{relative} is not UTF-8 text") from exc
            if name in ENV:
                env.update(dict.fromkeys(env_keys(text)))
            elif path.suffix == ".md":
                plan[relative] = markdown(relative, text)
            elif path.suffix == ".py":
                plan[relative] = code(name, text)
            else:
                plan[relative] = text
    if env:
        plan[".env.example"] = "".join(f"{key}=\n" for key in env)
    problems = []
    for name, content in sorted(plan.items()):
        text = content.decode("utf8", "ignore") if isinstance(content, bytes) else content
        problems.extend(f"{name}:{line} {reason}" for line, reason in flagged(text, redact))
    problems += [f"{name} contains {term}" for name in sorted(plan.keys() | skeleton) for term in redact if term.lower() in name.lower()]
    if problems:
        raise ValueError("export aborted: " + "; ".join(problems))
    for directory in skeleton:
        (destination / directory).mkdir(parents=True, exist_ok=True)
    for name, text in sorted(plan.items()):
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf8"))
    return {
        "output": str(destination),
        "files": sorted(plan),
        "skipped": sorted(skipped),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("source", type=Path, help="instantiated project directory")
    parser.add_argument("destination", type=Path, help="new or empty template directory")
    parser.add_argument(
        "--include",
        nargs="*",
        default=[],
        metavar="SUFFIX",
        help="extra file suffixes to copy verbatim",
    )
    parser.add_argument(
        "--redact",
        nargs="*",
        default=[],
        metavar="TERM",
        help="abort when an exported file's text or name contains TERM",
    )
    args = parser.parse_args(argv)
    try:
        result = export(args.source, args.destination, args.include, args.redact)
    except Exception as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
