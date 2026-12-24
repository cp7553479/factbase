import argparse
import getpass
import json
import sys
from contextlib import suppress
from shlex import quote

from .application import CommittedError, load
from .factbase import OPERATION_THEMES, Factbase
from .persistence import references
from .projections.navigation import directory_summary
from .projections.views import KnowledgeResult, Projection, Renderer, describe, summary
from .records import dump
from .runtime.dispatch import dispatch, validate
from .store import Store


def _operation_help(spec):
    """Build one concise help block from the canonical operation schema."""
    lines = [spec["description"] or "No description provided."]
    params = spec.get("parameters", {})
    if params:
        lines += ["", "Inputs:"]
        for key, param in params.items():
            state = "required" if param["required"] else f"default={param['default']!r}"
            lines.append(f"  {key} ({param['type']}, {state})")
    lines += [
        "",
        "Returns:",
        f"  Serializable result for the {spec['mode']} operation (use --json for JSON).",
        "",
        "Typical errors:",
        "  Invalid arguments or application validation failures are reported as JSON on stderr.",
    ]
    return "\n".join(lines)


def _directory_reminder(store, path):
    # Managed files are still staged when the final index is available.
    if path in store.changes:
        exists = store.changes[path][1] is not None
    else:
        exists = path in store.unchanged or (store.root / path).is_file()
    if not exists:
        yield f"缺少 {path}，请创建并登记，写明收录范围、各实体摘要和写入维度。"
        return
    readme = store.rows.live(store.owner(path))
    if not readme or readme["path"] != path or readme["body"] is None:
        yield f"目录说明未登记，请运行 register {quote(path)}。"
    elif not directory_summary(readme):
        yield f"{path} 没有目录摘要，请补充 description 或正文普通文本后重新登记。"


def _reminders(store):
    directories = set()
    for old, row in store.written.values():
        path = row["path"]
        if row["deleted"] or not path:
            continue
        directory = path.rpartition("/")[0]
        if directory and directory not in directories:
            directories.add(directory)
            yield from _directory_reminder(store, directory + "/README.md")
        if row["body"] is not None and row["body"] != old.get("body"):
            for target, _, rev in references.neighbors(store, row, "out", -1, 0):
                if rev is None:
                    yield f"{path} 引用的 [[crite:{target}]] 目标不存在，请更正 ID 或登记目标节点。"


def main():
    try:
        return run()
    except CommittedError as exc:
        print(dump({"committed": True, "errors": exc.errors}), file=sys.stderr)
        return 3
    except Exception as exc:  # noqa: BLE001 - CLI boundary for application errors
        print(dump({"error": str(exc)}), file=sys.stderr)
        return 2


def run():
    help_flags = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    help_flags.add_argument("-h", "--help", action="store_true")
    bootstrap = argparse.ArgumentParser(add_help=False, allow_abbrev=False, parents=[help_flags])
    bootstrap.add_argument("--project", default=".")
    bootstrap.add_argument("--actor")
    bootstrap.add_argument("--safe", action="store_true")
    bootstrap.add_argument("rest", nargs=argparse.REMAINDER)
    options, _ = bootstrap.parse_known_args()
    if options.rest and options.rest[0] == "serve":
        control = argparse.ArgumentParser(
            prog="factbase serve",
            allow_abbrev=False,
            description="Serve the knowledge bases of a registry, each under /<repository name>/.",
            epilog="Registry, templates and page conventions: references/projects/web-server.md",
        )
        control.add_argument("--port", type=int, default=8000, help="listen on 127.0.0.1 (default port 8000)")
        control.add_argument("--reload", action="store_true", help="restart when a Python file under .factbase/web changes")
        control.add_argument("--registry", help="JSON file mapping repository names to knowledge base roots (default: repositories.json in the Skill root)")
        if sys.argv[1] != "serve":
            control.error("serve uses the registry and takes no project options")
        args = control.parse_args(options.rest[1:])
        try:
            from .serve import serve
        except ModuleNotFoundError as exc:
            raise RuntimeError(f'{exc}. Install the web extra with "$PYTHON" -m pip install "$FB_ROOT/fb-cli[web]"') from exc
        serve(**vars(args))
        return 0
    store = Store(options.project, options.actor or getpass.getuser())
    store.operations = Factbase._operations()
    command = options.rest[0] if options.rest else None
    # Core commands can be parsed before loading any project code. Extension
    # commands need the project's signature, including for their own help.
    core = store.operations.get(command)
    if command and not core and not options.help and not options.safe:
        flags, _ = help_flags.parse_known_args(options.rest[1:])
        if not flags.help and (store.folder / "app.py").is_file() and store.file.exists():
            store._check_schema()
    if options.help or not core or (core.mode == "local" and command != "init"):
        store.app = load(store.root, options.safe)
        store.operations = Factbase._operations(store.app)
    public_schema = store.operations["schema"].handler(store)
    parser = argparse.ArgumentParser(
        prog="factbase",
        allow_abbrev=False,
        epilog="\n".join(
            [
                "Web server: serve [--port PORT] [--reload] [--registry FILE]",
                "",
                "Operation themes:",
            ]
            + [
                f"  {theme}: {', '.join(sorted(names & public_schema.keys()))}"
                for theme, names in OPERATION_THEMES.items()
                if names & public_schema.keys()
            ]
        ),
        description="Factbase 是一个管理实体、文件、证据与关系的项目知识库。",
    )
    parser.add_argument("--project", default=".")
    parser.add_argument("--actor")
    parser.add_argument("--safe", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, spec in public_schema.items():
        cmd = commands.add_parser(
            name,
            allow_abbrev=False,
            help=spec["description"],
            description=_operation_help(spec),
            formatter_class=argparse.RawDescriptionHelpFormatter,
        )
        cmd.add_argument("--json", action="store_true", help="compact JSON")
        for key, param in spec["parameters"].items():
            if param["positional"] and not param["required"]:
                cmd.add_argument(
                    key,
                    nargs="?",
                    default=argparse.SUPPRESS,
                    help=f"{param['type']} value (default: {param['default']!r})",
                )
                continue
            option = key if param["required"] else "--" + key.replace("_", "-")
            if param["type"] == "bool":
                cmd.add_argument(option, action="store_true", help=f"enable {key}")
            else:
                cmd.add_argument(
                    option,
                    type={
                        "int": int,
                        "dict": json.loads,
                        "list": json.loads,
                        "float": float,
                        "str": str,
                    }[param["type"]],
                    default=argparse.SUPPRESS,
                    help=(
                        f"{param['type']} value"
                        + (
                            f" (default: {param['default']!r})"
                            if not param["required"]
                            else ""
                        )
                    ),
                )
    args = vars(parser.parse_args())
    for key in ("project", "actor", "safe"):
        args.pop(key)
    command = args.pop("command")
    compact = args.pop("json")
    if command == "read" and not compact:
        args.setdefault("format", "text")
    reminders = []

    def collect(store):
        # Optional CLI advice must never abort a write.
        with suppress(Exception):
            reminders.extend(_reminders(store))

    spec = store.operations[command]
    if spec.mode == "local":
        result = spec.handler(store, **args)
    else:
        args = validate(spec, args)
        project = Factbase(store.root, store.actor, safe=options.safe)
        if spec.extension:
            project.application = store.app
        result = dispatch(project._store(), spec, args, checked=True, collect=collect)
    if isinstance(result, Projection) and not compact and command != "read":
        print(Renderer().render(result))
    elif isinstance(result, (KnowledgeResult, Projection)):
        print(
            dump(result.to_dict())
            if compact or command == "read"
            else describe(summary(result.entity))
        )
    elif compact:
        print(dump(result))
    elif isinstance(result, str):
        print(result)

    else:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    if command == "check" and not result["ok"]:
        return 1
    with suppress(Exception):
        for line in reminders:
            print("[FACTBASE REMINDER]", line.replace("\r", "\\r").replace("\n", "\\n"), file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
