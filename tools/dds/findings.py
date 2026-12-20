"""Findings, the rule catalogue, and validation reports."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from .instance import render_path

__all__ = ["Rule", "RULES", "Finding", "Report", "select_rules"]


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str        # error | warning
    title: str
    phase: str = "v1.0"  # v1.0, or the later phase the rule is designed for


_R = Rule
RULES: dict[str, Rule] = {r.id: r for r in [
    # Lineage
    _R("LN-01", "error", "Every Derived item has a method."),
    _R("LN-02", "error", "Every Derived item names at least one source item; every Predecessor item names exactly one."),
    _R("LN-03", "error", "Every source item resolves to an item, locally or in a declared linked instance."),
    _R("LN-04", "error", "Every method parameter item resolves to an item."),
    _R("LN-05", "error", "Every chain ends at an origin that starts one: Collected, Assigned, Protocol, or Not Available, with no further source items."),
    _R("LN-06", "error", "The lineage graph has no cycles."),
    _R("LN-07", "warning", "For a Derived item, the items its method reads equal its source items."),
    _R("LN-08", "warning", "An Other origin cites a document and never completes a chain."),
    _R("LN-09", "error", "A Predecessor item has no method."),
    _R("LN-10", "warning", "A variable with more than one Collected source has a value list stating which source applies when."),
    _R("LN-11", "warning", "A CRF item's crfSdtmTarget and the SDTM side's source items agree in both directions."),
    _R("LN-12", "error", "Every Analysis.inputData reference resolves, and every item its parameters read belongs to an input group.", "ADaM/ARD"),
    _R("LN-13", "error", "Every Display references an Analysis.", "ADaM/ARD"),
    # Linking
    _R("LK-01", "error", "The prefix of every qualified reference is declared in linkedInstances."),
    _R("LK-02", "error", "Every linked instance resolves at its href, its fileOID and version match the declaration, and its content matches a declared checksum."),
    _R("LK-03", "error", "Links between instances form a directed acyclic graph."),
    _R("LK-04", "error", "No OID contains ':'."),
    _R("LK-05", "warning", "A linked instance claims a profile, and it is a profile the declaration expects."),
    # Metadata provenance
    _R("MP-01", "error", "Every external reference names exactly one standard or input that the instance declares."),
    _R("MP-02", "error", "Every declared standard and input carries a version."),
    _R("MP-03", "error", "A version given on an external reference equals the version of the standard or input it names."),
    _R("MP-04", "error", "Every generation activity names a tool and version and uses at least one declared input."),
    _R("MP-05", "error", "Every generatedBy reference resolves to a declared generation activity."),
    _R("MP-06", "warning", "When a USDM input is declared, every Protocol-origin item implements a USDM element."),
    # Conformance
    _R("CF-01", "error", "The instance root carries at least one profile claim, and each claim includes a version."),
    _R("CF-02", "error", "The instance validates against every profile it claims."),
]}

FAMILIES = ("LN", "LK", "MP", "CF")


def select_rules(spec: str | None) -> set[str]:
    """Rule ids selected by a comma-separated list of families (LN) and ids (LN-03)."""
    if not spec:
        return set(RULES)
    chosen: set[str] = set()
    for token in (t.strip().upper() for t in spec.split(",") if t.strip()):
        if token in RULES:
            chosen.add(token)
        elif token in FAMILIES:
            chosen.update(r for r in RULES if r.startswith(token + "-"))
        else:
            raise ValueError(f"unknown rule or rule family: {token} (families: {', '.join(FAMILIES)})")
    return chosen


@dataclass
class Finding:
    rule: str
    severity: str
    instance: str        # label of the instance the finding is located in
    path: tuple          # JSON path in that instance
    message: str
    fix: str | None = None
    oid: str | None = None

    @property
    def location(self) -> str:
        return render_path(self.path)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["path"] = self.location
        return {k: v for k, v in d.items() if v is not None}


@dataclass
class Report:
    instance: str
    findings: list[Finding] = field(default_factory=list)
    rules_run: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    @property
    def errors(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[Finding]:
        return [f for f in self.findings if f.severity == "warning"]

    @property
    def ok(self) -> bool:
        return not self.errors

    def rule_ids(self) -> set[str]:
        return {f.rule for f in self.findings}

    def to_dict(self) -> dict:
        return {
            "instance": self.instance,
            "summary": {"errors": len(self.errors), "warnings": len(self.warnings),
                        "rulesRun": self.rules_run},
            "findings": [f.to_dict() for f in self.findings],
            "notes": self.notes,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)

    def to_text(self) -> str:
        lines = []
        for f in sorted(self.findings, key=lambda f: (f.severity != "error", f.rule)):
            lines.append(f"{f.severity.upper():7} {f.rule}  {f.instance}  {f.location}")
            lines.append(f"        {f.message}")
            if f.fix:
                lines.append(f"        fix: {f.fix}")
        for note in self.notes:
            lines.append(f"note    {note}")
        verdict = "passed" if self.ok else "failed"
        lines.append(f"{self.instance}: {verdict} with {len(self.errors)} error(s) and "
                     f"{len(self.warnings)} warning(s); {len(self.rules_run)} rules run")
        return "\n".join(lines)
