"""Tests for `dds trace`, `dds split` and `dds merge` (tools/dds)."""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from dds import checksum, validate  # noqa: E402
from dds.cli import main  # noqa: E402
from dds.instance import load_document, load_instance  # noqa: E402
from dds.links import LinkSet  # noqa: E402
from dds.regroup import RegroupError, merge, split  # noqa: E402
from dds.trace import render_mermaid, render_text, trace, trace_all  # noqa: E402

STUDY = ROOT / "tests" / "fixtures" / "trace" / "study.json"
RULES = ROOT / "tests" / "fixtures" / "rules"
LINEAGE = "LN,LK,MP"


def _starts(node: dict) -> set[str]:
    """Start nodes of a trace tree, by OID without prefix."""
    out = {node["oid"]} if node.get("status") == "start" else set()
    for child in node.get("children", []):
        out |= _starts(child)
    return out


@pytest.fixture()
def linked(tmp_path):
    """The study split into an eCRF instance and an SDTM instance that links it."""
    up, down = split(load_document(STUDY), "crf", stage="crf", version="1.2.0", href="crf.json")
    (tmp_path / "crf.json").write_text(json.dumps(up, indent=2))
    (tmp_path / "sdtm.json").write_text(json.dumps(down, indent=2))
    return tmp_path


# -- trace -------------------------------------------------------------------------------

def test_trace_up_follows_value_lists_to_start_nodes():
    record = trace(STUDY, "IT.VS.VSSTRESN")
    root = record["root"]
    assert root["method"]["oid"] == "MT.VS.VSSTRESN"
    assert root["method"]["expressions"][0]["context"] == "Python 3.12"
    assert record["summary"] == {"complete": True, "startNodes": 2, "incomplete": 0, "unresolved": 0,
                                 "cycles": 0, "collapsed": 0}
    vsorres = root["children"][0]
    assert vsorres["oid"] == "IT.VS.VSORRES" and vsorres["valueLists"] == ["VL.VS.VSORRES"]
    branch = vsorres["children"][0]
    assert branch["oid"] == "IT.VS.VSORRES.SYSBP" and branch["where"] == 'VSTESTCD = "SYSBP"'
    assert _starts(root) == {"IT.CRF.SYSBP_VSORRES", "IT.CRF.HR_VSORRES"}


def test_trace_reports_provenance_unless_turned_off():
    root = trace(STUDY, "IT.VS.VSSTRESN")["root"]
    assert root["implements"][0]["standard"] == {"oid": "STD.SDTMIG", "name": "SDTMIG", "version": "3.4",
                                                 "type": "IG"}
    gen = root["generatedBy"][0]
    assert gen["oid"] == "GEN.1" and gen["implicit"] and gen["used"][0]["oid"] == "IN.LIB.SDTMIG"
    bare = trace(STUDY, "IT.VS.VSSTRESN", provenance=False)["root"]
    assert "implements" not in bare and "generatedBy" not in bare


def test_trace_crosses_links(linked):
    record = trace(linked / "sdtm.json", "IT.VS.VSDTC")
    (child,) = record["root"]["children"]
    assert child["ref"] == "crf:IT.CRF.VSDAT" and child["instance"] == "crf" and child["version"] == "1.2.0"
    assert child["status"] == "start" and record["summary"]["complete"]
    text = render_text(record)
    assert "crf:IT.CRF.VSDAT  VSDAT  [crf 1.2.0]  Collected (Investigator)  ● start" in text
    assert "complete: 1 start node(s)" in text


def test_trace_a_linked_item_by_its_qualified_oid(linked):
    record = trace(linked / "sdtm.json", "crf:IT.CRF.VSDAT")
    assert record["root"]["status"] == "start"


def test_trace_down_finds_what_is_affected(linked):
    record = trace(linked / "crf.json", "IT.CRF.SYSBP_VSORRES", links_dir=linked, direction="down")
    ends = set()

    def walk(n):
        if n.get("status") == "end":
            ends.add(n["oid"])
        for c in n.get("children", []):
            walk(c)
    walk(record["root"])
    assert ends == {"IT.VS.VSSTRESN", "IT.VS.VSSEQ"}


def test_trace_depth_collapses_branches():
    record = trace(STUDY, "IT.VS.VSSTRESN", depth=1)
    assert {c["status"] for c in record["root"]["children"]} == {"collapsed"}
    assert not record["summary"]["complete"]
    assert "(2 branches, collapsed)" in render_text(record)


@pytest.mark.parametrize("fixture,oid,status", [
    ("LN-05/fail-linked-chain-ends-derived.json", "IT.T.A", "incomplete"),
    ("LN-03/fail-dangling-source.json", "IT.T.C", "unresolved"),
    ("LN-06/fail-two-item-cycle.json", "IT.T.C", "cycle"),
])
def test_trace_marks_broken_chains(fixture, oid, status):
    record = trace(RULES / fixture, oid)
    statuses = set()

    def walk(n):
        statuses.add(n.get("status"))
        for c in n.get("children", []):
            walk(c)
    walk(record["root"])
    assert status in statuses and not record["summary"]["complete"]


def test_trace_all_reports_every_item():
    record = trace_all(STUDY)
    assert record["summary"]["items"] == len(load_instance(STUDY).items)
    assert record["summary"]["incomplete"] == 0


def test_mermaid_output(linked):
    text = render_mermaid(trace(linked / "sdtm.json", "IT.VS.VSORRES"))
    assert text.startswith("flowchart RL")
    assert '-- "VSTESTCD = #quot;SYSBP#quot;" -->' in text
    assert "class " in text and "start" in text


# -- split and merge ---------------------------------------------------------------------

def test_split_produces_two_valid_linked_instances(linked):
    up, down = load_document(linked / "crf.json"), load_document(linked / "sdtm.json")
    assert [g["OID"] for g in up["itemGroups"]] == ["IG.FORM.VS"]
    assert [g["OID"] for g in down["itemGroups"]] == ["IG.VS"]
    assert up["profile"] == ["https://cdisc.org/dds/profiles/crf/1.0"]
    assert down["profile"] == ["https://cdisc.org/dds/profiles/define-xml/sdtm/1.0"]
    (decl,) = down["linkedInstances"]
    assert decl["OID"] == "crf" and decl["version"] == "1.2.0" and decl["checksum"] == checksum(up)
    assert "MT.VS.VSSTRESN" not in {m["OID"] for m in up.get("methods", [])}
    # the upstream keeps no forward references to the downstream
    assert "IT.VS." not in json.dumps(up["itemGroups"])
    for path in ("crf.json", "sdtm.json"):
        report = validate(linked / path, rules=LINEAGE)
        assert not report.findings, report.to_text()


def test_merge_restores_the_original(linked):
    merged = merge(LinkSet(load_instance(linked / "sdtm.json")))
    original = load_document(STUDY)
    for doc in (merged, original):     # split drops forward references, which merge cannot restore
        for group in doc["itemGroups"][0]["slices"]:
            for item in group["items"]:
                item["crfSdtmTarget"].pop("items", None)
    assert merged == original


def test_merged_instance_gives_the_same_traces(linked, tmp_path):
    merged = merge(LinkSet(load_instance(linked / "sdtm.json")))
    out = tmp_path / "merged.json"
    out.write_text(json.dumps(merged))
    assert not validate(out, rules=LINEAGE).findings
    linked_all = {i["oid"]: _starts(i["root"]) for i in trace_all(linked / "sdtm.json")["items"]}
    merged_all = {i["oid"]: _starts(i["root"]) for i in trace_all(out)["items"]}
    assert {k: merged_all[k] for k in linked_all} == linked_all


def test_merge_reports_collisions(linked):
    up = load_document(linked / "crf.json")
    up["standards"][0]["version"] = "3.3"
    (linked / "crf.json").write_text(json.dumps(up))
    with pytest.raises(RegroupError, match="STD.SDTMIG differs"):
        merge(LinkSet(load_instance(linked / "sdtm.json")))


def test_split_errors():
    doc = load_document(STUDY)
    with pytest.raises(RegroupError, match="no top-level item group"):
        split(doc, "crf", groups={"IG.NOPE"})
    with pytest.raises(RegroupError, match="without ':'"):
        split(doc, "a:b", stage="crf")
    linked_doc = copy.deepcopy(doc)
    linked_doc["linkedInstances"] = [{"OID": "crf", "fileOID": "X", "version": "1", "href": "x.json"}]
    with pytest.raises(RegroupError, match="already declares"):
        split(linked_doc, "crf", stage="crf")


# -- command line ------------------------------------------------------------------------

def test_cli_split_trace_merge(tmp_path, capsys):
    up, down, merged = tmp_path / "crf.json", tmp_path / "sdtm.json", tmp_path / "merged.json"
    assert main(["split", str(STUDY), "--stage", "crf", "--prefix", "crf", "-u", str(up), "-d", str(down)]) == 0
    assert load_document(down)["linkedInstances"][0]["href"] == "crf.json"
    assert main(["trace", str(down), "IT.VS.VSSEQ"]) == 0
    assert main(["trace", str(down), "--all", "--format", "json"]) == 0
    assert main(["trace", str(down), "IT.VS.VSSEQ", "--format", "mermaid"]) == 0
    assert main(["merge", str(down), "-o", str(merged)]) == 0
    assert main(["validate", str(merged), "--rules", LINEAGE]) == 0
    capsys.readouterr()
    assert main(["trace", str(RULES / "LN-03" / "fail-dangling-source.json"), "IT.T.C"]) == 1
    assert main(["trace", str(down), "IT.NOPE"]) == 2
