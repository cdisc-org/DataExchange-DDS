"""Linked instances: loading, pin checks and reference resolution.

A reference is a local OID or a qualified OID, ``prefix:OID``, whose prefix is declared in the
referring instance's ``linkedInstances``. A :class:`LinkSet` loads the subject instance's linked
instances transitively, checks each pin (``fileOID``, ``version`` and, when declared, ``checksum``)
and resolves references relative to the instance that makes them, so ``crf:IT.CRF.X`` means the
same thing wherever it is read.

Linked instances are found in a local directory first (``--links DIR``, the files directly in it,
matched by ``fileOID`` and ``version``), then at their ``href``: a path relative to the declaring instance, a ``file:`` URI,
or an ``http(s)`` URL.
"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

from .canonical import checksum
from .instance import Element, Instance, load_document, split_ref

__all__ = ["LinkIssue", "LinkSet", "Resolution", "location_key"]


@dataclass
class LinkIssue:
    """A problem with one LinkedInstance declaration (rules LK-02 and LK-03)."""
    rule: str
    instance: Instance                 # the declaring instance
    declaration: Element | None
    message: str
    fix: str | None = None


@dataclass
class Resolution:
    """The result of resolving a reference made by an instance."""
    ref: str
    status: str                        # local | linked | undeclared-prefix | unresolved-instance | missing
    instance: Instance | None = None   # the instance the OID was looked up in
    oid: str = ""
    element: Element | None = None
    prefix: str | None = None

    @property
    def ok(self) -> bool:
        return self.element is not None


@dataclass
class _Link:
    declaration: Element
    target: Instance | None


class LinkSet:
    """The subject instance and every instance it links to, transitively."""

    def __init__(self, subject: Instance, links_dir: str | Path | None = None, fetch: bool = True,
                 cache: dict[str, Instance] | None = None):
        """``cache`` (location -> Instance) can be shared between link sets, so that one file is
        one Instance across them, as the downstream trace needs."""
        self.subject = subject
        self.links_dir = Path(links_dir) if links_dir else None
        self.fetch = fetch
        self.issues: list[LinkIssue] = []
        self.instances: list[Instance] = [subject]
        self._links: dict[int, dict[str, _Link]] = {}   # id(instance) -> prefix -> link
        self._by_location: dict[str, Instance] = cache if cache is not None else {}
        if subject.location:
            self._by_location.setdefault(location_key(subject.location), subject)
        self._dir_index: dict[tuple[str, str], Path] | None = None
        self._load_all()

    @property
    def cache(self) -> dict[str, Instance]:
        """The instances loaded so far, by location; pass it to another LinkSet to share them."""
        return self._by_location

    # -- loading -----------------------------------------------------------------

    def _index_dir(self) -> dict[tuple[str, str], Path]:
        if self._dir_index is None:
            self._dir_index = {}
            if self.links_dir and self.links_dir.is_dir():
                for p in sorted(self.links_dir.glob("*.json")):
                    try:
                        data = json.loads(p.read_text(encoding="utf-8"))
                    except (OSError, ValueError):
                        continue
                    if isinstance(data, dict) and data.get("fileOID"):
                        key = (str(data.get("fileOID")), str(data.get("version", "")))
                        self._dir_index.setdefault(key, p)
        return self._dir_index

    def _open(self, location: str) -> Instance:
        key = location_key(location)
        if key in self._by_location:
            return self._by_location[key]
        if location.startswith(("http://", "https://")):
            if not self.fetch:
                raise OSError("fetching linked instances over the network is turned off")
            with urllib.request.urlopen(location, timeout=30) as response:   # noqa: S310
                data = json.loads(response.read().decode("utf-8"))
        else:
            data = load_document(location)
        inst = Instance(data, location=location)
        self._by_location[key] = inst
        return inst

    def _locate(self, declarer: Instance, decl: dict) -> str | None:
        file_oid, version = str(decl.get("fileOID", "")), str(decl.get("version", ""))
        if self.links_dir:
            found = self._index_dir().get((file_oid, version))
            if found:
                return str(found)
        href = decl.get("href")
        if not isinstance(href, str) or not href:
            return None
        if href.startswith(("http://", "https://")):
            return href
        if href.startswith("file:"):
            href = urllib.parse.unquote(urllib.parse.urlparse(href).path)
        p = Path(href)
        if not p.is_absolute():
            base = declarer.location
            if base and not base.startswith(("http://", "https://")):
                p = Path(base).parent / p
            elif base:
                return urllib.parse.urljoin(base, href)
        return str(p)

    def _load_all(self) -> None:
        queue = [self.subject]
        seen = {id(self.subject)}
        while queue:
            inst = queue.pop(0)
            table: dict[str, _Link] = {}
            self._links[id(inst)] = table
            for prefix, decl_el in inst.links.items():
                decl = decl_el.data
                target = None
                location = self._locate(inst, decl)
                if location is None:
                    self._issue("LK-02", inst, decl_el,
                                f"linked instance '{prefix}' has no href to resolve, and none was found "
                                f"by fileOID {decl.get('fileOID')!r} and version {decl.get('version')!r}",
                                "give the declaration an href, or pass --links with a folder that holds it")
                else:
                    try:
                        target = self._open(location)
                    except (OSError, ValueError) as exc:
                        self._issue("LK-02", inst, decl_el,
                                    f"linked instance '{prefix}' does not resolve at {location}: {exc}",
                                    "fix the href, or pass --links with a folder that holds the instance")
                if target is not None:
                    # Pin problems are recorded as issues; references still resolve against the
                    # instance that was found, so one stale pin does not hide every other finding.
                    self._pin_ok(inst, decl_el, target)
                    if id(target) not in seen:
                        seen.add(id(target))
                        if target.label == Path(target.location or "").name:
                            target.label = prefix
                        self.instances.append(target)
                        queue.append(target)
                table[prefix] = _Link(decl_el, target)
        self._check_acyclic()

    def _pin_ok(self, inst: Instance, decl_el: Element, target: Instance) -> bool:
        decl = decl_el.data
        prefix = decl_el.oid
        ok = True
        if str(decl.get("fileOID", "")) != target.file_oid:
            ok = False
            self._issue("LK-02", inst, decl_el,
                        f"linked instance '{prefix}' declares fileOID {decl.get('fileOID')!r}, but the "
                        f"instance at {target.location} has fileOID {target.file_oid!r}",
                        "point href at the right instance, or correct the declared fileOID")
        if str(decl.get("version", "")) != target.version:
            ok = False
            self._issue("LK-02", inst, decl_el,
                        f"linked instance '{prefix}' is pinned at version {decl.get('version')!r}, but the "
                        f"instance at {target.location} is version {target.version or '(none)'!r}",
                        "re-check the lineage against the new version and update the pin")
        declared = decl.get("checksum")
        if declared:
            actual = checksum(target.data)
            if actual != declared:
                ok = False
                self._issue("LK-02", inst, decl_el,
                            f"linked instance '{prefix}' no longer matches its pinned checksum: declared "
                            f"{declared}, actual {actual}",
                            "the linked instance changed after it was pinned: re-check the lineage that "
                            "crosses this link, then update the checksum (dds checksum)")
        return ok

    def _check_acyclic(self) -> None:
        """LK-03: links between instances form a directed acyclic graph."""
        state: dict[int, int] = {}          # 1 = on stack, 2 = done
        stack: list[Instance] = []
        reported: set[frozenset] = set()

        def visit(inst: Instance) -> None:
            state[id(inst)] = 1
            stack.append(inst)
            for prefix, link in self._links.get(id(inst), {}).items():
                target = link.target
                if target is None:
                    continue
                if state.get(id(target)) == 1:
                    cycle = stack[stack.index(target):] + [target]
                    key = frozenset(id(i) for i in cycle)
                    if key not in reported:
                        reported.add(key)
                        names = " -> ".join(i.describe() for i in cycle)
                        self._issue("LK-03", inst, link.declaration,
                                    f"links between instances form a cycle: {names}",
                                    "an upstream instance must never link a downstream one; remove the "
                                    "link that points back up the chain")
                elif state.get(id(target)) is None:
                    visit(target)
            stack.pop()
            state[id(inst)] = 2

        visit(self.subject)

    def _issue(self, rule: str, inst: Instance, decl: Element | None, message: str,
               fix: str | None = None) -> None:
        self.issues.append(LinkIssue(rule, inst, decl, message, fix))

    # -- resolution --------------------------------------------------------------

    def linked(self, inst: Instance, prefix: str) -> _Link | None:
        return self._links.get(id(inst), {}).get(prefix)

    def resolve(self, inst: Instance, ref: str, kind: str = "item") -> Resolution:
        """Resolve a reference made by ``inst``. ``kind`` picks the table: item, group, method,
        whereClause, analysis, any."""
        prefix, oid = split_ref(ref)
        target = inst
        status = "local"
        if prefix is not None:
            link = self.linked(inst, prefix)
            if link is None:
                return Resolution(ref, "undeclared-prefix", None, oid, None, prefix)
            if link.target is None:
                return Resolution(ref, "unresolved-instance", None, oid, None, prefix)
            target = link.target
            status = "linked"
        if kind == "method":
            el = target.method_like(oid)
        elif kind == "any":
            el = target.lookup(oid)
        else:
            table = {"item": target.items, "group": target.item_groups,
                     "whereClause": target.where_clauses, "analysis": target.analyses}[kind]
            el = table.get(oid)
        return Resolution(ref, status if el is not None else "missing", target, oid, el, prefix)

    def qualified_name(self, inst: Instance, oid: str) -> str:
        """How the subject would write a reference to ``oid`` in ``inst``: local, or prefix:OID
        for an instance the subject links. The bare OID for any other instance."""
        if inst is self.subject:
            return oid
        for prefix, link in self._links.get(id(self.subject), {}).items():
            if link.target is inst:
                return f"{prefix}:{oid}"
        return oid


def location_key(location: str) -> str:
    if location.startswith(("http://", "https://")):
        return location
    try:
        return str(Path(location).resolve())
    except OSError:
        return location
