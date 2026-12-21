"""Profiles: finding the JSON Schema for a conformance claim, and strip-and-validate views.

A claim is a profile's canonical id, ``/``, and its ``major.minor`` version, for example
``https://cdisc.org/dds/profiles/define-xml/sdtm/1.0``. The registry reads every
``profiles/<name>/profile.yaml`` beside this package, and more schemas can be registered for
claim URIs directly (``--profile-schema URI=PATH``).

An instance that claims several profiles is validated against each one's *view*: the part of
the instance that profile owns. The view keeps the header, the provenance and the links; keeps
only the claims the profile accepts; keeps the item groups of the profile's lifecycle stage
(Form, Section and Concept groups for the eCRF stage, every other group otherwise); keeps the
code lists, where clauses, conditions and methods those groups use, and the standards its content
references; keeps the root slots that
belong to its stage (study events to the eCRF stage; analyses, displays and the annotated CRF
reference to the Define-XML stage); and removes the extension slots the other claimed profiles
add.
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from .instance import CRF_GROUP_TYPES, as_list

__all__ = ["ProfileEntry", "ProfileRegistry", "build_view", "default_profiles_dir", "group_references",
           "CLAIM_VERSION", "STAGE_BY_ID_PREFIX", "STAGE_ROOT_SLOTS"]

CLAIM_VERSION = re.compile(r"^(?P<id>.+)/(?P<version>\d+\.\d+(?:\.\d+)?)$")

# The lifecycle stage each known profile family owns, for strip-and-validate.
STAGE_BY_ID_PREFIX = (
    ("https://cdisc.org/dds/profiles/crf", "crf"),
    ("https://cdisc.org/dds/profiles/define-xml", "define"),
)
# Root slots that belong to one stage: a view for another stage leaves them out.
STAGE_ROOT_SLOTS = {
    "studyEvents": "crf",
    "analyses": "define",
    "displays": "define",
    "annotatedCRFs": "define",      # def:AnnotatedCRF; a single reference in the Define-XML profile
}


def default_profiles_dir() -> Path | None:
    candidate = Path(__file__).resolve().parents[2] / "profiles"
    return candidate if candidate.is_dir() else None


@dataclass
class ProfileEntry:
    id: str
    version: str
    schema_path: Path
    snapshot_path: Path | None = None
    stage: str | None = None
    _schema: dict | None = field(default=None, repr=False)
    _extensions: set | None = field(default=None, repr=False)

    @property
    def schema(self) -> dict:
        if self._schema is None:
            self._schema = json.loads(self.schema_path.read_text(encoding="utf-8"))
        return self._schema

    def claim_pattern(self) -> re.Pattern | None:
        items = (self.schema.get("properties", {}).get("profile") or {}).get("items") or {}
        pattern = items.get("pattern") if isinstance(items, dict) else None
        return re.compile(pattern) if pattern else None

    def accepts_claim(self, claim: str) -> bool:
        pattern = self.claim_pattern()
        if pattern is not None:
            return bool(pattern.search(claim))
        return claim.startswith(self.id + "/")

    def extension_slots(self) -> dict[str, set[str]]:
        """The slots this profile adds (annotated dds.profile.extension), by class name."""
        if self._extensions is None:
            by_class: dict[str, set[str]] = {}
            if self.snapshot_path and self.snapshot_path.exists():
                snap = yaml.safe_load(self.snapshot_path.read_text(encoding="utf-8")) or {}
                for cname, cdef in (snap.get("classes") or {}).items():
                    for aname, adef in ((cdef or {}).get("attributes") or {}).items():
                        ann = (adef or {}).get("annotations") or {}
                        val = ann.get("dds.profile.extension")
                        if isinstance(val, dict):
                            val = val.get("value")
                        if str(val).lower() == "true":
                            by_class.setdefault(cname, set()).add(aname)
            self._extensions = by_class
        return self._extensions


def _stage_for(profile_id: str) -> str | None:
    for prefix, stage in STAGE_BY_ID_PREFIX:
        if profile_id == prefix or profile_id.startswith(prefix + "/"):
            return stage
    return None


class ProfileRegistry:
    def __init__(self) -> None:
        self.entries: list[ProfileEntry] = []
        self.by_claim: dict[str, ProfileEntry] = {}

    @classmethod
    def from_dir(cls, profiles_dir: str | Path | None) -> "ProfileRegistry":
        reg = cls()
        if profiles_dir is None:
            return reg
        for diff in sorted(Path(profiles_dir).glob("*/profile.yaml")):
            folder = diff.parent
            schema = folder / f"{folder.name}.schema.json"
            if not schema.exists():
                continue
            meta = yaml.safe_load(diff.read_text(encoding="utf-8")) or {}
            pid, version = str(meta.get("id") or ""), str(meta.get("version") or "")
            if pid and version:
                snapshot = folder / "snapshot.yaml"
                reg.entries.append(ProfileEntry(pid, version, schema,
                                                snapshot if snapshot.exists() else None, _stage_for(pid)))
        return reg

    def add_claim_schema(self, claim: str, schema_path: str | Path) -> None:
        m = CLAIM_VERSION.match(claim)
        pid = m.group("id") if m else claim
        version = m.group("version") if m else ""
        self.by_claim[claim] = ProfileEntry(pid, version, Path(schema_path), None, _stage_for(pid))

    def lookup(self, claim: str) -> ProfileEntry | None:
        if claim in self.by_claim:
            return self.by_claim[claim]
        m = CLAIM_VERSION.match(claim)
        if not m:
            return None
        pid, segment = m.group("id"), m.group("version")
        for entry in self.entries:
            if entry.id == pid and (entry.version == segment or entry.version.startswith(segment + ".")):
                return entry
        return None


# -- strip-and-validate views ---------------------------------------------------------------

_ROOT_FILTERED = ("itemGroups", "codeLists", "whereClauses", "conditions", "methods",
                  "profile") + tuple(STAGE_ROOT_SLOTS)


def build_view(doc: dict, target: ProfileEntry, others: list[ProfileEntry]
               ) -> tuple[dict, dict[str, list[int]]]:
    """Return (view, index_map). ``index_map[list_name][view_index]`` is the index the element
    had in the instance, so findings on the view point at the instance."""
    stage = target.stage
    view: dict[str, Any] = {}
    index_map: dict[str, list[int]] = {}

    def keep_list(name: str, keep) -> None:
        values = as_list(doc.get(name))
        kept = [(i, v) for i, v in enumerate(values) if keep(v)]
        if name in doc:
            view[name] = [copy.deepcopy(v) for _, v in kept]
            index_map[name] = [i for i, _ in kept]
            if not view[name] and name != "profile":
                del view[name]

    for key, value in doc.items():
        if key not in _ROOT_FILTERED:
            view[key] = copy.deepcopy(value)

    keep_list("profile", lambda c: isinstance(c, str) and target.accepts_claim(c))

    def in_stage(group: Any) -> bool:
        if not isinstance(group, dict) or stage is None:
            return True
        is_crf = group.get("type") in CRF_GROUP_TYPES
        return is_crf if stage == "crf" else not is_crf

    keep_list("itemGroups", in_stage)
    if stage is None:
        for name in _ROOT_FILTERED:                 # an unknown stage: keep everything
            if name not in ("profile", "itemGroups") and name in doc:
                view[name] = copy.deepcopy(doc[name])
    else:
        used = group_references(view.get("itemGroups", []), doc, analyses=stage != "crf")
        keep_list("codeLists", lambda v: isinstance(v, dict) and v.get("OID") in used["codeLists"])
        keep_list("whereClauses", lambda v: isinstance(v, dict) and v.get("OID") in used["whereClauses"])
        keep_list("conditions", lambda v: isinstance(v, dict) and v.get("OID") in used["conditions"])
        keep_list("methods", lambda v: isinstance(v, dict) and v.get("OID") in used["methods"])
        for slot, owner in STAGE_ROOT_SLOTS.items():
            if slot in doc and owner == stage:
                view[slot] = copy.deepcopy(doc[slot])

    if stage is not None and "standards" in doc:
        keep = standards_used(view, doc)
        keep_list("standards", lambda v: not isinstance(v, dict) or v.get("OID") in keep)

    strip: dict[str, set[str]] = {}
    for other in others:
        for cname, slots in other.extension_slots().items():
            strip.setdefault(cname, set()).update(slots)
    if strip:
        schema = target.schema
        _strip_extensions(view, schema, schema.get("$defs", {}), strip, _root_class(schema))
    return view, index_map


def standards_used(part: dict, doc: dict) -> set[str]:
    """The OIDs of the standards declared in ``doc`` that belong in ``part`` (a view of it, or one
    side of a split): those ``part``'s content references, and those nothing in ``doc``
    references, which belong to no stage in particular."""
    in_part = _standard_refs({k: v for k, v in part.items() if k != "standards"})
    anywhere = _standard_refs({k: v for k, v in doc.items() if k != "standards"})
    return {v.get("OID") for v in as_list(doc.get("standards")) if isinstance(v, dict)
            and (v.get("OID") in in_part or v.get("OID") not in anywhere)}


def _standard_refs(node: Any) -> set[str]:
    """Every string value of a ``standard`` key (item groups, items, implements, inputs)."""
    found: set[str] = set()
    if isinstance(node, dict):
        if isinstance(node.get("standard"), str):
            found.add(node["standard"])
        for v in node.values():
            found |= _standard_refs(v)
    elif isinstance(node, list):
        for v in node:
            found |= _standard_refs(v)
    return found


def group_references(groups: list, doc: dict, analyses: bool = True) -> dict[str, set]:
    """The code lists, where clauses, conditions and methods that ``groups`` use (and, with
    ``analyses``, that the instance's analyses use), following code list and condition parents."""
    used: dict[str, set] = {"codeLists": set(), "whereClauses": set(), "conditions": set(), "methods": set()}

    def walk_group(g: Any) -> None:
        if not isinstance(g, dict):
            return
        used["whereClauses"].update(r for r in as_list(g.get("applicableWhen")) if isinstance(r, str))
        for item in as_list(g.get("items")):
            if not isinstance(item, dict):
                continue
            if isinstance(item.get("codeList"), str):
                used["codeLists"].add(item["codeList"])
            if isinstance(item.get("method"), str):
                used["methods"].add(item["method"])
            used["whereClauses"].update(r for r in as_list(item.get("applicableWhen")) if isinstance(r, str))
            if isinstance(item.get("collectionExceptionCondition"), str):
                used["conditions"].add(item["collectionExceptionCondition"])
        for s in as_list(g.get("slices")):
            walk_group(s)

    for g in groups:
        walk_group(g)
    for analysis in as_list(doc.get("analyses") if analyses else None):
        if isinstance(analysis, dict):
            used["whereClauses"].update(r for r in as_list(analysis.get("applicableWhen")) if isinstance(r, str))
            if isinstance(analysis.get("analysisMethod"), str):
                used["methods"].add(analysis["analysisMethod"])
    # code lists a used code list was derived from
    code_lists = {c.get("OID"): c for c in as_list(doc.get("codeLists")) if isinstance(c, dict)}
    frontier = list(used["codeLists"])
    while frontier:
        parent = (code_lists.get(frontier.pop()) or {}).get("wasDerivedFrom")
        if isinstance(parent, str) and parent not in used["codeLists"]:
            used["codeLists"].add(parent)
            frontier.append(parent)
    # conditions the used where clauses name, and their children
    conditions = {c.get("OID"): c for c in as_list(doc.get("conditions")) if isinstance(c, dict)}
    for wc in as_list(doc.get("whereClauses")):
        if isinstance(wc, dict) and wc.get("OID") in used["whereClauses"]:
            used["conditions"].update(r for r in as_list(wc.get("conditions")) if isinstance(r, str))
    frontier = list(used["conditions"])
    while frontier:
        for child in as_list((conditions.get(frontier.pop()) or {}).get("conditions")):
            if isinstance(child, str) and child not in used["conditions"]:
                used["conditions"].add(child)
                frontier.append(child)
    return used


def _root_class(schema: dict) -> str:
    title = str(schema.get("title") or "")
    return "MetaDataVersion" if "MetaDataVersion" in schema.get("$defs", {}) else title


def _ref_of(sub: Any) -> str | None:
    """The class a property schema points at: $ref, items.$ref, or the first $ref in anyOf."""
    if not isinstance(sub, dict):
        return None
    for candidate in (sub, sub.get("items")):
        if isinstance(candidate, dict):
            if isinstance(candidate.get("$ref"), str):
                return candidate["$ref"].rsplit("/", 1)[-1]
            for alt in candidate.get("anyOf") or []:
                if isinstance(alt, dict) and isinstance(alt.get("$ref"), str):
                    return alt["$ref"].rsplit("/", 1)[-1]
    return None


def _strip_extensions(node: Any, schema_node: dict, defs: dict, strip: dict[str, set[str]],
                      cls: str) -> None:
    """Remove, class by class, the extension slots of the other claimed profiles that the
    target profile's schema does not define. Guided by the target's JSON Schema, so a slot is
    removed only where it is an extension (DocumentReference.type, not Origin.type)."""
    if isinstance(node, list):
        for v in node:
            _strip_extensions(v, schema_node, defs, strip, cls)
        return
    if not isinstance(node, dict):
        return
    props = schema_node.get("properties", {}) if isinstance(schema_node, dict) else {}
    for key in list(node):
        if key not in props and key in strip.get(cls, ()):
            del node[key]
            continue
        child_cls = _ref_of(props.get(key))
        if child_cls and child_cls in defs:
            _strip_extensions(node[key], defs[child_cls], defs, strip, child_cls)
