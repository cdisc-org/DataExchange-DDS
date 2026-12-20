"""Lineage rules LN-01 to LN-13."""

from __future__ import annotations

import re

from ..graph import Edge, Node, origin_types, origins
from ..instance import START_ORIGINS, as_list
from . import Context

__all__ = ["check"]


def check(ctx: Context) -> None:
    _origin_structure(ctx)        # LN-01, LN-02, LN-08, LN-09
    _resolution(ctx)              # LN-03, LN-04
    cyclic = _cycles(ctx)         # LN-06
    _chains(ctx, cyclic)          # LN-05
    _method_consistency(ctx)      # LN-07
    _ambiguous_collected(ctx)     # LN-10
    _crf_agreement(ctx)           # LN-11
    _analyses(ctx)                # LN-12
    _displays(ctx)                # LN-13


# -- LN-01, LN-02, LN-08, LN-09 ------------------------------------------------------

def _sources(origin: dict) -> list[dict]:
    return [si for si in as_list(origin.get("sourceItems"))
            if isinstance(si, dict) and isinstance(si.get("item"), str) and si.get("item")]


def _origin_structure(ctx: Context) -> None:
    subject = ctx.subject
    for item in subject.items.values():
        types = origin_types(item)
        method_ref = item.data.get("method")
        if "Derived" in types:
            method = ctx.links.resolve(subject, method_ref, "method") if isinstance(method_ref, str) \
                and method_ref else None
            if method is None:
                ctx.origin_defects.add(item.oid)
                ctx.add("LN-01", subject, item.path,
                        f"{item.oid} has a Derived origin but no method",
                        "add a method whose parameters read the item's source items", item.oid)
            elif not method.ok and method.status == "missing":
                ctx.origin_defects.add(item.oid)
                ctx.add("LN-01", subject, item.path + ("method",),
                        f"{item.oid} has a Derived origin, and its method {method_ref} does not resolve",
                        "declare the method, or correct the reference", item.oid)
        for i, origin in enumerate(origins(item)):
            kind = origin.get("type")
            sources = _sources(origin)
            opath = item.path + ("origin", i)
            if kind == "Derived" and not sources:
                ctx.origin_defects.add(item.oid)
                ctx.add("LN-02", subject, opath,
                        f"{item.oid} has a Derived origin that names no source items",
                        "list every item the derivation reads in origin.sourceItems", item.oid)
            elif kind == "Predecessor" and len(sources) != 1:
                ctx.origin_defects.add(item.oid)
                ctx.add("LN-02", subject, opath,
                        f"{item.oid} has a Predecessor origin with {len(sources)} source items; "
                        "a Predecessor copies exactly one",
                        "name the one item the value is copied from" if not sources
                        else "use a Derived origin with a method when the value combines several items",
                        item.oid)
            elif kind == "Other":
                cites = as_list(origin.get("documents")) or any(as_list(si.get("document")) for si in sources)
                if not cites:
                    ctx.add("LN-08", subject, opath,
                            f"{item.oid} has an Other origin that cites no document; an Other origin "
                            "never completes a chain, so a reviewer needs the document that explains it",
                            "add origin.documents, or use an origin type that states the lineage", item.oid)
        if "Predecessor" in types and isinstance(method_ref, str) and method_ref:
            ctx.add("LN-09", subject, item.path + ("method",),
                    f"{item.oid} has a Predecessor origin and a method; a Predecessor is a copy",
                    "remove the method, or make the origin Derived", item.oid)


# -- LN-03, LN-04 ------------------------------------------------------------------

def _unresolved_message(ctx: Context, res, what: str) -> str:
    target = res.instance
    where = "this instance" if target is ctx.subject else f"linked instance {target.describe()}"
    other = target.lookup(res.oid) if target is not None else None
    if other is not None:
        return f"{what} {res.ref} resolves to a {other.kind}, not an item, in {where}"
    return f"{what} {res.ref} does not exist in {where}"


def _resolution(ctx: Context) -> None:
    subject = ctx.subject
    for node in ctx.graph.subject_nodes():
        for edge in ctx.graph.source_edges(node):
            if edge.resolution.status == "missing":
                ctx.add("LN-03", subject, edge.path,
                        _unresolved_message(ctx, edge.resolution, f"source item of {node.oid},"),
                        "correct the OID, or add the item to the instance it should come from", node.oid)
    for table in (subject.methods, subject.analyses):
        for method in table.values():
            for param, ref, res, path in ctx.graph.method_reads(subject, method):
                if res.status == "missing":
                    ctx.add("LN-04", subject, path,
                            _unresolved_message(ctx, res, f"parameter {param.get('name') or param.get('OID')} "
                                                          f"of {method.oid} reads"),
                            "correct the OID, or remove the item from the parameter", method.oid)


# -- LN-06 -------------------------------------------------------------------------

def _cycles(ctx: Context) -> set[Node]:
    """Tarjan's algorithm over the subject's items; edges: source, value, reads."""
    g = ctx.graph
    subject = ctx.subject
    index: dict[Node, int] = {}
    low: dict[Node, int] = {}
    on_stack: set[Node] = set()
    stack: list[Node] = []
    counter = [0]
    cyclic: set[Node] = set()
    components: list[list[Node]] = []

    def neighbours(node: Node) -> list[Node]:
        return [e.target for e in g.upstream(node, reads=True)
                if e.target is not None and e.target.inst is subject]

    for start in g.subject_nodes():
        if start in index:
            continue
        work = [(start, iter(neighbours(start)))]
        index[start] = low[start] = counter[0]
        counter[0] += 1
        stack.append(start)
        on_stack.add(start)
        while work:
            node, it = work[-1]
            advanced = False
            for nxt in it:
                if nxt not in index:
                    index[nxt] = low[nxt] = counter[0]
                    counter[0] += 1
                    stack.append(nxt)
                    on_stack.add(nxt)
                    work.append((nxt, iter(neighbours(nxt))))
                    advanced = True
                    break
                if nxt in on_stack:
                    low[node] = min(low[node], index[nxt])
            if advanced:
                continue
            work.pop()
            if work:
                parent = work[-1][0]
                low[parent] = min(low[parent], low[node])
            if low[node] == index[node]:
                comp = []
                while True:
                    top = stack.pop()
                    on_stack.discard(top)
                    comp.append(top)
                    if top == node:
                        break
                self_loop = len(comp) == 1 and comp[0] in neighbours(comp[0])
                if len(comp) > 1 or self_loop:
                    components.append(comp)
    for comp in components:
        cyclic.update(comp)
        oids = sorted(n.oid for n in comp)
        first = subject.items[oids[0]]
        ctx.add("LN-06", subject, first.path,
                f"lineage cycle among {', '.join(oids)}: each is built, directly or through others, "
                "from itself",
                "break the cycle: one of these items must come from upstream data, not from the others",
                first.oid)
    return cyclic


# -- LN-05 -------------------------------------------------------------------------

def _chains(ctx: Context, cyclic: set[Node]) -> None:
    """LN-05, one finding per chain end that does not start a chain.

    An end in the subject is reported on the item itself. An end in a linked instance is
    reported once, on the first subject reference whose chain reaches it, naming every subject
    item that depends on it. Unresolved references (LN-03, LK-01, LK-02), cycles (LN-06) and
    items whose own origin is defective (LN-01, LN-02) are not reported again here.
    """
    g = ctx.graph
    subject = ctx.subject
    cache: dict[Node, frozenset] = {}
    referenced = {e.target for n in g.subject_nodes() for e in g.upstream(n)
                  if e.target is not None and e.target.inst is subject}

    def suppressed(node: Node) -> bool:
        return node.inst is subject and node.oid in ctx.origin_defects

    def is_bad_end(node: Node, edges: list[Edge]) -> bool:
        return not edges and not g.starts_chain(node) and not suppressed(node)

    def bad_ends(node: Node, path: frozenset) -> frozenset:
        if node in path or node in cyclic:
            return frozenset()                       # cycles are LN-06
        if node in cache:
            return cache[node]
        if g.item(node) is None:
            return frozenset()
        edges = g.upstream(node)
        if is_bad_end(node, edges):
            result = frozenset({node})
        else:
            acc: set[Node] = set()
            for e in edges:                          # unresolved references are reported elsewhere
                if e.target is not None:
                    acc |= bad_ends(e.target, path | {node})
            result = frozenset(acc)
        cache[node] = result
        return result

    linked_ends: dict[Node, list[tuple[Node, Edge]]] = {}
    for node in g.subject_nodes():
        if node in cyclic:
            continue
        item = g.item(node)
        edges = g.upstream(node)
        if is_bad_end(node, edges) and (origins(item) or node in referenced):
            types = origin_types(item)
            why = f"its origin type is {', '.join(types)}" if types else "it has no origin"
            ctx.add("LN-05", subject, item.path,
                    f"a chain ends at {node.oid}, which names no source items, but {why}; a chain "
                    f"must end at an origin of type {_START_TEXT}",
                    "name the item's source items, or give it the origin type that starts its chain",
                    node.oid)
        for edge in g.source_edges(node):
            if edge.target is None or edge.target.inst is subject:
                continue
            for end in bad_ends(edge.target, frozenset()):
                linked_ends.setdefault(end, []).append((node, edge))
    for end in sorted(linked_ends, key=lambda n: (n.inst.label, n.oid)):
        users = linked_ends[end]
        first_node, first_edge = users[0]
        consumers = sorted({n.oid for n, _ in users})
        ctx.add("LN-05", subject, first_edge.path,
                f"the chain from {', '.join(consumers)} does not end at a chain-starting origin: it ends "
                f"at {_describe_end(ctx, end)}",
                "fix the lineage in the linked instance, or point the source items at the right upstream "
                "item", first_node.oid)


_START_TEXT = ", ".join(sorted(START_ORIGINS)[:-1]) + " or " + sorted(START_ORIGINS)[-1]


def _describe_end(ctx: Context, node: Node) -> str:
    item = ctx.graph.item(node)
    types = origin_types(item) if item else []
    origin = f"origin {', '.join(types)}" if types else "no origin"
    return f"{ctx.links.qualified_name(node.inst, node.oid)} [{node.inst.describe()}] ({origin}, no source items)"


# -- LN-07 -------------------------------------------------------------------------

def _method_consistency(ctx: Context) -> None:
    g = ctx.graph
    subject = ctx.subject
    for node in g.subject_nodes():
        item = g.item(node)
        if "Derived" not in origin_types(item):
            continue
        mres = g.method_of(node)
        if mres is None or not mres.ok:
            continue                                  # LN-01
        src_edges = [e for e in g.source_edges(node)]
        reads = g.method_reads(mres.instance, mres.element)
        if not src_edges or any(e.target is None for e in src_edges) or any(not r.ok for _, _, r, _ in reads):
            continue                                  # LN-02, LN-03, LN-04
        params = list(g.parameters(mres.element))
        names = {str(p.get("name")) for p, _ in params if p.get("name")}
        sources = {e.target for e in src_edges}
        direct = {Node(r.instance, r.oid) for _, _, r, _ in reads}
        bound = {e.target for e in src_edges if e.label and e.label in names}
        unknown = sorted({e.label for e in src_edges if e.label and e.label not in names})
        not_sources = direct - sources
        unread = sources - direct - bound
        problems = []
        if not_sources:
            problems.append("its method reads " + ", ".join(_q(ctx, n) for n in sorted(not_sources, key=lambda n: n.oid))
                            + ", which the origin does not name as source items, so the declared lineage is incomplete")
        if unread:
            problems.append("no parameter of its method reads source items "
                            + ", ".join(_q(ctx, n) for n in sorted(unread, key=lambda n: n.oid))
                            + ", so the method is under-specified or the source is wrong")
        if unknown:
            problems.append("source items name parameters " + ", ".join(unknown)
                            + f" that method {mres.oid} does not declare")
        if problems:
            ctx.add("LN-07", subject, item.path,
                    f"{node.oid} (method {mres.oid}): " + "; ".join(problems),
                    "make the method's parameter items and the origin's source items the same set", node.oid)


def _q(ctx: Context, node: Node) -> str:
    return ctx.links.qualified_name(node.inst, node.oid)


# -- LN-10 -------------------------------------------------------------------------

def _ambiguous_collected(ctx: Context) -> None:
    subject = ctx.subject
    for item in subject.items.values():
        if subject.is_value_level(item.oid) or subject.value_lists.get(item.oid):
            continue
        for i, origin in enumerate(origins(item)):
            if origin.get("type") == "Collected" and len(_sources(origin)) > 1:
                names = ", ".join(si["item"] for si in _sources(origin))
                ctx.add("LN-10", subject, item.path + ("origin", i),
                        f"{item.oid} is collected from {len(_sources(origin))} sources ({names}) and has no "
                        "value list saying which source applies when",
                        "add value-level items, each with a where clause and its own source item", item.oid)


# -- LN-11 -------------------------------------------------------------------------

_WHEN = re.compile(r"\s+(?:when|where|if)\s+", re.IGNORECASE)
_COND = re.compile(r"\b([A-Z][A-Z0-9]{1,7})\s*(?:=|\bEQ\b)\s*\"?([^\"\s;,)]+)\"?", re.IGNORECASE)


def _annotation_conditions(annotation: str) -> set[tuple[str, str]]:
    parts = _WHEN.split(annotation or "", maxsplit=1)
    if len(parts) < 2:
        return set()
    return {(v.upper(), val) for v, val in _COND.findall(parts[1])}


def _crf_agreement(ctx: Context) -> None:
    """LN-11: a CRF item's crfSdtmTarget (a rendering aid) agrees with the SDTM side's source
    items (authoritative), in both directions.

    In one instance holding both stages, items are compared by OID, a value-level item standing
    for its parent variable. Across a link, variables are compared by name, restricted to the
    datasets the subject defines, and a value-level item's where clause must agree with the
    condition the annotation states (``VSORRES when VSTESTCD = SYSBP``). A variable the annotation
    only uses in its condition (VSTESTCD there) may be targeted and may name the field as a source,
    but neither is required. A comparison that an unresolved source item makes indeterminate is
    skipped: that source is reported by LN-03.
    """
    g = ctx.graph
    subject = ctx.subject
    back: dict[Node, list[Node]] = {}          # CRF item -> SDTM items naming it as a source
    pending: set[Node] = set()                 # SDTM items with an unresolved source item
    for node in g.subject_nodes():
        item = g.item(node)
        if subject.is_crf_group(item.group):
            continue
        for edge in g.source_edges(node):
            if edge.target is None:
                pending.add(node)
            else:
                back.setdefault(edge.target, []).append(node)

    def variable(node: Node) -> Node:
        parent = node.inst.vl_parent.get(node.oid)
        return Node(node.inst, parent) if parent else node

    def touches_pending(nodes: set[Node]) -> bool:
        for n in nodes:
            if n in pending or any(Node(subject, vl.oid) in pending
                                   for vl in subject.value_level_items(n.oid)):
                return True
        return False

    variables_by_name: dict[str, set[Node]] = {}
    datasets: set[str] = set()
    for node in g.subject_nodes():
        item = g.item(node)
        if subject.is_crf_group(item.group) or subject.is_value_level(node.oid):
            continue
        variables_by_name.setdefault(item.name, set()).add(node)
        top = subject.top_group(item)
        if top is not None:
            datasets.update(str(top.data.get(k)) for k in ("name", "domain") if top.data.get(k))

    for inst in ctx.links.instances:
        shared = inst is subject
        for crf in inst.crf_items():
            cnode = Node(inst, crf.oid)
            target = crf.data.get("crfSdtmTarget")
            target = target if isinstance(target, dict) else {}
            if not target:
                continue                       # the target is optional: nothing to disagree with
            backward = back.get(cnode, [])
            tpath = crf.path + ("crfSdtmTarget",)
            annotation = str(target.get("annotation") or "")
            not_submitted = target.get("mapping") == "not_submitted" or "NOT SUBMITTED" in annotation.upper()
            links = [l for l in as_list(target.get("links")) if isinstance(l, dict)]
            named = {str(l["variable"]) for l in links
                     if l.get("variable") and (not l.get("dataset") or str(l["dataset"]) in datasets)}
            named |= {str(v) for v in as_list(target.get("variables"))
                      if v and str(v) in variables_by_name}
            oids = {o for o in as_list(target.get("items")) if isinstance(o, str)}
            oids |= {l["item"] for l in links if isinstance(l.get("item"), str)}
            # Variables the annotation only uses as a condition ("VSORRES when VSTESTCD = SYSBP")
            # may be listed, and may name the field as a source, but neither is required.
            wanted = _annotation_conditions(annotation)
            conditions = {v for v, _ in wanted}
            missing_back: list[str] = []
            missing_fwd: list[str] = []
            bvars = {variable(n) for n in backward}
            if not_submitted:
                missing_fwd = sorted(n.oid for n in bvars)
                if missing_fwd:
                    missing_fwd = [f"{o} (the target says not submitted)" for o in missing_fwd]
            elif shared and oids:
                fvars = {variable(Node(subject, o)) for o in oids if o in subject.items}
                if touches_pending(fvars):
                    continue
                required = {n for n in fvars if g.item(n).name not in conditions}
                missing_back = [f"{o} (not in this instance)" for o in sorted(oids - set(subject.items))]
                missing_back += sorted(n.oid for n in required - bvars)
                missing_back += sorted(o for o in oids if subject.is_value_level(o)
                                       and Node(subject, o) not in set(backward))
                missing_fwd = sorted(n.oid for n in bvars - fvars if g.item(n).name not in conditions)
            else:
                candidates = set().union(*(variables_by_name.get(n, set()) for n in named)) if named else set()
                if touches_pending(candidates):
                    continue
                bnames = {g.item(n).name for n in bvars if g.item(n)}
                missing_back = sorted((named - conditions) - bnames)
                missing_fwd = sorted(n.oid for n in bvars
                                     if g.item(n) and g.item(n).name not in named | conditions)
                for n in backward if wanted else []:
                    if subject.is_value_level(n.oid):
                        have = g.where_conditions(subject, g.item(n))
                        tested = {v for v, _ in have}
                        if any(v in tested and (v, val) not in have for v, val in wanted):
                            missing_fwd.append(f"{n.oid} (its where clause does not match '{annotation}')")
            name = ctx.links.qualified_name(inst, crf.oid)
            problems = []
            if missing_back:
                problems.append("its crfSdtmTarget names " + ", ".join(missing_back)
                                + f", but no SDTM item names {name} as a source item")
            if missing_fwd:
                problems.append(f"SDTM items {', '.join(missing_fwd)} name {name} as a source item, "
                                "but its crfSdtmTarget does not target them")
            if problems:
                ctx.add("LN-11", inst, tpath, f"{name}: " + "; ".join(problems),
                        "make the CRF item's crfSdtmTarget and the SDTM items' source items agree; the "
                        "source items are authoritative", crf.oid)


# -- LN-12, LN-13 ------------------------------------------------------------------

def _analyses(ctx: Context) -> None:
    subject = ctx.subject
    g = ctx.graph
    for analysis in subject.analyses.values():
        groups = []
        for k, ref in enumerate(as_list(analysis.data.get("inputData"))):
            if not isinstance(ref, str):
                continue
            res = ctx.links.resolve(subject, ref, "group")
            if res.ok:
                groups.append(res)
            elif res.status == "missing":
                ctx.add("LN-12", subject, analysis.path + ("inputData", k),
                        f"analysis {analysis.oid} input {ref} does not resolve to an item group",
                        "correct the reference to name a dataset (item group), not a variable", analysis.oid)
        allowed = {(id(r.instance), r.oid) for r in groups}
        for param, ref, res, path in g.method_reads(subject, analysis):
            if not res.ok:
                continue
            top = res.instance.top_group(res.element)
            if top is None or (id(res.instance), top.oid) not in allowed:
                ctx.add("LN-12", subject, path,
                        f"analysis {analysis.oid} reads {ref}, which belongs to "
                        f"{top.oid if top else 'no item group'}, not to one of its inputData groups",
                        "add the variable's dataset to inputData", analysis.oid)


def _displays(ctx: Context) -> None:
    subject = ctx.subject
    for display in subject.displays.values():
        ref = display.data.get("analysis")
        if not isinstance(ref, str) or not ref:
            ctx.add("LN-13", subject, display.path,
                    f"display {display.oid} does not reference the analysis it shows",
                    "set analysis to the OID of the Analysis the display renders", display.oid)
            continue
        res = ctx.links.resolve(subject, ref, "analysis")
        if res.status == "missing":
            ctx.add("LN-13", subject, display.path + ("analysis",),
                    f"display {display.oid} references {ref}, which is not an Analysis",
                    "correct the reference", display.oid)
