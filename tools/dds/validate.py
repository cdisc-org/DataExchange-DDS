"""The validator: runs the traceability rules over an instance and its linked instances."""

from __future__ import annotations

from pathlib import Path

from .findings import Report, select_rules
from .graph import LineageGraph
from .instance import Instance, load_instance
from .links import LinkSet
from .profiles import ProfileRegistry, default_profiles_dir
from .rules import Context, conformance, lineage, linking, provenance

__all__ = ["validate", "IMPLEMENTED_FAMILIES"]

# Rule families in the order they run. Conformance runs last, so that a schema error on an
# element that already has a lineage or linking finding is folded into that finding.
IMPLEMENTED_FAMILIES = ("LK", "LN", "MP", "CF")


def validate(instance: Instance | str | Path, links_dir: str | Path | None = None,
             rules: str | set[str] | None = None, registry: ProfileRegistry | None = None,
             fetch: bool = True) -> Report:
    """Validate an instance. ``rules`` is a comma-separated selection (``"LN,LK-02"``) or a set
    of rule ids; by default every rule runs. Returns a :class:`Report`."""
    inst = instance if isinstance(instance, Instance) else load_instance(instance)
    selected = select_rules(rules) if rules is None or isinstance(rules, str) else set(rules)
    selected = {r for r in selected if r.split("-")[0] in IMPLEMENTED_FAMILIES}
    links = LinkSet(inst, links_dir=links_dir, fetch=fetch)
    ctx = Context(links, LineageGraph(links), selected)
    if registry is None:
        registry = ProfileRegistry.from_dir(default_profiles_dir())

    if any(r.startswith("LK-") for r in selected):
        linking.check(ctx)
    if any(r.startswith("LN-") for r in selected):
        lineage.check(ctx)
    if any(r.startswith("MP-") for r in selected):
        provenance.check(ctx)
    if any(r.startswith("CF-") for r in selected):
        conformance.check(ctx, registry)

    report = Report(inst.label, ctx.findings, sorted(selected))
    for linked in links.instances[1:]:
        report.notes.append(f"linked instance {linked.describe()} loaded from {linked.location}")
    return report
