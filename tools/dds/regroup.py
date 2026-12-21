"""Regrouping: ``dds split`` and ``dds merge``.

An unprefixed OID is local and a prefixed one (``crf:IT.CRF.X``) points into a linked instance,
so moving content between instances is mechanical (DDS Traceability specification, grouping and
regrouping):

- **split** moves a set of item groups, with the methods, code lists, where clauses and
  conditions only they use, into a new upstream instance. It declares that instance as a
  linked instance of what remains, pinned by version and checksum, and prefixes the references
  that now cross the boundary. Definitions both sides use are copied into each. Forward
  references the upstream would make to the downstream (``crfSdtmTarget.items``) are dropped:
  an upstream instance never points downstream.
- **merge** inlines linked instances into the instance that links them: it concatenates their
  content, strips the prefixes, keeps one copy of identical shared definitions, and reports
  every OID that names different content on the two sides.
"""

from __future__ import annotations

import copy
from typing import Any

from .canonical import checksum
from .instance import CRF_GROUP_TYPES, as_list
from .links import LinkSet
from .profiles import STAGE_BY_ID_PREFIX, STAGE_ROOT_SLOTS, group_references, standards_used

__all__ = ["split", "merge", "RegroupError"]

# Keys whose string values may reference an item or item group.
ITEM_REF_KEYS = ("item", "items", "unitsItem", "wasDerivedFrom", "keySequence", "inputData", "itemGroups")
# Keys whose string values may reference anything that merge un-prefixes.
ALL_REF_KEYS = ITEM_REF_KEYS + ("method", "analysisMethod", "analysis", "applicableWhen", "codeList",
                                "conditions", "collectionExceptionCondition")
# Root lists whose elements are identified by OID: merged by OID.
OID_LISTS = ("itemGroups", "items", "codeLists", "whereClauses", "conditions", "methods", "analyses",
             "displays", "studyEvents", "standards", "inputs", "generation", "linkedInstances",
             "dictionaries", "dataProducts", "resources", "concepts", "codings", "relationships")


class RegroupError(ValueError):
    pass


def _claim_stage(claim: str) -> str | None:
    for prefix, stage in STAGE_BY_ID_PREFIX:
        if claim == prefix or claim.startswith(prefix + "/"):
            return stage
    return None


def _group_oids(groups: list) -> tuple[set[str], set[str]]:
    """(item group OIDs, item OIDs) in groups and their slices."""
    gids: set[str] = set()
    iids: set[str] = set()

    def walk(g: Any) -> None:
        if not isinstance(g, dict):
            return
        if isinstance(g.get("OID"), str):
            gids.add(g["OID"])
        for it in as_list(g.get("items")):
            if isinstance(it, dict) and isinstance(it.get("OID"), str):
                iids.add(it["OID"])
        for s in as_list(g.get("slices")):
            walk(s)
    for g in groups:
        walk(g)
    return gids, iids


def _rewrite_refs(node: Any, keys: tuple, fn) -> None:
    """Apply ``fn`` to every string that is the value, or a list element, of one of ``keys``."""
    if isinstance(node, dict):
        for k, v in node.items():
            if k in keys:
                if isinstance(v, str):
                    node[k] = fn(v)
                elif isinstance(v, list):
                    node[k] = [fn(x) if isinstance(x, str) else x for x in v]
            _rewrite_refs(node[k], keys, fn)
    elif isinstance(node, list):
        for v in node:
            _rewrite_refs(v, keys, fn)


def _prune_links(doc: dict) -> None:
    """Drop linked-instance declarations nothing in the document references."""
    links = as_list(doc.get("linkedInstances"))
    if not links:
        return
    used: set[str] = set()

    def collect(node: Any) -> None:
        if isinstance(node, dict):
            for k, v in node.items():
                if k == "linkedInstances":
                    continue
                if k in ALL_REF_KEYS:
                    for x in as_list(v):
                        if isinstance(x, str) and ":" in x and not x.startswith(("http:", "https:", "file:")):
                            used.add(x.split(":", 1)[0])
                collect(v)
        elif isinstance(node, list):
            for v in node:
                collect(v)
    collect(doc)
    kept = [l for l in links if isinstance(l, dict) and l.get("OID") in used]
    if kept:
        doc["linkedInstances"] = kept
    else:
        doc.pop("linkedInstances", None)


def split(doc: dict, prefix: str, groups: set[str] | None = None, stage: str | None = None,
          file_oid: str | None = None, version: str | None = None, href: str | None = None,
          oid: str | None = None) -> tuple[dict, dict]:
    """Split ``doc`` into (upstream, downstream). The upstream holds the item groups named in
    ``groups``, or every group of ``stage`` (``crf``: Form, Section and Concept groups)."""
    if ":" in prefix or not prefix:
        raise RegroupError(f"the prefix must be a non-empty name without ':', not {prefix!r}")
    if any(isinstance(l, dict) and l.get("OID") == prefix for l in as_list(doc.get("linkedInstances"))):
        raise RegroupError(f"the instance already declares a linked instance '{prefix}'")
    all_groups = [g for g in as_list(doc.get("itemGroups")) if isinstance(g, dict)]
    if groups:
        moved = [g for g in all_groups if g.get("OID") in groups]
        missing = groups - {g.get("OID") for g in moved}
        if missing:
            raise RegroupError(f"no top-level item group {', '.join(sorted(missing))} in the instance")
    elif stage:
        def in_crf(g):
            return g.get("type") in CRF_GROUP_TYPES
        moved = [g for g in all_groups if in_crf(g) == (stage == "crf")]
    else:
        raise RegroupError("name the item groups to split out, or a stage")
    if not moved:
        raise RegroupError("nothing to split: no item group matches")
    kept = [g for g in all_groups if g not in moved]
    moved_stage = "crf" if all(g.get("type") in CRF_GROUP_TYPES for g in moved) else \
        ("define" if not any(g.get("type") in CRF_GROUP_TYPES for g in moved) else None)
    kept_stage = {"crf": "define", "define": "crf"}.get(moved_stage or "")

    moved_groups, moved_items = _group_oids(moved)
    analyses_move = STAGE_ROOT_SLOTS["analyses"] == moved_stage     # analyses go with Define-XML
    used_up = group_references(moved, doc, analyses=analyses_move)
    used_down = group_references(kept, doc, analyses=not analyses_move)

    up: dict[str, Any] = {}
    down: dict[str, Any] = {}
    for key, value in doc.items():
        if key == "itemGroups":
            up[key], down[key] = copy.deepcopy(moved), copy.deepcopy(kept)
        elif key in used_up:                       # codeLists, whereClauses, conditions, methods
            values = [v for v in as_list(value) if isinstance(v, dict)]
            ups = [v for v in values if v.get("OID") in used_up[key]]
            downs = [v for v in values if v.get("OID") in used_down[key] or v.get("OID") not in used_up[key]]
            if ups:
                up[key] = copy.deepcopy(ups)
            if downs:
                down[key] = copy.deepcopy(downs)
        elif key in STAGE_ROOT_SLOTS and moved_stage:
            (up if STAGE_ROOT_SLOTS[key] == moved_stage else down)[key] = copy.deepcopy(value)
        elif key == "profile":
            claims = [value] if isinstance(value, str) else list(value or [])
            up_claims = [c for c in claims if _claim_stage(c) in (moved_stage, None)]
            down_claims = [c for c in claims if _claim_stage(c) in (kept_stage, None) or moved_stage is None]
            if up_claims:
                up[key] = up_claims
            if down_claims:
                down[key] = down_claims
        else:                                      # header, standards, inputs, generation, links
            up[key], down[key] = copy.deepcopy(value), copy.deepcopy(value)

    up["OID"] = oid or f"{doc.get('OID', 'MDV')}.{prefix.upper()}"
    up["fileOID"] = file_oid or f"{doc.get('fileOID', 'ODM')}.{prefix.upper()}"
    if version:
        up["version"] = version
    if href:
        up["href"] = href

    # The upstream never points downstream: drop forward references to items it no longer holds.
    up_items = moved_items
    for target in _crf_targets(up):
        if isinstance(target.get("items"), list):
            kept_refs = [o for o in target["items"] if o in up_items]
            if kept_refs:
                target["items"] = kept_refs
            else:
                del target["items"]
        for link in as_list(target.get("links")):
            if isinstance(link, dict) and link.get("item") is not None and link.get("item") not in up_items:
                del link["item"]

    # Each side declares the standards its content references (and any nothing references).
    for side in (up, down):
        if "standards" in side:
            keep = standards_used(side, doc)
            side["standards"] = [s for s in side["standards"] if not isinstance(s, dict) or s.get("OID") in keep]
            if not side["standards"]:
                del side["standards"]

    # The downstream's references to what moved now cross the boundary.
    crossing = moved_groups | moved_items
    _rewrite_refs(down, ITEM_REF_KEYS, lambda r: f"{prefix}:{r}" if r in crossing else r)
    _prune_links(up)
    _prune_links(down)
    declaration = {"OID": prefix, "fileOID": up["fileOID"], "version": str(up.get("version", "")),
                   "href": href or "", "checksum": checksum(up)}
    if up.get("profile"):
        declaration["profile"] = list(up["profile"])
    if not declaration["href"]:
        del declaration["href"]
    down["linkedInstances"] = [declaration] + as_list(down.get("linkedInstances"))
    return up, down


def _crf_targets(doc: dict):
    def walk(node: Any):
        if isinstance(node, dict):
            t = node.get("crfSdtmTarget")
            if isinstance(t, dict):
                yield t
            for v in node.values():
                yield from walk(v)
        elif isinstance(node, list):
            for v in node:
                yield from walk(v)
    yield from walk(doc)


def merge(links: LinkSet, prefixes: list[str] | None = None) -> dict:
    """Inline the linked instances named by ``prefixes`` (default: every one the subject declares
    that resolves) into a copy of the subject, and return it."""
    subject = links.subject
    out = copy.deepcopy(subject.data)
    chosen = list(prefixes) if prefixes else [p for p in subject.links if links.linked(subject, p)]
    errors: list[str] = []
    for prefix in chosen:
        link = links.linked(subject, prefix)
        if link is None:
            raise RegroupError(f"the instance declares no linked instance '{prefix}'")
        if link.target is None:
            raise RegroupError(f"linked instance '{prefix}' does not resolve")
        up = link.target.data
        _rewrite_refs(out, ALL_REF_KEYS, lambda r, p=prefix: r[len(p) + 1:] if r.startswith(p + ":") else r)
        out["linkedInstances"] = [l for l in as_list(out.get("linkedInstances"))
                                  if not (isinstance(l, dict) and l.get("OID") == prefix)]
        for key, value in up.items():
            if key == "profile":
                claims = [value] if isinstance(value, str) else list(value or [])
                mine = out.get("profile") or []
                mine = [mine] if isinstance(mine, str) else list(mine)
                out["profile"] = [c for c in claims if c not in mine] + mine    # upstream stage first
            elif key in OID_LISTS:
                out[key] = _merge_lists(out.get(key), value, key, prefix, errors,
                                        upstream_first=key == "itemGroups")
            elif key not in out and isinstance(value, (list, dict)):
                out[key] = copy.deepcopy(value)    # content only: the header is the subject's
        if not out.get("linkedInstances"):
            out.pop("linkedInstances", None)
    if errors:
        raise RegroupError("OIDs name different content in the instances being merged:\n  "
                           + "\n  ".join(errors))
    return out


def _merge_lists(mine: Any, theirs: Any, key: str, prefix: str, errors: list[str],
                 upstream_first: bool = False) -> list:
    mine_l = [copy.deepcopy(v) for v in as_list(mine)]
    by_oid = {v.get("OID"): v for v in mine_l if isinstance(v, dict) and v.get("OID")}
    added = []
    for v in as_list(theirs):
        oid = v.get("OID") if isinstance(v, dict) else None
        if oid in by_oid:
            if by_oid[oid] != v:
                errors.append(f"{key}: {oid} differs between the instance and linked instance '{prefix}'")
            continue
        added.append(copy.deepcopy(v))
        if oid:
            by_oid[oid] = v
    return added + mine_l if upstream_first else mine_l + added
