"""The lineage graph shared by the validator and the trace command.

Nodes are items in the subject instance or in any instance it links to. Edges point upstream,
from a consumer to what it is built from (traceability plan section 5.1):

==========  ===========================  =================================================
Edge        From -> to                   Source in the model
==========  ===========================  =================================================
source      Item -> Item                 ``Item.origin[].sourceItems[].item``
value       parent Item -> value-level   the ValueList slice whose ``wasDerivedFrom`` names
            Item                         the parent (each branch labelled by its where clause)
reads       Item -> Item (via Method)    ``Item.method`` -> parameters' ``items``
==========  ===========================  =================================================

``Analysis.inputData`` and ``Display.analysis`` are resolved by the rules that check them.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator

from .instance import Element, Instance, START_ORIGINS, as_list
from .links import LinkSet, Resolution

__all__ = ["Node", "Edge", "LineageGraph", "origins", "origin_types"]


def origins(item: Element | dict) -> list[dict]:
    data = item.data if isinstance(item, Element) else item
    return [o for o in as_list(data.get("origin")) if isinstance(o, dict)]


def origin_types(item: Element | dict) -> list[str]:
    return [str(o.get("type")) for o in origins(item) if o.get("type")]


@dataclass(frozen=True)
class Node:
    inst: Instance
    oid: str

    def __hash__(self) -> int:
        return hash((id(self.inst), self.oid))

    def __eq__(self, other: object) -> bool:
        return isinstance(other, Node) and other.inst is self.inst and other.oid == self.oid


@dataclass
class Edge:
    kind: str                       # source | value | reads
    ref: str                        # the reference as written
    resolution: Resolution | None   # None for value edges (always local)
    target: Node | None             # None when the reference does not resolve
    path: tuple                     # where the reference is written, in the referring instance
    label: str = ""                 # where-clause text for value edges, parameter name for reads


class LineageGraph:
    def __init__(self, links: LinkSet):
        self.links = links

    # -- nodes -------------------------------------------------------------------

    def item(self, node: Node) -> Element | None:
        return node.inst.items.get(node.oid)

    def subject_nodes(self) -> Iterator[Node]:
        inst = self.links.subject
        for oid in inst.items:
            yield Node(inst, oid)

    # -- methods -----------------------------------------------------------------

    def method_of(self, node: Node) -> Resolution | None:
        el = self.item(node)
        ref = el.data.get("method") if el else None
        if not isinstance(ref, str) or not ref:
            return None
        return self.links.resolve(node.inst, ref, "method")

    @staticmethod
    def parameters(method: Element) -> Iterator[tuple[dict, tuple]]:
        """Every parameter of a method or analysis, from its signature and its expressions."""
        sig = method.data.get("signature")
        if isinstance(sig, dict):
            for i, p in enumerate(as_list(sig.get("parameters"))):
                if isinstance(p, dict):
                    yield p, method.path + ("signature", "parameters", i)
        for i, fe in enumerate(as_list(method.data.get("expressions"))):
            if isinstance(fe, dict):
                for j, p in enumerate(as_list(fe.get("parameters"))):
                    if isinstance(p, dict):
                        yield p, method.path + ("expressions", i, "parameters", j)

    def method_reads(self, method_inst: Instance, method: Element
                     ) -> list[tuple[dict, str, Resolution, tuple]]:
        """(parameter, reference, resolution, path) for every item a method's parameters bind."""
        out = []
        for param, ppath in self.parameters(method):
            for k, ref in enumerate(as_list(param.get("items"))):
                if isinstance(ref, str) and ref:
                    out.append((param, ref, self.links.resolve(method_inst, ref, "item"),
                                ppath + ("items", k)))
        return out

    # -- edges -------------------------------------------------------------------

    def source_edges(self, node: Node) -> list[Edge]:
        el = self.item(node)
        if el is None:
            return []
        edges = []
        for i, origin in enumerate(origins(el)):
            for j, si in enumerate(as_list(origin.get("sourceItems"))):
                ref = si.get("item") if isinstance(si, dict) else None
                if not isinstance(ref, str) or not ref:
                    continue
                res = self.links.resolve(node.inst, ref, "item")
                target = Node(res.instance, res.oid) if res.ok else None
                edges.append(Edge("source", ref, res, target,
                                  el.path + ("origin", i, "sourceItems", j, "item"),
                                  str(si.get("parameter") or "")))
        return edges

    def value_edges(self, node: Node) -> list[Edge]:
        edges = []
        for vl_item in node.inst.value_level_items(node.oid):
            edges.append(Edge("value", vl_item.oid, None, Node(node.inst, vl_item.oid), vl_item.path,
                              self.where_text(node.inst, vl_item)))
        return edges

    def read_edges(self, node: Node) -> list[Edge]:
        res = self.method_of(node)
        if res is None or not res.ok:
            return []
        edges = []
        for param, ref, r, path in self.method_reads(res.instance, res.element):
            target = Node(r.instance, r.oid) if r.ok else None
            edges.append(Edge("reads", ref, r, target, path, str(param.get("name") or "")))
        return edges

    def upstream(self, node: Node, reads: bool = False) -> list[Edge]:
        edges = self.source_edges(node) + self.value_edges(node)
        if reads:
            edges += self.read_edges(node)
        return edges

    # -- chain ends --------------------------------------------------------------

    def starts_chain(self, node: Node) -> bool:
        """True when the item can end a chain: it has an origin type that starts one."""
        el = self.item(node)
        return el is not None and any(t in START_ORIGINS for t in origin_types(el))

    # -- where clauses -------------------------------------------------------------

    def where_text(self, inst: Instance, item: Element) -> str:
        """Readable text for an item's where clauses, for example ``VSTESTCD = "SYSBP"``."""
        clauses = []
        for ref in as_list(item.data.get("applicableWhen")):
            res = self.links.resolve(inst, ref, "whereClause") if isinstance(ref, str) else None
            if res is None or not res.ok:
                clauses.append(str(ref))
                continue
            parts = []
            for cref in as_list(res.element.data.get("conditions")):
                parts.extend(self._condition_text(res.instance, cref))
            clauses.append(" and ".join(parts) if parts else res.oid)
        return " or ".join(clauses)

    def _condition_text(self, inst: Instance, cref) -> list[str]:
        cond = inst.conditions.get(cref) if isinstance(cref, str) else cref
        data = cond.data if isinstance(cond, Element) else cond
        if not isinstance(data, dict):
            return [str(cref)]
        out = []
        for rc in as_list(data.get("rangeChecks")):
            if not isinstance(rc, dict):
                continue
            item_ref = rc.get("item")
            target = inst.items.get(item_ref) if isinstance(item_ref, str) else None
            name = target.name if target else str(item_ref or "")
            values = [str(v) for v in as_list(rc.get("checkValues"))]
            comp = str(rc.get("comparator") or "EQ")
            symbol = {"EQ": "=", "NE": "!=", "LT": "<", "LE": "<=", "GT": ">", "GE": ">="}.get(comp)
            if symbol and len(values) == 1:
                out.append(f'{name} {symbol} "{values[0]}"')
            else:
                out.append(f"{name} {comp} ({', '.join(values)})")
        for child in as_list(data.get("conditions")):
            out.extend(self._condition_text(inst, child))
        for fe in as_list(data.get("expressions")):
            if isinstance(fe, dict) and fe.get("expression"):
                out.append(str(fe["expression"]))
        return out

    def where_conditions(self, inst: Instance, item: Element) -> set[tuple[str, str]]:
        """(variable name, value) pairs an item's where clauses test with EQ, for LN-11."""
        pairs: set[tuple[str, str]] = set()
        for ref in as_list(item.data.get("applicableWhen")):
            res = self.links.resolve(inst, ref, "whereClause") if isinstance(ref, str) else None
            if res is None or not res.ok:
                continue
            for cref in as_list(res.element.data.get("conditions")):
                cond = res.instance.conditions.get(cref) if isinstance(cref, str) else None
                for rc in as_list(cond.data.get("rangeChecks") if cond else None):
                    if isinstance(rc, dict) and str(rc.get("comparator") or "EQ") in ("EQ", "IN"):
                        target = res.instance.items.get(rc.get("item"))
                        for v in as_list(rc.get("checkValues")):
                            if target:
                                pairs.add((target.name, str(v)))
        return pairs
