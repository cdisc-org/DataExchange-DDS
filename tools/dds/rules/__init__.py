"""The traceability rules (DDS Traceability specification, validator rules).

Each module checks one family: lineage (LN), linking (LK), metadata provenance (MP) and
conformance (CF). Rules record findings through a shared :class:`Context`, which also carries the
facts one rule establishes for another, so that one root cause gives one finding: a chain is not
reported as incomplete (LN-05) where the reason is already reported as a missing source (LN-02) or
an unresolved reference (LN-03, LK-01, LK-02).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from ..findings import RULES, Finding
from ..graph import LineageGraph
from ..instance import Instance
from ..links import LinkSet

__all__ = ["Context"]


@dataclass
class Context:
    links: LinkSet
    graph: LineageGraph
    selected: set[str]
    findings: list[Finding] = field(default_factory=list)
    # Subject item OIDs whose own origin is defective (LN-01, LN-02): chains ending there are
    # not reported again by LN-05.
    origin_defects: set[str] = field(default_factory=set)

    @property
    def subject(self) -> Instance:
        return self.links.subject

    def label(self, inst: Instance) -> str:
        return inst.label if inst is self.subject else inst.describe()

    def add(self, rule: str, inst: Instance, path: tuple, message: str,
            fix: str | None = None, oid: str | None = None) -> None:
        if rule not in self.selected:
            return
        self.findings.append(Finding(rule, RULES[rule].severity, self.label(inst), tuple(path),
                                     message, fix, oid))
