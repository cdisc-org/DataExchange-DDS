"""Metadata provenance rules MP-01 to MP-06."""

from __future__ import annotations

from typing import Any, Iterator

from ..graph import origin_types
from ..instance import as_list
from . import Context

__all__ = ["check", "external_references"]


def _walk(node: Any, path: tuple, key: str) -> Iterator[tuple[dict, tuple]]:
    """Every object that has ``key``, wherever it is, with its path."""
    if isinstance(node, dict):
        if key in node:
            yield node, path
        for k, v in node.items():
            yield from _walk(v, path + (k,), key)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            yield from _walk(v, path + (i,), key)


def external_references(data: dict) -> Iterator[tuple[dict, dict, tuple]]:
    """(owner, reference, path) for every ``implements`` entry in an instance."""
    for owner, path in _walk(data, (), "implements"):
        for k, ref in enumerate(as_list(owner.get("implements"))):
            if isinstance(ref, dict):
                yield owner, ref, path + ("implements", k)


def _version(value: Any) -> str:
    return "" if value is None else str(value).strip()


def check(ctx: Context) -> None:
    subject = ctx.subject
    standards, inputs = subject.standards, subject.inputs

    # MP-01, MP-03
    for owner, ref, path in external_references(subject.data):
        who = owner.get("OID") or "an element"
        named = [k for k in ("standard", "input") if ref.get(k)]
        if len(named) != 1:
            ctx.add("MP-01", subject, path,
                    f"the external reference {ref.get('uri') or ''} on {who} names "
                    f"{'both a standard and an input' if named else 'neither a standard nor an input'}; "
                    "it must name exactly one",
                    "set standard to a declared Standard's OID, or input to a declared Input's OID",
                    owner.get("OID"))
            continue
        kind = named[0]
        target_oid = ref[kind]
        table = standards if kind == "standard" else inputs
        target = table.get(target_oid) if isinstance(target_oid, str) else None
        if target is None:
            declared = ", ".join(sorted(table)) or "none"
            ctx.add("MP-01", subject, path + (kind,),
                    f"the external reference on {who} names {kind} {target_oid}, which the instance does "
                    f"not declare (declared {kind}s: {declared})",
                    f"declare {target_oid} in {'standards' if kind == 'standard' else 'inputs'}, or "
                    "correct the reference", owner.get("OID"))
            continue
        asserted, declared_version = _version(ref.get("version")), _version(target.data.get("version"))
        if asserted and declared_version and asserted != declared_version:
            ctx.add("MP-03", subject, path + ("version",),
                    f"the external reference on {who} asserts version {asserted}, but {kind} "
                    f"{target_oid} is declared at version {declared_version}",
                    "remove the reference's version (it comes from the declaration), or correct it",
                    owner.get("OID"))

    # MP-02
    for table, what in ((standards, "standard"), (inputs, "input")):
        for el in table.values():
            if not _version(el.data.get("version")):
                ctx.add("MP-02", subject, el.path,
                        f"declared {what} {el.oid} carries no version, so nothing says which release "
                        "the instance was built from",
                        "add the release, package date or file version", el.oid)

    # MP-04
    activities = subject.activities
    for act in activities.values():
        d = act.data
        missing = [k for k in ("tool", "toolVersion") if not _version(d.get(k))]
        if missing:
            ctx.add("MP-04", subject, act.path,
                    f"generation activity {act.oid} does not name its {' and '.join(missing)}",
                    "record the generating software and its release (toolRevision can add a commit)",
                    act.oid)
        used = [u for u in as_list(d.get("used")) if isinstance(u, str) and u]
        if not used:
            ctx.add("MP-04", subject, act.path,
                    f"generation activity {act.oid} uses no input",
                    "list the inputs the activity read in used", act.oid)
        for k, oid in enumerate(as_list(d.get("used"))):
            if isinstance(oid, str) and oid and oid not in inputs:
                ctx.add("MP-04", subject, act.path + ("used", k),
                        f"generation activity {act.oid} uses {oid}, which the instance does not declare "
                        "as an input",
                        f"declare {oid} in inputs, or correct the reference", act.oid)

    # MP-05
    for owner, path in _walk(subject.data, (), "generatedBy"):
        for k, oid in enumerate(as_list(owner.get("generatedBy"))):
            if isinstance(oid, str) and oid not in activities:
                ctx.add("MP-05", subject, path + ("generatedBy", k),
                        f"{owner.get('OID') or 'an element'} names generation activity {oid}, which the "
                        "instance does not declare",
                        f"declare {oid} in generation, or correct the reference", owner.get("OID"))
    for act in activities.values():
        for k, oid in enumerate(as_list(act.data.get("informedBy"))):
            if isinstance(oid, str) and oid not in activities:
                ctx.add("MP-05", subject, act.path + ("informedBy", k),
                        f"generation activity {act.oid} builds on {oid}, which the instance does not declare",
                        f"declare {oid} in generation, or correct the reference", act.oid)

    # MP-06
    usdm = {oid for oid, el in inputs.items() if el.data.get("type") == "USDM"}
    if usdm:
        for item in subject.items.values():
            if "Protocol" not in origin_types(item):
                continue
            refs = [r for r in as_list(item.data.get("implements")) if isinstance(r, dict)]
            if not any(r.get("input") in usdm for r in refs):
                ctx.add("MP-06", subject, item.path,
                        f"{item.oid} has a Protocol origin but implements no element of the declared USDM "
                        f"input ({', '.join(sorted(usdm))})",
                        "add an implements reference to the USDM element the value comes from, with input "
                        f"{sorted(usdm)[0]}", item.oid)
