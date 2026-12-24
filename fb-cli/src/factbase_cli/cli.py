import argparse
import json
import sys

from .application import CommittedError, fingerprint, trust, untrust
from .factbase import OPERATION_THEMES, Factbase
from .projections.views import KnowledgeResult, Projection, Renderer, describe, summary
from .records import dump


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
    bootstrap = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    bootstrap.add_argument("--project", default=".")
    bootstrap.add_argument("--actor")
    bootstrap.add_argument("--safe", action="store_true")
    bootstrap.add_argument("rest", nargs=argparse.REMAINDER)
    options, _ = bootstrap.parse_known_args()
    root = options.project
    if options.rest and options.rest[0] == "serve":
        control = argparse.ArgumentParser(
            prog="factbase serve",
            allow_abbrev=False,
            description="Serve the knowledge bases of a registry, each under /<repository name>/.",
            epilog="Registry, templates and page conventions: references/web-server.md",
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
    if options.rest and options.rest[0] in ("fingerprint", "trust", "untrust"):
        control = argparse.ArgumentParser(prog="factbase " + options.rest[0])
        if options.rest[0] == "trust":
            control.add_argument("digest")
        args = control.parse_args(options.rest[1:])
        if options.rest[0] == "fingerprint":
            print(fingerprint(root))
        elif options.rest[0] == "trust":
            trust(root, args.digest)
        else:
            untrust(root)
        return 0
    project = Factbase(root, options.actor, safe=options.safe)
    public_schema = project.schema()
    parser = argparse.ArgumentParser(
        prog="factbase",
        allow_abbrev=False,
        epilog="\n".join(
            [
                "Instance controls: fingerprint, trust DIGEST, untrust",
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
        description="Factbase 是一个管理实体、文件、证据与公式的项目知识库。",
    )
    parser.add_argument("--project", default=".")
    parser.add_argument("--actor")
    parser.add_argument("--safe", action="store_true")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, spec in public_schema.items():
        cmd = commands.add_parser(
            name,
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
    result = project.call(command, **args)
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
    elif command == "query":
        for row in result:
            print(describe(row))
    elif command == "render":
        print(result["body"])
    else:
        print(json.dumps(result, indent=2, ensure_ascii=False, allow_nan=False))
    if command == "check" and not result["ok"]:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
