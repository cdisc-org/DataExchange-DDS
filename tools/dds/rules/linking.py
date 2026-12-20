"""Linking rules LK-01 to LK-05."""

from __future__ import annotations

from typing import Iterator

from ..instance import Instance, as_list, split_ref
from . import Context

__all__ = ["check", "reference_slots"]


def reference_slots(inst: Instance) -> Iterator[tuple[str, tuple]]:
    """Every reference that may point across instances, with its path: source items, method
    parameter items, item methods, where clauses, analysis inputs and methods, display analyses,
    and the parent item a value list names."""
    for item in inst.items.values():
        d = item.data
        for i, origin in enumerate(as_list(d.get("origin"))):
            if not isinstance(origin, dict):
                continue
            for j, si in enumerate(as_list(origin.get("sourceItems"))):
                if isinstance(si, dict) and isinstance(si.get("item"), str):
                    yield si["item"], item.path + ("origin", i, "sourceItems", j, "item")
        if isinstance(d.get("method"), str):
            yield d["method"], item.path + ("method",)
        for k, ref in enumerate(as_list(d.get("applicableWhen"))):
            if isinstance(ref, str):
                yield ref, item.path + ("applicableWhen", k)
    for group in inst.item_groups.values():
        if group.data.get("type") == "ValueList" and isinstance(group.data.get("wasDerivedFrom"), str):
            yield group.data["wasDerivedFrom"], group.path + ("wasDerivedFrom",)
    for table in (inst.methods, inst.analyses):
        for method in table.values():
            sig = method.data.get("signature")
            params = []
            if isinstance(sig, dict):
                params += [(p, method.path + ("signature", "parameters", i))
                           for i, p in enumerate(as_list(sig.get("parameters")))]
            for i, fe in enumerate(as_list(method.data.get("expressions"))):
                if isinstance(fe, dict):
                    params += [(p, method.path + ("expressions", i, "parameters", j))
                               for j, p in enumerate(as_list(fe.get("parameters")))]
            for p, ppath in params:
                if not isinstance(p, dict):
                    continue
                for k, ref in enumerate(as_list(p.get("items"))):
                    if isinstance(ref, str):
                        yield ref, ppath + ("items", k)
                for k, ref in enumerate(as_list(p.get("applicableWhen"))):
                    if isinstance(ref, str):
                        yield ref, ppath + ("applicableWhen", k)
    for analysis in inst.analyses.values():
        d = analysis.data
        for k, ref in enumerate(as_list(d.get("inputData"))):
            if isinstance(ref, str):
                yield ref, analysis.path + ("inputData", k)
        if isinstance(d.get("analysisMethod"), str):
            yield d["analysisMethod"], analysis.path + ("analysisMethod",)
        for k, ref in enumerate(as_list(d.get("applicableWhen"))):
            if isinstance(ref, str):
                yield ref, analysis.path + ("applicableWhen", k)
    for display in inst.displays.values():
        if isinstance(display.data.get("analysis"), str):
            yield display.data["analysis"], display.path + ("analysis",)


def check(ctx: Context) -> None:
    subject = ctx.subject

    # LK-01
    for ref, path in reference_slots(subject):
        prefix, _ = split_ref(ref)
        if prefix is not None and prefix not in subject.links:
            declared = ", ".join(sorted(subject.links)) or "none"
            ctx.add("LK-01", subject, path,
                    f"reference {ref} uses prefix '{prefix}', which linkedInstances does not declare "
                    f"(declared: {declared})",
                    f"declare the linked instance '{prefix}' with its fileOID, version and href, or "
                    "correct the prefix")

    # LK-02, LK-03 (found while loading the linked instances)
    for issue in ctx.links.issues:
        path = issue.declaration.path if issue.declaration is not None else ()
        ctx.add(issue.rule, issue.instance, path, issue.message, issue.fix,
                issue.declaration.oid if issue.declaration is not None else None)

    # LK-04
    for oid, path in subject.iter_oids():
        if ":" in oid:
            ctx.add("LK-04", subject, path,
                    f"OID {oid} contains ':', which is reserved for qualified references (prefix:OID)",
                    "rename the element without ':'", oid)

    # LK-05
    for prefix, decl in subject.links.items():
        link = ctx.links.linked(subject, prefix)
        if link is None or link.target is None:
            continue
        claims = link.target.claims
        expected = [str(p) for p in as_list(decl.data.get("profile")) if p]
        if not claims:
            ctx.add("LK-05", subject, decl.path,
                    f"linked instance '{prefix}' ({link.target.describe()}) makes no profile claim, so "
                    "nothing shows it is the kind of stage this link expects",
                    "add a root profile claim to the linked instance", prefix)
        elif expected and not set(expected) <= set(claims):
            missing = ", ".join(p for p in expected if p not in claims)
            ctx.add("LK-05", subject, decl.path + ("profile",),
                    f"linked instance '{prefix}' is expected to claim {missing}, but claims "
                    f"{', '.join(claims)}",
                    "point the link at the right instance, or correct the expected profile", prefix)
