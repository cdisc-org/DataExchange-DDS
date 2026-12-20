"""The ``dds`` command line."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .canonical import checksum
from .findings import RULES
from .instance import load_document
from .profiles import ProfileRegistry, default_profiles_dir
from .validate import IMPLEMENTED_FAMILIES, validate

__all__ = ["main"]


def _registry(args) -> ProfileRegistry:
    reg = ProfileRegistry.from_dir(args.profiles or default_profiles_dir())
    for spec in args.profile_schema or []:
        if "=" not in spec:
            raise SystemExit(f"--profile-schema wants URI=PATH, not {spec!r}")
        claim, path = spec.split("=", 1)
        reg.add_claim_schema(claim, path)
    return reg


def cmd_validate(args) -> int:
    registry = _registry(args)
    reports = [validate(path, links_dir=args.links, rules=args.rules, registry=registry,
                        fetch=not args.offline) for path in args.instance]
    if args.format == "json":
        data = [r.to_dict() for r in reports]
        print(json.dumps(data[0] if len(data) == 1 else data, indent=2))
    else:
        print("\n\n".join(r.to_text() for r in reports))
    return 0 if all(r.ok for r in reports) else 1


def cmd_checksum(args) -> int:
    for path in args.instance:
        print(f"{checksum(load_document(path))}  {path}")
    return 0


def cmd_rules(args) -> int:
    for rule in RULES.values():
        family = rule.id.split("-")[0]
        state = "" if family in IMPLEMENTED_FAMILIES else "  (not implemented yet)"
        phase = "" if rule.phase == "v1.0" else f"  [{rule.phase}]"
        print(f"{rule.id}  {rule.severity:7}  {rule.title}{phase}{state}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="dds", description="Validate and trace DDS instances.")
    parser.add_argument("--version", action="version", version=f"dds {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    def add_link_options(p):
        p.add_argument("--links", metavar="DIR",
                       help="folder to look for linked instances in (matched by fileOID and version) "
                            "before their href")
        p.add_argument("--offline", action="store_true", help="never fetch linked instances over http(s)")

    p = sub.add_parser("validate", help="check lineage, links, provenance and profile conformance")
    p.add_argument("instance", type=Path, nargs="+")
    add_link_options(p)
    p.add_argument("--rules", metavar="LIST",
                   help="comma-separated rule families or ids, for example LN,LK-02 (default: all)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.add_argument("--profiles", metavar="DIR", type=Path,
                   help="profiles folder to read claimed profiles' schemas from (default: the repository's)")
    p.add_argument("--profile-schema", metavar="URI=PATH", action="append",
                   help="the JSON Schema to validate a claim against; repeatable")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("checksum", help="print the sha256 checksum that pins an instance (RFC 8785 JCS)")
    p.add_argument("instance", type=Path, nargs="+")
    p.set_defaults(func=cmd_checksum)

    p = sub.add_parser("rules", help="list the validator's rules")
    p.set_defaults(func=cmd_rules)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"dds {args.command}: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
