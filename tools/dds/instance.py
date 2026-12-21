"""Loading and indexing one DDS instance.

An :class:`Instance` wraps the parsed JSON of a ``MetaDataVersion`` and indexes the elements the
traceability rules and the trace command need, each with its JSON path so that findings can point
at it.

Paths are tuples of keys and list indexes, rendered as ``$.itemGroups[0].items[3]``.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterator

import yaml

__all__ = [
    "Element", "Instance", "load_instance", "load_document", "render_path",
    "START_ORIGINS", "CRF_GROUP_TYPES", "split_ref", "as_list",
]

JsonPath = tuple  # a JSON path: tuple of str keys and int indexes

# Origin types that start a chain of source items (traceability plan section 5.2).
START_ORIGINS = frozenset({"Collected", "Assigned", "Protocol", "Not Available"})
# Item group types that belong to the eCRF lifecycle stage.
CRF_GROUP_TYPES = frozenset({"Form", "Section", "Concept"})


def render_path(path: JsonPath) -> str:
    out = "$"
    for part in path:
        out += f"[{part}]" if isinstance(part, int) else f".{part}"
    return out


def split_ref(ref: str) -> tuple[str | None, str]:
    """Split a reference into (prefix, OID). Unqualified references have prefix None."""
    if ":" in ref:
        prefix, oid = ref.split(":", 1)
        return prefix, oid
    return None, ref


@dataclass
class Element:
    """An indexed element: its kind, OID, JSON content and location."""
    kind: str
    oid: str
    data: dict
    path: JsonPath
    group: "Element | None" = None      # containing item group, for items and slices
    occurrences: list = field(default_factory=list)   # further paths of the same OID

    @property
    def name(self) -> str:
        return str(self.data.get("name") or "")


def load_document(path: str | Path) -> dict:
    """Parse a DDS instance file (JSON, or YAML by extension)."""
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    if p.suffix.lower() in (".yaml", ".yml"):
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f"{p}: a DDS instance must be a JSON object (a MetaDataVersion)")
    return data


class Instance:
    """One DDS instance and its element index."""

    def __init__(self, data: dict, location: str | None = None, label: str | None = None):
        self.data = data
        self.location = location            # file path or URL it was loaded from
        self.label = label or (Path(location).name if location else data.get("OID", "instance"))
        self.items: dict[str, Element] = {}
        self.item_groups: dict[str, Element] = {}
        self.methods: dict[str, Element] = {}
        self.analyses: dict[str, Element] = {}
        self.displays: dict[str, Element] = {}
        self.where_clauses: dict[str, Element] = {}
        self.conditions: dict[str, Element] = {}
        self.code_lists: dict[str, Element] = {}
        self.standards: dict[str, Element] = {}
        self.inputs: dict[str, Element] = {}
        self.activities: dict[str, Element] = {}
        self.links: dict[str, Element] = {}        # LinkedInstance declarations by prefix
        self.study_events: dict[str, Element] = {}
        self.value_lists: dict[str, list[Element]] = {}   # parent item OID -> ValueList slices
        self.vl_parent: dict[str, str] = {}               # value-level item OID -> parent item OID
        self._index()

    # -- identity ------------------------------------------------------------

    @property
    def oid(self) -> str:
        return str(self.data.get("OID") or "")

    @property
    def file_oid(self) -> str:
        return str(self.data.get("fileOID") or "")

    @property
    def version(self) -> str:
        v = self.data.get("version")
        return "" if v is None else str(v)

    @property
    def claims(self) -> list[str]:
        claims = self.data.get("profile") or []
        return [claims] if isinstance(claims, str) else [str(c) for c in claims]

    def describe(self) -> str:
        """``label (fileOID version)`` for messages."""
        ident = " ".join(x for x in (self.file_oid, self.version) if x)
        return f"{self.label} ({ident})" if ident else self.label

    # -- indexing ------------------------------------------------------------

    def _add(self, table: dict, kind: str, data: Any, path: JsonPath, group: Element | None = None):
        if not isinstance(data, dict):
            return None
        oid = data.get("OID")
        if not isinstance(oid, str) or not oid:
            return None
        if oid in table:
            table[oid].occurrences.append(path)
            return table[oid]
        el = Element(kind, oid, data, path, group)
        table[oid] = el
        return el

    def _walk_groups(self, groups: Any, path: JsonPath, parent: Element | None) -> None:
        for i, group in enumerate(as_list(groups)):
            gpath = path + (i,)
            el = self._add(self.item_groups, "ItemGroup", group, gpath, parent)
            if el is None:
                continue
            if el.occurrences and el.path != gpath:
                continue        # the same group inlined twice: index it once
            if group.get("type") == "ValueList" and isinstance(group.get("wasDerivedFrom"), str):
                self.value_lists.setdefault(group["wasDerivedFrom"], []).append(el)
            for j, item in enumerate(as_list(group.get("items"))):
                item_el = self._add(self.items, "Item", item, gpath + ("items", j), el)
                if item_el is not None and group.get("type") == "ValueList" \
                        and isinstance(group.get("wasDerivedFrom"), str):
                    self.vl_parent.setdefault(item_el.oid, group["wasDerivedFrom"])
            self._walk_groups(group.get("slices"), gpath + ("slices",), el)

    def _index(self) -> None:
        d = self.data
        self._walk_groups(d.get("itemGroups"), ("itemGroups",), None)
        for j, item in enumerate(as_list(d.get("items"))):
            self._add(self.items, "Item", item, ("items", j))
        for key, table, kind in (
            ("methods", self.methods, "Method"),
            ("analyses", self.analyses, "Analysis"),
            ("displays", self.displays, "Display"),
            ("whereClauses", self.where_clauses, "WhereClause"),
            ("conditions", self.conditions, "Condition"),
            ("codeLists", self.code_lists, "CodeList"),
            ("standards", self.standards, "Standard"),
            ("inputs", self.inputs, "Input"),
            ("generation", self.activities, "GenerationActivity"),
            ("linkedInstances", self.links, "LinkedInstance"),
            ("studyEvents", self.study_events, "StudyEvent"),
        ):
            for j, el in enumerate(as_list(d.get(key))):
                self._add(table, kind, el, (key, j))

    # -- lookups ---------------------------------------------------------------

    def method_like(self, oid: str) -> Element | None:
        """A Method or an Analysis (Analysis is a Method) by OID."""
        return self.methods.get(oid) or self.analyses.get(oid)

    def lookup(self, oid: str) -> Element | None:
        """Any indexed element by OID."""
        for table in (self.items, self.item_groups, self.methods, self.analyses, self.where_clauses,
                      self.conditions, self.code_lists, self.displays, self.standards, self.inputs,
                      self.activities, self.study_events):
            if oid in table:
                return table[oid]
        return None

    def top_group(self, el: Element) -> Element | None:
        """The top-level item group an item or slice belongs to."""
        g = el if el.kind == "ItemGroup" else el.group
        while g is not None and g.group is not None:
            g = g.group
        return g

    def is_value_level(self, item_oid: str) -> bool:
        return item_oid in self.vl_parent

    def value_level_items(self, parent_oid: str) -> list[Element]:
        """The items of the ValueList slices that name ``parent_oid`` as their parent."""
        out = []
        for vl in self.value_lists.get(parent_oid, []):
            for item in as_list(vl.data.get("items")):
                oid = item.get("OID") if isinstance(item, dict) else None
                if oid in self.items:
                    out.append(self.items[oid])
        return out

    def is_crf_group(self, group: Element | None) -> bool:
        """True when a group belongs to the eCRF stage (Form, Section or Concept)."""
        top = self.top_group(group) if group is not None else None
        return bool(top is not None and top.data.get("type") in CRF_GROUP_TYPES)

    def crf_items(self) -> Iterator[Element]:
        for item in self.items.values():
            if self.is_crf_group(item.group):
                yield item

    def iter_oids(self) -> Iterator[tuple[str, JsonPath]]:
        """Every ``OID`` value in the document, wherever it is, with its path."""
        def walk(node: Any, path: JsonPath):
            if isinstance(node, dict):
                oid = node.get("OID")
                if isinstance(oid, str):
                    yield oid, path + ("OID",)
                for k, v in node.items():
                    yield from walk(v, path + (k,))
            elif isinstance(node, list):
                for i, v in enumerate(node):
                    yield from walk(v, path + (i,))
        yield from walk(self.data, ())


def as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]          # tolerate a producer that wrote one object for a list


def load_instance(path: str | Path, label: str | None = None) -> Instance:
    return Instance(load_document(path), location=str(path), label=label)
