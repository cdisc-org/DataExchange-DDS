#!/usr/bin/env python3
"""Build the v1.0 traceability demonstrator (examples/traceability) from DDE sources.

The demonstrator is the eCRF and SDTM vital signs metadata of study PrE0102 (NCT01797120), as
two linked DDS instances: ``crf.json`` (the eCRF, claiming the CRF profile) and ``sdtm.json``
(the SDTM VS dataset, claiming the Define-XML SDTM profile, linking ``crf`` with version and
checksum). It is built from two files in the CDISC 360i data-definition-engine (DDE) repository:

- the CRF generator's test fixture ``src/generators/crf/tests/fixtures/dds-360i-crf.json``
  (revision 7559127), one instance holding the vital signs form and the SDTM VS dataset;
- the study's USDM file ``data/protocols/NCT01797120/NCT01797120-latest.json`` (revision
  f7b597c, the latest revision whose ids the fixture uses).

Get them with ``git show 7559127:<path>`` and ``git show f7b597c:<path>`` in a DDE checkout.

The build does what the DDE loaders and linker are to do (traceability plan, sections 6 and 11):

1. It normalizes the fixture to the DDS CRF profile: ``implements`` references replace the
   retired ``crfActivityRef`` and ``crfSpecializationRef``; code list item codings become single
   objects; ``null`` link items and the ``SDTMItemOIDs`` aliases (forward references in text) are
   dropped; the annotated CRF reference becomes one object; the study events lose the inline
   timing the model has no place for.
2. It records provenance: the inputs (with versions, and checksums for the files), two
   generation activities (the DDE loader that wrote the fixture, and this build), and
   ``implements`` references from each element to the standard or input it comes from.
3. As the linker, it writes backward lineage: value lists for the variables whose source depends
   on the test, and a source item for every SDTM item the CRF fields target, matched through the
   concept groups (the test) and the fields' targets; methods for the derived variables.
4. It splits the result into the two linked instances (``dds split``), and writes the broken
   fixtures, each breaking one rule.

The output is deterministic: run it twice on the same inputs and it writes the same files.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dds import __version__ as DDS_VERSION  # noqa: E402
from dds.canonical import checksum  # noqa: E402
from dds.regroup import split  # noqa: E402

BUILD_TIME = "2026-12-20T00:00:00+00:00"
DDE_REPO = "https://github.com/cdisc-org/data-definition-engine"
FIXTURE_PATH = "src/generators/crf/tests/fixtures/dds-360i-crf.json"
USDM_PATH = "data/protocols/NCT01797120/NCT01797120-latest.json"
PINNED = {  # revision -> sha256 of the file at that revision
    "fixture": ("7559127", "b89ee7dd7726661d0b84e148c573e5851bcd5a690fa329d00dd6cba0cb74c9e4"),
    "usdm": ("f7b597c", "a0168339e0990bfa6766acd3a123bc3c754904938be175f7a2b54a29d1609f82"),
}
LIB = "https://library.cdisc.org/api"
CRF_CLAIM = "https://cdisc.org/dds/profiles/crf/1.0"
SDTM_STANDARDS = ("STD.SDTMIG", "STD.SDTMCT")
SDTM_CLAIM = "https://cdisc.org/dds/profiles/define-xml/sdtm/1.0"
DDE_GEN, DEMO_GEN = "GEN.DDE.CRF", "GEN.DEMO.1"
FORM_OID, VS_OID = "IG.FORM.VITAL-SIGNS", "IG.VS"
# Variables whose source depends on the test, in dataset order: each gets a value list.
VL_VARIABLES = ("VSTESTCD", "VSTEST", "VSPOS", "VSORRES", "VSORRESU", "VSLOC", "VSLAT")
# Lengths Define-XML requires and the fixture does not give: SDTMIG limits (DOMAIN, VSTESTCD,
# VSTEST, flags), the CRF fields' lengths (VSPOS, VSLOC, VSLAT), and the study identifier.
LENGTHS = {"STUDYID": 7, "DOMAIN": 2, "USUBJID": 20, "VSSEQ": 8, "VSTESTCD": 8, "VSTEST": 40,
           "VSPOS": 50, "VSLOC": 50, "VSLAT": 10, "VSLOBXFL": 1, "VISITNUM": 8}
METHODS = {
    "VSSTRESC": ("Character result in standard units: VSORRES converted from VSORRESU to the "
                 "standard unit of VSTESTCD, as text.", ("VSORRES", "VSORRESU", "VSTESTCD")),
    "VSSTRESN": ("Numeric result in standard units: VSORRES converted from VSORRESU to the "
                 "standard unit of VSTESTCD.", ("VSORRES", "VSORRESU", "VSTESTCD")),
    "VSSEQ": ("Sequence number: the record's position within USUBJID, ordered by VSTESTCD and "
              "VSDTC.", ("USUBJID", "VSTESTCD", "VSDTC")),
}
_WHEN = re.compile(r"\s+when\s+VSTESTCD\s*=\s*(\w+)", re.IGNORECASE)


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def stamp(element: dict, *activities: str) -> None:
    element["generatedBy"] = list(activities)


# -- provenance -----------------------------------------------------------------------------

def inputs_and_activities(fixture_rev: str, fixture_sha: str, usdm_rev: str, usdm_sha: str) -> tuple[list, list]:
    usdm_href = f"{DDE_REPO}/blob/{usdm_rev}/{USDM_PATH}"
    inputs = [
        {"OID": "IN.USDM", "name": "PrE0102 (NCT01797120) USDM study definition", "type": "USDM",
         "version": "4.0", "href": usdm_href, "checksum": f"sha256:{usdm_sha}"},
        {"OID": "IN.LIB.SDTMIG", "name": "SDTMIG", "type": "CDISC Library", "version": "3.4",
         "href": f"{LIB}/mdr/sdtmig/3-4", "standard": "STD.SDTMIG"},
        {"OID": "IN.LIB.CDASHIG", "name": "CDASHIG", "type": "CDISC Library", "version": "2.3",
         "href": f"{LIB}/mdr/cdashig/2-3"},
        {"OID": "IN.CT.SDTM", "name": "CDISC/NCI SDTM Controlled Terminology", "type": "Controlled Terminology",
         "version": "2026-03-27", "href": f"{LIB}/mdr/ct/packages/sdtmct-2026-03-27", "standard": "STD.SDTMCT"},
        {"OID": "IN.CT.CDASH", "name": "CDISC/NCI CDASH Controlled Terminology", "type": "Controlled Terminology",
         "version": "2026-03-27", "href": f"{LIB}/mdr/ct/packages/cdashct-2026-03-27"},
        {"OID": "IN.LIB.CRF", "name": "CDISC Library CRF specializations", "type": "CRF Specialization",
         "version": "2025-12-31", "href": f"{LIB}/mdr/specializations/crf/specializations"},
        {"OID": "IN.COSMOS", "name": "CDISC COSMoS biomedical concepts and SDTM dataset specializations",
         "type": "COSMoS", "version": "v2", "href": f"{LIB}/cosmos/v2"},
        {"OID": "IN.DDE.CRF", "name": "DDE CRF generator test fixture dds-360i-crf.json", "type": "DDS Instance",
         "version": fixture_rev, "href": f"{DDE_REPO}/blob/{fixture_rev}/{FIXTURE_PATH}",
         "checksum": f"sha256:{fixture_sha}"},
    ]
    activities = [
        {"OID": DDE_GEN, "tool": "CDISC 360i data-definition-engine CRF loader", "toolVersion": "unreleased",
         "toolRevision": fixture_rev, "targetProfile": CRF_CLAIM,
         "used": ["IN.USDM", "IN.LIB.CRF", "IN.COSMOS", "IN.LIB.CDASHIG", "IN.CT.CDASH", "IN.LIB.SDTMIG",
                  "IN.CT.SDTM"]},
        {"OID": DEMO_GEN, "tool": "DataExchange-DDS tools/build_traceability_demo.py", "toolVersion": DDS_VERSION,
         "endedAt": BUILD_TIME, "used": ["IN.DDE.CRF", "IN.USDM", "IN.LIB.SDTMIG", "IN.LIB.CDASHIG", "IN.COSMOS",
                                         "IN.LIB.CRF"],
         "informedBy": [DDE_GEN]},
    ]
    return inputs, activities


def usdm_index(usdm: dict) -> tuple[set[str], dict[str, dict[str, str]]]:
    """(every id in the USDM file, biomedical concept id -> {property name: property id})."""
    ids: set[str] = set()

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("id"), str):
                ids.add(node["id"])
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(usdm)
    bcs = {}
    for version in usdm.get("study", {}).get("versions", []):
        for bc in version.get("biomedicalConcepts", []):
            bcs[bc["id"]] = {p["name"]: p["id"] for p in bc.get("properties", [])}
    return ids, bcs


# -- the eCRF form --------------------------------------------------------------------------

def coding_ref(coding: dict) -> dict | None:
    """An implements reference for a concept group's coding (Library CRF specialization, COSMoS
    dataset specialization, COSMoS biomedical concept)."""
    system, code = str(coding.get("codeSystem") or ""), coding.get("code")
    if not code:
        return None
    uri = f"{system}/{code}"
    if system.endswith("/crf/specializations"):
        ref = {"uri": uri, "input": "IN.LIB.CRF", "label": f"CRF specialization {code}"}
        if coding.get("codeSystemVersion"):
            ref["version"] = str(coding["codeSystemVersion"])
        return ref
    if system.endswith("/datasetspecializations"):
        return {"uri": uri, "input": "IN.COSMOS", "label": f"SDTM dataset specialization {code}"}
    if system.endswith("/biomedicalconcepts"):
        return {"uri": uri, "input": "IN.COSMOS",
                "label": f"Biomedical concept {code}" + (f" ({coding['decode']})" if coding.get("decode") else "")}
    return None


def build_form(form: dict, usdm_href: str, usdm_ids: set[str], bcs: dict) -> dict:
    form = copy.deepcopy(form)
    activity = form.pop("crfActivityRef", None)
    form.pop("profile", None)                       # the root carries the claim
    form["implements"] = [{"uri": f"{usdm_href}#{activity}", "input": "IN.USDM",
                           "label": f"USDM {activity} (Vital Signs)"}] if activity in usdm_ids else []
    stamp(form, DDE_GEN, DEMO_GEN)
    for section in form.get("slices", []):
        stamp(section, DDE_GEN, DEMO_GEN)
        for concept in section.get("slices", []):
            concept.pop("crfSpecializationRef", None)
            # SDTMItemOIDs repeats crfSdtmTarget as alias text naming SDTM item OIDs: a forward
            # reference the eCRF instance must not make once it stands alone.
            concept["aliases"] = [a for a in concept.get("aliases", []) if a.get("context") != "SDTMItemOIDs"]
            refs = [r for r in (coding_ref(c) for c in concept.get("coding", [])) if r]
            bc = str(concept.get("implementsConcept", "")).replace("CONC.", "")
            if bc in usdm_ids:
                refs.append({"uri": f"{usdm_href}#{bc}", "input": "IN.USDM", "label": f"USDM {bc}"})
            concept["implements"] = refs
            stamp(concept, DDE_GEN, DEMO_GEN)
            for item in concept.get("items", []):
                build_crf_item(item, bcs.get(bc, {}), usdm_href)
    return form


def build_crf_item(item: dict, bc_properties: dict, usdm_href: str) -> None:
    cdash = next((a["name"] for a in item.get("aliases", []) if a.get("context") == "CDASH"), None)
    refs = []
    if cdash:
        refs.append({"uri": f"{LIB}/mdr/cdashig/2-3/domains/VS/fields/{cdash}", "standard": "STD.CDASHIG",
                     "label": f"CDASHIG 2.3 VS.{cdash}"})
    # The USDM property the field collects, in the concept's biomedical concept. VSDAT is shared
    # by every concept on the form, so it names none.
    prop = bc_properties.get(cdash) if cdash and cdash != "VSDAT" else None
    if prop:
        refs.append({"uri": f"{usdm_href}#{prop}", "input": "IN.USDM", "label": f"USDM {prop} ({cdash})"})
    item["implements"] = refs
    target = item.get("crfSdtmTarget")
    if isinstance(target, dict):
        for link in target.get("links", []):
            if link.get("item") is None:
                link.pop("item", None)               # W0: no null where the key should be absent
    stamp(item, DDE_GEN, DEMO_GEN)


# -- the SDTM dataset and its lineage --------------------------------------------------------

def test_of(concept: dict) -> str:
    for c in concept.get("coding", []):
        if str(c.get("codeSystem", "")).endswith("/datasetspecializations"):
            return str(c["code"])
    raise ValueError(f"concept {concept.get('OID')} has no SDTM dataset specialization coding")


def dss_ref(concept: dict) -> dict:
    return next(r for r in concept["implements"] if r["label"].startswith("SDTM dataset specialization"))


def sdtmig_ref(variable: str) -> dict:
    return {"uri": f"{LIB}/mdr/sdtmig/3-4/datasets/VS/variables/{variable}", "standard": "STD.SDTMIG",
            "label": f"SDTMIG 3.4 VS.{variable}"}


def build_vs(vs: dict, form: dict) -> tuple[dict, list, list, list]:
    """The VS dataset with value lists and backward lineage; its where clauses, conditions and
    methods."""
    vs = copy.deepcopy(vs)
    vs.pop("implementsConcept", None)                # not allowed by the Define-XML profile
    vs["implements"] = [{"uri": f"{LIB}/mdr/sdtmig/3-4/datasets/VS", "standard": "STD.SDTMIG",
                         "label": "SDTMIG 3.4 VS"}]
    stamp(vs, DDE_GEN, DEMO_GEN)
    by_name = {}
    for item in vs["items"]:
        item.pop("conceptProperty", None)            # not allowed by the Define-XML profile
        if item["dataType"] in ("text", "integer", "float") and "length" not in item:
            item["length"] = LENGTHS[item["name"]]
        item["implements"] = [sdtmig_ref(item["name"])]
        stamp(item, DDE_GEN, DEMO_GEN)
        by_name[item["name"]] = item

    # The linker: each CRF field names the SDTM items it targets, and the concept group it is in
    # names the test. A target with a "when VSTESTCD = <test>" condition is a value-level item.
    concepts = [c for s in form["slices"] for c in s["slices"]]
    tests = [test_of(c) for c in concepts]
    vl_sources: dict[tuple[str, str], list[tuple[str, str]]] = {}   # (variable, test) -> [(field, origin)]
    parent_sources: dict[str, list[str]] = {}
    for concept, test in zip(concepts, tests):
        for field in concept["items"]:
            target = field.get("crfSdtmTarget") or {}
            annotation = str(target.get("annotation") or "")
            m = _WHEN.search(annotation)
            field_origin = field["origin"][0]["type"]
            for variable in target.get("variables", []):
                if variable not in by_name:
                    continue
                if m is None:
                    if field["OID"] not in parent_sources.setdefault(variable, []):
                        parent_sources[variable].append(field["OID"])
                elif variable != "VSTESTCD":         # the condition variable, handled below
                    vl_sources.setdefault((variable, m.group(1)), []).append((field["OID"], field_origin))
        result = next(f for f in concept["items"] if f["OID"].endswith("_VSORRES"))
        # VSTESTCD is assigned from the result field that implies the test.
        vl_sources.setdefault(("VSTESTCD", test), []).append((result["OID"], "Collected"))

    for variable, fields in parent_sources.items():
        by_name[variable]["origin"] = [{"type": "Collected", "source": "Investigator",
                                        "sourceItems": [{"item": f} for f in fields]}]
        stamp(by_name[variable], DDE_GEN, DEMO_GEN)

    slices, where_clauses, conditions = [], [], []
    for test in tests:
        where_clauses.append({"OID": f"WC.VS.VSTESTCD.{test}", "conditions": [f"COND.VS.VSTESTCD.{test}"],
                              "generatedBy": [DEMO_GEN]})
        conditions.append({"OID": f"COND.VS.VSTESTCD.{test}", "rangeChecks": [
            {"comparator": "EQ", "checkValues": [test], "item": "IT.VS.VSTESTCD", "softHard": "Soft"}]})
    for variable in VL_VARIABLES:
        parent = by_name[variable]
        vl_items = []
        for concept, test in zip(concepts, tests):
            fields = vl_sources.get((variable, test))
            if not fields:
                continue
            parent_type = parent["origin"][0]["type"]
            # Assigned when the parent is assigned (test code and name), or when the CRF field is
            # pre-specified by the protocol (units printed on the form); otherwise Collected.
            if parent_type == "Assigned" or all(o == "Protocol" for _, o in fields):
                origin = {"type": "Assigned", "source": "Sponsor"}
            else:
                origin = {"type": "Collected", "source": "Investigator"}
            origin["sourceItems"] = [{"item": f} for f, _ in fields]
            item = {"OID": f"IT.VS.{variable}.{test}", "name": variable, "mandatory": parent["mandatory"],
                    "dataType": parent["dataType"], "applicableWhen": [f"WC.VS.VSTESTCD.{test}"],
                    "origin": [origin], "implements": [sdtmig_ref(variable), dss_ref(concept)],
                    "generatedBy": [DEMO_GEN]}
            if "length" in parent:
                item["length"] = parent["length"]
            if parent.get("codeList"):
                item["codeList"] = parent["codeList"]
            vl_items.append(item)
        if vl_items:
            slices.append({"OID": f"VL.VS.{variable}", "type": "ValueList", "wasDerivedFrom": parent["OID"],
                           "items": vl_items, "generatedBy": [DEMO_GEN]})
    vs["slices"] = slices

    methods = []
    for variable, (description, reads) in METHODS.items():
        oid = f"MT.VS.{variable}"
        methods.append({"OID": oid, "name": f"Algorithm to derive VS.{variable}", "type": "Computation",
                        "description": description, "generatedBy": [DEMO_GEN],
                        "signature": {"parameters": [
                            {"OID": f"PA.VS.{variable}.{r}", "name": r, "items": [by_name[r]["OID"]]}
                            for r in reads]}})
        item = by_name[variable]
        item["method"] = oid
        item["origin"] = [{"type": "Derived", "source": "Sponsor",
                           "sourceItems": [{"item": by_name[r]["OID"]} for r in reads]}]
    return vs, where_clauses, conditions, methods


# -- assembling -----------------------------------------------------------------------------

def build(fixture: dict, usdm: dict, revs: dict) -> dict:
    """The combined tabulation instance: the eCRF form and the SDTM VS dataset in one."""
    (fixture_rev, fixture_sha), (usdm_rev, usdm_sha) = revs["fixture"], revs["usdm"]
    usdm_href = f"{DDE_REPO}/blob/{usdm_rev}/{USDM_PATH}"
    usdm_ids, bcs = usdm_index(usdm)
    groups = {g["OID"]: g for g in fixture["itemGroups"]}
    form = build_form(groups[FORM_OID], usdm_href, usdm_ids, bcs)
    vs, where_clauses, conditions, methods = build_vs(groups[VS_OID], form)
    inputs, activities = inputs_and_activities(fixture_rev, fixture_sha, usdm_rev, usdm_sha)

    used_code_lists = set()

    def collect(node):
        if isinstance(node, dict):
            if isinstance(node.get("codeList"), str):
                used_code_lists.add(node["codeList"])
            for v in node.values():
                collect(v)
        elif isinstance(node, list):
            for v in node:
                collect(v)
    collect([form, vs])
    code_lists = []
    for cl in fixture["codeLists"]:
        if cl["OID"] not in used_code_lists:
            continue
        cl = copy.deepcopy(cl)
        for cli in cl.get("codeListItems", []):
            coding = cli.get("coding")
            if isinstance(coding, list):             # the model has one Coding per code list item
                if len(coding) != 1:
                    raise ValueError(f"{cl['OID']}: a code list item with {len(coding)} codings")
                cli["coding"] = coding[0]
        if cl["OID"].startswith("CL.CDASH.") and "standard" not in cl:
            cl["standard"] = "STD.CDASHCT"           # built from the CDASH CT package
        stamp(cl, DDE_GEN, DEMO_GEN)
        code_lists.append(cl)

    study_events = []
    for se in fixture.get("studyEvents", []):
        if FORM_OID not in se.get("itemGroups", []):
            continue
        se = copy.deepcopy(se)
        se["itemGroups"] = [FORM_OID]
        se.pop("occurrence", None)                   # the model's Timing is a reference with no home
        encounter = se.get("crfEncounterRef")
        if encounter in usdm_ids:
            se["implements"] = [{"uri": f"{usdm_href}#{encounter}", "input": "IN.USDM",
                                 "label": f"USDM {encounter}"}]
        stamp(se, DDE_GEN, DEMO_GEN)
        study_events.append(se)
    acrf = copy.deepcopy(fixture["annotatedCRFs"][0])

    return {
        "OID": fixture["OID"],
        "name": "PrE0102 vital signs",
        "description": "The PrE0102 (NCT01797120) vital signs form and SDTM VS dataset, with end-to-end "
                       "lineage: the CDISC 360i DDS traceability demonstrator.",
        "fileOID": fixture["fileOID"],
        "version": "1.0.0",
        "creationDateTime": BUILD_TIME,
        "odmVersion": fixture["odmVersion"],
        "fileType": fixture["fileType"],
        "originator": fixture["originator"],
        "defineVersion": "2.1.0",
        "context": "Other",
        "studyOID": fixture["studyOID"],
        "studyName": fixture["studyName"],
        "studyDescription": "PrE0102 (NCT01797120) vital signs",
        "protocolName": fixture["protocolName"],
        "profile": [CRF_CLAIM, SDTM_CLAIM],
        "inputs": inputs,
        "generation": activities,
        "standards": copy.deepcopy(fixture["standards"]),
        "itemGroups": [form, vs],
        "codeLists": code_lists,
        "whereClauses": where_clauses,
        "conditions": conditions,
        "methods": methods,
        "studyEvents": study_events,
        "annotatedCRFs": {"OID": "DOC.ACRF", **acrf},
    }


def split_demo(combined: dict) -> tuple[dict, dict]:
    crf, sdtm = split(combined, "crf", stage="crf", file_oid=f"{combined['fileOID']}.CRF",
                      version="1.0.0", href="crf.json", oid=f"{combined['OID']}.CRF")
    crf.pop("defineVersion", None)                   # a Define-XML header field
    crf["name"], sdtm["name"] = "PrE0102 vital signs eCRF", "PrE0102 SDTM VS"
    crf["description"] = "The PrE0102 (NCT01797120) vital signs eCRF form: upstream of sdtm.json."
    sdtm["description"] = ("The PrE0102 (NCT01797120) SDTM VS dataset, with lineage back to the eCRF "
                           "fields in crf.json.")
    sdtm["href"] = "sdtm.json"
    # The SDTM profile declares SDTM standards only. Both instances declare the CDASH inputs
    # (the DDE loader used them), so those inputs name no standard.
    sdtm["standards"] = [s for s in sdtm["standards"] if s["OID"] in SDTM_STANDARDS]
    pin(sdtm, "crf", crf)
    return crf, sdtm


def pin(doc: dict, prefix: str, target: dict) -> None:
    for link in doc.get("linkedInstances", []):
        if link["OID"] == prefix:
            link["checksum"] = checksum(target)


# -- broken fixtures ------------------------------------------------------------------------

def find_item(doc: dict, oid: str) -> dict:
    def walk(groups):
        for g in groups:
            for it in g.get("items", []):
                if it["OID"] == oid:
                    yield it
            yield from walk(g.get("slices", []))
    found = list(walk(doc["itemGroups"]))
    if not found:
        raise KeyError(oid)
    return found[0]


def broken_fixtures(crf: dict, sdtm: dict) -> dict[str, dict]:
    """Each is sdtm.json with one thing broken. They sit in broken/, so the link points up."""
    base = copy.deepcopy(sdtm)
    base["linkedInstances"][0]["href"] = "../crf.json"
    out: dict[str, dict] = {}

    def variant(name: str):
        doc = copy.deepcopy(base)
        doc["description"] = f"Broken on purpose ({name}): see examples/traceability/README.md."
        out[name] = doc
        return doc

    doc = variant("dangling-source")
    find_item(doc, "IT.VS.VSORRES.SYSBP")["origin"][0]["sourceItems"][0]["item"] = "crf:IT.CRF.SYSBP_VSORRESX"

    doc = variant("derived-no-method")
    del find_item(doc, "IT.VS.VSSTRESN")["method"]

    doc = variant("predecessor-no-source")
    find_item(doc, "IT.VS.VISITNUM")["origin"] = [{"type": "Predecessor"}]

    doc = variant("chain-ends-derived")
    derived = copy.deepcopy(crf)
    find_item(derived, "IT.CRF.SYSBP_VSORRES")["origin"] = [{"type": "Derived", "source": "Sponsor"}]
    derived["version"] = "1.0.0-broken"
    derived["description"] = ("crf.json with IT.CRF.SYSBP_VSORRES made Derived with no source items, "
                              "for broken/chain-ends-derived.json.")
    doc["linkedInstances"][0].update(href="support/crf-ends-derived.json", version="1.0.0-broken",
                                     checksum=checksum(derived))
    out["support/crf-ends-derived"] = derived

    doc = variant("cycle")
    stresn, stresc = find_item(doc, "IT.VS.VSSTRESN"), find_item(doc, "IT.VS.VSSTRESC")
    stresn["origin"][0]["sourceItems"] = [{"item": "IT.VS.VSSTRESC"}]
    stresc["origin"][0]["sourceItems"] = [{"item": "IT.VS.VSSTRESN"}]
    for m in doc["methods"]:
        if m["OID"] in ("MT.VS.VSSTRESN", "MT.VS.VSSTRESC"):
            other = "VSSTRESC" if m["OID"].endswith("VSSTRESN") else "VSSTRESN"
            m["signature"]["parameters"] = [{"OID": f"PA.{m['OID'][3:]}.{other}", "name": other,
                                             "items": [f"IT.VS.{other}"]}]

    doc = variant("undeclared-prefix")
    find_item(doc, "IT.VS.VSDTC")["origin"][0]["sourceItems"][0]["item"] = "edc:IT.CRF.VSDAT"

    doc = variant("stale-pin")
    stale = copy.deepcopy(crf)
    stale["creationDateTime"] = "2026-12-01T00:00:00+00:00"   # the instance as it was when pinned
    doc["linkedInstances"][0]["checksum"] = checksum(stale)

    doc = variant("undeclared-standard")
    find_item(doc, "IT.VS.VSORRES")["implements"][0]["standard"] = "STD.SDTMIG33"

    doc = variant("unversioned-input")
    del next(i for i in doc["inputs"] if i["OID"] == "IN.USDM")["version"]

    doc = variant("no-claim")
    del doc["profile"]
    return out


def write(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--fixture", type=Path, required=True,
                        help=f"the DDE fixture {FIXTURE_PATH} at revision {PINNED['fixture'][0]}")
    parser.add_argument("--usdm", type=Path, required=True,
                        help=f"the DDE USDM file {USDM_PATH} at revision {PINNED['usdm'][0]}")
    parser.add_argument("--fixture-rev", help="the DDE revision of --fixture, if not the pinned one")
    parser.add_argument("--usdm-rev", help="the DDE revision of --usdm, if not the pinned one")
    parser.add_argument("--out", type=Path, default=Path(__file__).resolve().parents[1] / "examples" / "traceability")
    args = parser.parse_args(argv)

    revs = {}
    for key, path, rev in (("fixture", args.fixture, args.fixture_rev), ("usdm", args.usdm, args.usdm_rev)):
        sha = sha256_file(path)
        pinned_rev, pinned_sha = PINNED[key]
        if rev is None and sha != pinned_sha:
            parser.error(f"{path} is not the {key} at revision {pinned_rev} (sha256 {sha}); "
                         f"pass --{key}-rev with the revision it is")
        revs[key] = (rev or pinned_rev, sha)

    fixture = json.loads(args.fixture.read_text(encoding="utf-8"))
    usdm = json.loads(args.usdm.read_text(encoding="utf-8"))
    crf, sdtm = split_demo(build(fixture, usdm, revs))
    write(args.out / "crf.json", crf)
    write(args.out / "sdtm.json", sdtm)
    for name, doc in broken_fixtures(crf, sdtm).items():
        write(args.out / "broken" / f"{name}.json", doc)
    print(f"wrote {args.out}/crf.json, sdtm.json and broken/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
