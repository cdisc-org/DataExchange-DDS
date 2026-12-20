"""The trace command: an item's lineage back to where it starts, or forward to what it affects.

A trace is a tree of nodes. Going up (the default), a node's children are what it is built from:
its source items, and for a variable with a value list, its value-level items, each labelled by
its where clause. Going down, a node's children are the items built from it, found across the
subject, its linked instances, and every instance in the ``--links`` folder.

Each node records its instance and version, OID, origin, method, documents, where clause and,
unless provenance is turned off, what it implements and which generation activity produced it.
A node's ``status`` says how its branch ends: ``start`` (a chain-starting origin), ``incomplete``
(no source items and no chain-starting origin), ``unresolved`` (a reference that resolves to
nothing), ``cycle``, or ``collapsed`` (the depth limit was reached).
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .graph import LineageGraph, Node, origins
from .instance import Instance, as_list, load_instance
from .links import LinkSet, location_key

__all__ = ["Tracer", "trace", "trace_all", "render_text", "render_mermaid"]


class Tracer:
    def __init__(self, links: LinkSet, provenance: bool = True):
        self.links = links
        self.graph = LineageGraph(links)
        self.provenance = provenance
        self._reverse: dict[Node, list[tuple[Node, str, str]]] | None = None
        self._universe: list[LinkSet] = [links]

    # -- the universe for downstream traces ------------------------------------------------

    def add_consumers(self, links_dir: str | Path | None) -> None:
        """Load every instance in a folder as a possible consumer, for ``--direction down``."""
        if not links_dir:
            return
        cache = self.links.cache
        seen = {id(i) for ls in self._universe for i in ls.instances}
        for path in sorted(Path(links_dir).rglob("*.json")):
            try:
                inst = load_instance(path)
            except (OSError, ValueError):
                continue
            inst = cache.setdefault(location_key(str(path)), inst)
            if id(inst) in seen:
                continue
            seen.add(id(inst))
            self._universe.append(LinkSet(inst, links_dir=links_dir, fetch=self.links.fetch, cache=cache))
        self._reverse = None

    def _reverse_index(self) -> dict[Node, list[tuple[Node, str, str]]]:
        if self._reverse is None:
            rev: dict[Node, list[tuple[Node, str, str]]] = {}
            done: set[int] = set()
            for ls in self._universe:
                g = LineageGraph(ls)        # resolves references of every instance ls loaded
                for inst in ls.instances:
                    if id(inst) in done:
                        continue
                    done.add(id(inst))
                    for oid in inst.items:
                        node = Node(inst, oid)
                        for e in g.source_edges(node):
                            if e.target is not None:
                                rev.setdefault(e.target, []).append((node, "source", ""))
                        for e in g.value_edges(node):
                            rev.setdefault(e.target, []).append((node, "value", e.label))
            self._reverse = rev
        return self._reverse

    # -- node records ------------------------------------------------------------------

    def locate(self, ref: str) -> Node:
        res = self.links.resolve(self.links.subject, ref, "item")
        if not res.ok:
            raise ValueError(f"{ref} is not an item in {self.links.subject.describe()}"
                             + ("" if res.status == "missing" else f" ({res.status})"))
        return Node(res.instance, res.oid)

    def element_record(self, ref: str) -> dict | None:
        """For an element that is not an item (an item group, study event, method, code list):
        what it is, what it implements, and which activity generated it."""
        res = self.links.resolve(self.links.subject, ref, "any")
        if not res.ok:
            return None
        inst, el = res.instance, res.element
        d = el.data
        rec: dict[str, Any] = {"ref": self.links.qualified_name(inst, el.oid), "oid": el.oid,
                               "kind": el.kind, "name": el.name, **self._ident(inst)}
        if d.get("type"):
            rec["type"] = d["type"]
        if el.kind == "ItemGroup":
            rec["items"] = [i.get("OID") for i in as_list(d.get("items")) if isinstance(i, dict)]
            rec["slices"] = [g.get("OID") for g in as_list(d.get("slices")) if isinstance(g, dict)]
        if self.provenance:
            impl = self.implements(inst, d)
            if impl:
                rec["implements"] = impl
            gen = self.generated_by(inst, d)
            if gen:
                rec["generatedBy"] = gen
        return rec

    def _ident(self, inst: Instance) -> dict:
        return {"instance": inst.label, "fileOID": inst.file_oid, "version": inst.version}

    def node_record(self, node: Node) -> dict:
        inst, item = node.inst, node.inst.items[node.oid]
        d = item.data
        rec: dict[str, Any] = {
            "ref": self.links.qualified_name(inst, node.oid),
            "oid": node.oid,
            "name": item.name,
            **self._ident(inst),
        }
        label = d.get("label") or (d.get("description") if isinstance(d.get("description"), str) else None)
        if label:
            rec["label"] = str(label)
        rec["origin"] = [{k: o[k] for k in ("type", "source") if o.get(k)} for o in origins(item)]
        docs = [doc for o in origins(item) for doc in as_list(o.get("documents"))]
        if docs:
            rec["documents"] = docs
        if inst.is_value_level(node.oid):
            rec["where"] = self.graph.where_text(inst, item)
            rec["valueListOf"] = inst.vl_parent[node.oid]
        vls = inst.value_lists.get(node.oid)
        if vls:
            rec["valueLists"] = [vl.oid for vl in vls]
        mres = self.graph.method_of(node)
        if mres is not None:
            if mres.ok:
                m = mres.element.data
                rec["method"] = {"oid": mres.oid, "type": m.get("type"), "name": m.get("name"),
                                 "description": m.get("description") if isinstance(m.get("description"), str) else None,
                                 "expressions": [{"context": fe.get("context"), "expression": fe.get("expression")}
                                                 for fe in as_list(m.get("expressions")) if isinstance(fe, dict)]}
                rec["method"] = {k: v for k, v in rec["method"].items() if v not in (None, [])}
            else:
                rec["method"] = {"oid": d.get("method"), "unresolved": True}
        if self.provenance:
            impl = self.implements(inst, d)
            if impl:
                rec["implements"] = impl
            gen = self.generated_by(inst, d)
            if gen:
                rec["generatedBy"] = gen
        return rec

    def implements(self, inst: Instance, data: dict) -> list[dict]:
        out = []
        for ref in as_list(data.get("implements")):
            if not isinstance(ref, dict):
                continue
            entry = {k: ref[k] for k in ("uri", "label", "relation") if ref.get(k)}
            for kind, table in (("standard", inst.standards), ("input", inst.inputs)):
                oid = ref.get(kind)
                if oid:
                    target = table.get(oid)
                    entry[kind] = {"oid": oid, **({k: target.data.get(k) for k in ("name", "version", "type")
                                                   if target.data.get(k)} if target else {"undeclared": True})}
            out.append(entry)
        return out

    def generated_by(self, inst: Instance, data: dict) -> list[dict]:
        oids = [o for o in as_list(data.get("generatedBy")) if isinstance(o, str)]
        implicit = False
        if not oids and len(inst.activities) == 1:      # one activity: every element is its output
            oids, implicit = list(inst.activities), True
        out = []
        for oid in oids:
            act = inst.activities.get(oid)
            if act is None:
                out.append({"oid": oid, "undeclared": True})
                continue
            a = act.data
            rec = {"oid": oid, **{k: a.get(k) for k in ("tool", "toolVersion", "toolRevision", "startedAt",
                                                         "endedAt") if a.get(k)}}
            rec["used"] = [{"oid": u, **({k: inst.inputs[u].data.get(k) for k in ("name", "type", "version")
                                          if inst.inputs[u].data.get(k)} if u in inst.inputs else {"undeclared": True})}
                           for u in as_list(a.get("used")) if isinstance(u, str)]
            if a.get("aiAssistance"):
                rec["aiAssistance"] = a["aiAssistance"]
            if implicit:
                rec["implicit"] = True
            out.append(rec)
        return out

    # -- trees -------------------------------------------------------------------------

    def tree(self, node: Node, direction: str = "up", depth: int | None = None,
             _path: frozenset = frozenset(), _level: int = 0) -> dict:
        rec = self.node_record(node)
        if node in _path:
            rec["status"] = "cycle"
            return rec
        if direction == "up":
            edges = self.graph.source_edges(node) + self.graph.value_edges(node)
            children_spec = [(e.target, e.kind, e.label, e.ref) for e in edges]
        else:
            children_spec = [(n, kind, label, None) for n, kind, label in self._reverse_index().get(node, [])]
        if not children_spec:
            if direction == "up":
                rec["status"] = "start" if self.graph.starts_chain(node) else "incomplete"
            else:
                rec["status"] = "end"
            return rec
        if depth is not None and _level >= depth:
            rec["status"] = "collapsed"
            rec["collapsed"] = len(children_spec)
            return rec
        kids = []
        for target, kind, label, ref in children_spec:
            if target is None:
                kids.append({"ref": ref, "status": "unresolved", "via": kind})
                continue
            child = self.tree(target, direction, depth, _path | {node}, _level + 1)
            child["via"] = kind
            if direction == "up" and kind == "value" and label and "where" not in child:
                child["where"] = label
            kids.append(child)
        rec["children"] = kids
        return rec


def _summarize(tree: dict) -> dict:
    counts = {"start": 0, "incomplete": 0, "unresolved": 0, "cycle": 0, "collapsed": 0, "end": 0}
    starts: set[str] = set()

    def walk(n: dict) -> None:
        status = n.get("status")
        if status in counts:
            counts[status] += 1
        if status == "start":
            starts.add(f"{n.get('fileOID')}|{n.get('oid')}")
        for c in n.get("children", []):
            walk(c)
    walk(tree)
    problems = counts["incomplete"] + counts["unresolved"] + counts["cycle"]
    return {"complete": problems == 0 and counts["collapsed"] == 0, "startNodes": len(starts),
            "incomplete": counts["incomplete"], "unresolved": counts["unresolved"], "cycles": counts["cycle"],
            "collapsed": counts["collapsed"]}


def trace(instance: Instance | str | Path, oid: str, links_dir: str | Path | None = None,
          direction: str = "up", depth: int | None = None, provenance: bool = True,
          fetch: bool = True) -> dict:
    """The trace record for one item: ``{"subject", "direction", "root", "summary"}``."""
    inst = instance if isinstance(instance, Instance) else load_instance(instance)
    tracer = Tracer(LinkSet(inst, links_dir=links_dir, fetch=fetch), provenance=provenance)
    if tracer.links.resolve(inst, oid, "item").ok is False:
        element = tracer.element_record(oid)
        if element is not None:                 # not an item: no lineage, only provenance
            return {"subject": inst.describe(), "direction": direction, "root": element}
    if direction == "down":
        tracer.add_consumers(links_dir)
    root = tracer.tree(tracer.locate(oid), direction, depth)
    record = {"subject": inst.describe(), "direction": direction, "root": root}
    if direction == "up":
        record["summary"] = _summarize(root)
    return record


def trace_all(instance: Instance | str | Path, links_dir: str | Path | None = None,
              provenance: bool = False, fetch: bool = True) -> dict:
    """A trace for every item in the instance: Trace-XML's every-variable report."""
    inst = instance if isinstance(instance, Instance) else load_instance(instance)
    tracer = Tracer(LinkSet(inst, links_dir=links_dir, fetch=fetch), provenance=provenance)
    items = []
    for oid in inst.items:
        root = tracer.tree(Node(inst, oid))
        items.append({"oid": oid, "name": inst.items[oid].name, "summary": _summarize(root), "root": root})
    complete = sum(1 for i in items if i["summary"]["complete"])
    return {"subject": inst.describe(), "direction": "up", "items": items,
            "summary": {"items": len(items), "complete": complete, "incomplete": len(items) - complete}}


# -- rendering ----------------------------------------------------------------------------------

def _origin_text(rec: dict) -> str:
    return "; ".join(f"{o.get('type')}" + (f" ({o['source']})" if o.get("source") else "")
                     for o in rec.get("origin", [])) or "no origin"


_MARK = {"start": "● start", "incomplete": "✗ incomplete", "unresolved": "✗ unresolved",
         "cycle": "✗ cycle", "end": "■ end"}


def _line(rec: dict, parent_instance: str | None) -> str:
    if rec.get("status") == "unresolved":
        return f"{rec.get('ref')}  {_MARK['unresolved']}"
    parts = []
    if rec.get("via") == "value" and rec.get("where"):
        parts.append(f"when {rec['where']}")
    parts += [rec["ref"], rec.get("name", "")]
    if rec.get("instance") != parent_instance:
        parts.append(f"[{rec['instance']} {rec.get('version') or ''}]".replace(" ]", "]"))
    if rec.get("valueLists") and rec.get("children"):
        parts.append("via value list " + ", ".join(rec["valueLists"]))
    else:
        parts.append(_origin_text(rec))
    if rec.get("method") and parent_instance is not None:
        parts.append(f"method {rec['method'].get('oid')}")
    status = rec.get("status")
    if status == "collapsed":
        n = rec.get("collapsed")
        parts.append(f"({n} branch{'es' if n != 1 else ''}, collapsed)")
    elif status in _MARK:
        parts.append(_MARK[status])
    return "  ".join(p for p in parts if p)


def _provenance_lines(root: dict) -> list[str]:
    lines = []
    for k, ref in enumerate(root.get("implements", [])):
        target = ref.get("standard") or ref.get("input") or {}
        what = " ".join(str(x) for x in (target.get("name"), target.get("version")) if x)
        head = ref.get("label") or what or target.get("oid", "")
        via = f"  ({target.get('oid')})" if ref.get("label") and target.get("oid") else ""
        lines.append(f"  {'implements' if k == 0 else '':<12}{head}{via}")
        if ref.get("uri"):
            lines.append(f"  {'':<12}{ref['uri']}")
    for k, gen in enumerate(root.get("generatedBy", [])):
        tool = " ".join(str(x) for x in (gen.get("tool"), gen.get("toolVersion")) if x)
        rev = f" (rev {gen['toolRevision']})" if gen.get("toolRevision") else ""
        when = f", {str(gen.get('endedAt') or gen.get('startedAt'))[:10]}" if gen.get("endedAt") or gen.get("startedAt") else ""
        lines.append(f"  {'generated' if k == 0 else '':<12}{gen['oid']}  {tool}{rev}{when}")
        used = ", ".join(f"{u['oid']} ({u.get('version', '?')})" for u in gen.get("used", []))
        if used:
            lines.append(f"  {'':<12}used {used}")
    return lines


def render_text(record: dict) -> str:
    root = record["root"]
    if root.get("kind"):                         # an element other than an item
        kind = root["kind"] + (f" ({root['type']})" if root.get("type") else "")
        lines = [f"{root['ref']}  {root.get('name', '')}  {kind}  [{root['instance']} {root.get('version') or ''}]"
                 .replace(" ]", "]")]
        for key in ("slices", "items"):
            if root.get(key):
                lines.append(f"  {key:<12}{', '.join(root[key])}")
        return "\n".join(lines + _provenance_lines(root))
    lines = [_line(root, None)]
    if root.get("label"):
        lines[0] += f"  {root['label']}"
    lines.append(f"  {'origin':<12}{_origin_text(root)}")
    m = root.get("method")
    if m:
        desc = f'  "{m["description"]}"' if m.get("description") else ""
        lines.append(f"  {'method':<12}{m.get('oid')}  {m.get('type') or ''}{desc}".rstrip())
        for fe in m.get("expressions", []):
            ctx = f"[{fe['context']}]  " if fe.get("context") else ""
            lines.append(f"  {'':<12}expression  {ctx}{fe.get('expression') or ''}")
    for doc in root.get("documents", []):
        lines.append(f"  {'document':<12}{json.dumps(doc)}")

    def walk(node: dict, prefix: str, parent_instance: str) -> None:
        kids = node.get("children", [])
        for i, kid in enumerate(kids):
            last = i == len(kids) - 1
            lines.append(f"  {prefix}{'└─' if last else '├─'} {_line(kid, parent_instance)}")
            walk(kid, prefix + ("    " if last else "│   "), kid.get("instance", parent_instance))
    walk(root, "", root.get("instance"))

    lines += _provenance_lines(root)
    s = record.get("summary")
    if s:
        if s["complete"]:
            lines.append(f"  {'chain':<12}complete: {s['startNodes']} start node(s)")
        else:
            problems = [f"{s[k]} {label}" for k, label in (("incomplete", "incomplete end(s)"),
                        ("unresolved", "unresolved reference(s)"), ("cycles", "cycle(s)"),
                        ("collapsed", "collapsed branch(es)")) if s[k]]
            lines.append(f"  {'chain':<12}not complete: {', '.join(problems)}; {s['startNodes']} start node(s)")
    return "\n".join(lines)


def render_all_text(record: dict) -> str:
    lines = []
    for item in record["items"]:
        s = item["summary"]
        state = "complete" if s["complete"] else "NOT COMPLETE"
        lines.append(f"{item['oid']:40} {item['name']:10} {state:13} {s['startNodes']} start node(s)")
    t = record["summary"]
    lines.append(f"{record['subject']}: {t['complete']} of {t['items']} item chains complete")
    return "\n".join(lines)


def render_mermaid(record: dict) -> str:
    lines = ["flowchart RL" if record.get("direction") == "up" else "flowchart LR"]
    ids: dict[str, str] = {}
    edges: list[str] = []
    classes: dict[str, list[str]] = {}

    def node_id(rec: dict) -> str:
        key = f"{rec.get('fileOID')}|{rec.get('ref')}|{rec.get('oid')}"
        if key not in ids:
            ids[key] = f"n{len(ids)}"
            text = f"{rec.get('ref')}<br/>{_origin_text(rec)}" if rec.get("status") != "unresolved" \
                else f"{rec.get('ref')}<br/>unresolved"
            if rec.get("instance") and rec.get("status") != "unresolved":
                text += f"<br/><i>{rec['instance']} {rec.get('version') or ''}</i>"
            lines.append(f'  {ids[key]}["{text.replace(chr(34), "#quot;")}"]')
            if rec.get("status") in ("start", "incomplete", "unresolved", "cycle"):
                classes.setdefault(rec["status"], []).append(ids[key])
        return ids[key]

    def walk(rec: dict) -> None:
        me = node_id(rec)
        for kid in rec.get("children", []):
            other = node_id(kid)
            label = kid.get("where") if kid.get("via") == "value" else None
            arrow = f' -- "{label.replace(chr(34), "#quot;")}" --> ' if label else " --> "
            edges.append(f"  {me}{arrow}{other}")
            walk(kid)
    walk(record["root"])
    lines += edges
    styles = {"start": "fill:#e6f4ea,stroke:#1e8e3e", "incomplete": "fill:#fce8e6,stroke:#d93025",
              "unresolved": "fill:#fce8e6,stroke:#d93025,stroke-dasharray:4", "cycle": "fill:#fef7e0,stroke:#f9ab00"}
    for status, members in classes.items():
        lines.append(f"  classDef {status} {styles[status]}")
        lines.append(f"  class {','.join(members)} {status}")
    return "\n".join(lines)
