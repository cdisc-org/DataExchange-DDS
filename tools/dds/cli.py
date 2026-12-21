"""The ``dds`` command line."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import __version__
from .canonical import checksum
from .findings import RULES
from .instance import load_document, load_instance
from .links import LinkSet
from .profiles import ProfileRegistry, default_profiles_dir
from .regroup import merge, split
from .trace import render_all_text, render_mermaid, render_text, trace, trace_all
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


def cmd_trace(args) -> int:
    if args.all:
        if args.oid:
            raise ValueError("give an OID or --all, not both")
        if args.format == "mermaid":
            raise ValueError("--all writes text or json; trace one item for a diagram")
        record = trace_all(args.instance, links_dir=args.links, provenance=not args.no_provenance,
                           fetch=not args.offline)
        print(json.dumps(record, indent=2) if args.format == "json" else render_all_text(record))
        return 0 if record["summary"]["incomplete"] == 0 else 1
    if not args.oid:
        raise ValueError("give the OID of the item to trace, or --all")
    record = trace(args.instance, args.oid, links_dir=args.links, direction=args.direction, depth=args.depth,
                   provenance=not args.no_provenance, fetch=not args.offline)
    if args.format == "json":
        print(json.dumps(record, indent=2))
    elif args.format == "mermaid":
        print(render_mermaid(record))
    else:
        print(render_text(record))
    return 0 if record.get("summary", {"complete": True})["complete"] else 1


def _write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def cmd_split(args) -> int:
    doc = load_document(args.instance)
    groups = {g.strip() for g in args.groups.split(",") if g.strip()} if args.groups else None
    href = args.href
    if href is None:
        href = os.path.relpath(args.upstream.resolve(), args.downstream.resolve().parent).replace(os.sep, "/")
    up, down = split(doc, args.prefix, groups=groups, stage=args.stage, file_oid=args.file_oid,
                     version=args.version, href=href)
    _write(args.upstream, up)
    _write(args.downstream, down)
    print(f"wrote {args.upstream} ({len(up.get('itemGroups', []))} item groups) and {args.downstream} "
          f"({len(down.get('itemGroups', []))} item groups, linking '{args.prefix}')")
    return 0


def cmd_merge(args) -> int:
    links = LinkSet(load_instance(args.instance), links_dir=args.links, fetch=not args.offline)
    merged = merge(links, args.prefix)
    _write(args.output, merged)
    print(f"wrote {args.output} ({len(merged.get('itemGroups', []))} item groups)")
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
                       help="folder to look for linked instances in, not its subfolders (matched by "
                            "fileOID and version), before their href")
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

    p = sub.add_parser("trace", help="follow an item's lineage up to where it starts, or down to what it affects")
    p.add_argument("instance", type=Path)
    p.add_argument("oid", nargs="?", help="the item: a local OID, or prefix:OID for an item in a linked instance")
    p.add_argument("--all", action="store_true", help="trace every item in the instance")
    add_link_options(p)
    p.add_argument("--direction", choices=("up", "down"), default="up",
                   help="up (default) follows lineage back; down finds what is built from the item, across "
                        "the linked set and every instance in --links")
    p.add_argument("--depth", type=int, metavar="N", help="stop after N levels")
    p.add_argument("--no-provenance", action="store_true", help="leave out implements and generatedBy")
    p.add_argument("--format", choices=("text", "json", "mermaid"), default="text")
    p.set_defaults(func=cmd_trace)

    p = sub.add_parser("split", help="move item groups into a new linked instance")
    p.add_argument("instance", type=Path)
    which = p.add_mutually_exclusive_group(required=True)
    which.add_argument("--groups", metavar="OIDS", help="comma-separated OIDs of top-level item groups to move")
    which.add_argument("--stage", choices=("crf", "define"),
                       help="move every eCRF group (Form, Section, Concept), or every other group")
    p.add_argument("--prefix", required=True, help="the prefix the remaining instance uses for the new one, "
                                                   "for example crf")
    p.add_argument("--upstream", "-u", type=Path, required=True, help="where to write the new instance")
    p.add_argument("--downstream", "-d", type=Path, required=True, help="where to write what remains")
    p.add_argument("--file-oid", help="fileOID of the new instance (default: the original's plus .PREFIX)")
    p.add_argument("--version", help="version of the new instance (default: the original's)")
    p.add_argument("--href", help="href the remaining instance records for the new one "
                                  "(default: its path relative to the downstream file)")
    p.set_defaults(func=cmd_split)

    p = sub.add_parser("merge", help="inline linked instances into the instance that links them")
    p.add_argument("instance", type=Path)
    add_link_options(p)
    p.add_argument("--prefix", action="append", help="merge only this linked instance; repeatable "
                                                     "(default: every linked instance)")
    p.add_argument("--output", "-o", type=Path, required=True)
    p.set_defaults(func=cmd_merge)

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
