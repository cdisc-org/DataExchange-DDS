"""Acceptance tests for the v1.0 traceability demonstrator (examples/traceability).

They follow the acceptance checklist of the traceability plan (section 12): both instances
validate; every SDTM variable traces to a complete chain; each broken fixture raises exactly its
rule; the instances record their inputs and generation; selected elements resolve to what they
implement; and the merged instance validates and gives the same traces.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from dds import validate  # noqa: E402
from dds.instance import load_document, load_instance  # noqa: E402
from dds.links import LinkSet  # noqa: E402
from dds.regroup import merge  # noqa: E402
from dds.trace import trace, trace_all  # noqa: E402

DEMO = ROOT / "examples" / "traceability"
CRF, SDTM = DEMO / "crf.json", DEMO / "sdtm.json"
TESTS = ("SYSBP", "DIABP", "HR", "TEMP", "WEIGHT", "HEIGHT")
BROKEN = {
    "dangling-source": "LN-03",
    "derived-no-method": "LN-01",
    "predecessor-no-source": "LN-02",
    "chain-ends-derived": "LN-05",
    "cycle": "LN-06",
    "undeclared-prefix": "LK-01",
    "stale-pin": "LK-02",
    "undeclared-standard": "MP-01",
    "unversioned-input": "MP-02",
    "no-claim": "CF-01",
}


def starts(node: dict) -> set[str]:
    out = {node["ref"]} if node.get("status") == "start" else set()
    for child in node.get("children", []):
        out |= starts(child)
    return out


def unqualified(refs: set[str]) -> set[str]:
    return {r.split(":", 1)[-1] for r in refs}


@pytest.fixture(scope="module")
def merged_path(tmp_path_factory) -> Path:
    path = tmp_path_factory.mktemp("merged") / "merged.json"
    path.write_text(json.dumps(merge(LinkSet(load_instance(SDTM)))))
    return path


# -- 1: both instances are valid ------------------------------------------------------------

@pytest.mark.parametrize("path", [CRF, SDTM], ids=["crf", "sdtm"])
def test_instance_passes_every_rule_and_its_profile(path):
    report = validate(path, fetch=False)
    assert not report.findings, report.to_text()
    assert "CF-02" in report.rules_run


def test_sdtm_links_crf_pinned_by_version_and_checksum():
    from dds import checksum
    (link,) = load_document(SDTM)["linkedInstances"]
    crf = load_document(CRF)
    assert link["fileOID"] == crf["fileOID"] and link["version"] == crf["version"]
    assert link["checksum"] == checksum(crf)
    assert "IT.VS." not in json.dumps(crf["itemGroups"]), "the eCRF instance must not point downstream"


# -- 2: selected SDTM variables trace back to the eCRF fields -------------------------------

def test_every_sdtm_item_has_a_complete_chain():
    record = trace_all(SDTM, fetch=False)
    incomplete = [i["oid"] for i in record["items"] if not i["summary"]["complete"]]
    assert not incomplete


@pytest.mark.parametrize("test", TESTS)
def test_vsorres_value_level_items_come_from_the_result_fields(test):
    root = trace(SDTM, f"IT.VS.VSORRES.{test}", fetch=False)["root"]
    assert root["origin"][0]["type"] == "Collected"
    assert starts(root) == {f"crf:IT.CRF.{test}_VSORRES"}


@pytest.mark.parametrize("test,origin", [("SYSBP", "Protocol"), ("DIABP", "Protocol"), ("HR", "Protocol"),
                                         ("TEMP", "Collected"), ("WEIGHT", "Collected"), ("HEIGHT", "Collected")])
def test_vsorresu_ends_at_the_unit_field(test, origin):
    root = trace(SDTM, f"IT.VS.VSORRESU.{test}", fetch=False)["root"]
    (child,) = root["children"]
    assert child["ref"] == f"crf:IT.CRF.{test}_VSORRESU" and child["status"] == "start"
    assert child["origin"][0]["type"] == origin


@pytest.mark.parametrize("variable,tests", [("VSPOS", ("SYSBP", "DIABP", "HR")),
                                            ("VSLOC", ("SYSBP", "DIABP", "HR", "TEMP"))])
def test_position_and_location_come_from_their_fields(variable, tests):
    root = trace(SDTM, f"IT.VS.{variable}", fetch=False)["root"]
    assert starts(root) == {f"crf:IT.CRF.{t}_{variable}" for t in tests}


def test_vsdtc_comes_from_the_date_field():
    root = trace(SDTM, "IT.VS.VSDTC", fetch=False)["root"]
    assert root["origin"][0]["type"] == "Collected"
    assert starts(root) == {"crf:IT.CRF.VSDAT"}


@pytest.mark.parametrize("test", TESTS)
def test_vstestcd_is_assigned_from_the_result_field(test):
    root = trace(SDTM, f"IT.VS.VSTESTCD.{test}", fetch=False)["root"]
    assert root["origin"][0]["type"] == "Assigned"
    assert starts(root) == {f"crf:IT.CRF.{test}_VSORRES"}
    labels = {r.get("label") for r in root["implements"]}
    assert f"SDTM dataset specialization {test}" in labels


def test_vsstresn_is_derived_from_the_crf_fields():
    record = trace(SDTM, "IT.VS.VSSTRESN", fetch=False)
    root = record["root"]
    assert root["method"]["oid"] == "MT.VS.VSSTRESN"
    assert {c["oid"] for c in root["children"]} == {"IT.VS.VSORRES", "IT.VS.VSORRESU", "IT.VS.VSTESTCD"}
    expected = {f"crf:IT.CRF.{t}_{v}" for t in TESTS for v in ("VSORRES", "VSORRESU")}
    assert starts(root) == expected and record["summary"]["complete"]


def test_vsseq_ends_at_assigned_items_and_the_date_field():
    root = trace(SDTM, "IT.VS.VSSEQ", fetch=False)["root"]
    assert root["method"]["oid"] == "MT.VS.VSSEQ"
    ends = starts(root)
    assert "IT.VS.USUBJID" in ends and "crf:IT.CRF.VSDAT" in ends
    assert {f"crf:IT.CRF.{t}_VSORRES" for t in TESTS} <= ends


# -- 3: the validator flags deliberately broken chains --------------------------------------

@pytest.mark.parametrize("name,rule", sorted(BROKEN.items()))
def test_broken_fixture_raises_exactly_its_rule(name, rule):
    report = validate(DEMO / "broken" / f"{name}.json", fetch=False)
    assert report.rule_ids() == {rule}, report.to_text()
    assert len(report.findings) == 1, report.to_text()


def test_every_broken_fixture_is_tested():
    assert {p.stem for p in (DEMO / "broken").glob("*.json")} == set(BROKEN)


# -- 4: inputs, generation, and what elements implement --------------------------------------

@pytest.mark.parametrize("path", [CRF, SDTM], ids=["crf", "sdtm"])
def test_instance_records_inputs_and_generation(path):
    doc = load_document(path)
    inputs = {i["OID"]: i for i in doc["inputs"]}
    assert {"IN.USDM", "IN.LIB.SDTMIG", "IN.LIB.CDASHIG", "IN.CT.SDTM", "IN.CT.CDASH", "IN.COSMOS",
            "IN.LIB.CRF"} <= set(inputs)
    assert all(i.get("version") for i in inputs.values())
    assert inputs["IN.USDM"]["checksum"].startswith("sha256:")
    tools = {a["OID"]: a for a in doc["generation"]}
    assert tools["GEN.DDE.CRF"]["toolRevision"] and tools["GEN.DEMO.1"]["informedBy"] == ["GEN.DDE.CRF"]


@pytest.mark.parametrize("oid,expected", [
    ("IT.VS.VSORRES.SYSBP", {"STD.SDTMIG", "IN.COSMOS"}),
    ("IT.VS.VSTESTCD", {"STD.SDTMIG"}),
    ("crf:IG.CON.SYSBP_DENORMALIZED", {"IN.LIB.CRF", "IN.COSMOS", "IN.USDM"}),
    ("crf:IG.FORM.VITAL-SIGNS", {"IN.USDM"}),
])
def test_selected_elements_resolve_what_they_implement(oid, expected):
    root = trace(SDTM, oid, fetch=False)["root"]
    targets = [r.get("standard") or r.get("input") for r in root["implements"]]
    assert all(not t.get("undeclared") for t in targets)
    assert {t["oid"] for t in targets} == expected


# -- 5: merged into one tabulation instance -------------------------------------------------

def test_merged_instance_passes_every_rule(merged_path):
    report = validate(merged_path, fetch=False)
    assert not report.findings, report.to_text()
    assert set(load_document(merged_path)["profile"]) == set(load_document(CRF)["profile"]
                                                            + load_document(SDTM)["profile"])


def test_merged_instance_gives_the_same_traces(merged_path):
    linked = {i["oid"]: unqualified(starts(i["root"])) for i in trace_all(SDTM, fetch=False)["items"]}
    merged = {i["oid"]: unqualified(starts(i["root"])) for i in trace_all(merged_path, fetch=False)["items"]}
    assert {oid: merged[oid] for oid in linked} == linked


def test_splitting_the_merged_instance_gives_valid_linked_instances(merged_path, tmp_path):
    from dds.regroup import split
    crf, sdtm = split(load_document(merged_path), "crf", stage="crf", href="crf.json")
    (tmp_path / "crf.json").write_text(json.dumps(crf))
    (tmp_path / "sdtm.json").write_text(json.dumps(sdtm))
    assert {s["OID"] for s in sdtm["standards"]} == {"STD.SDTMIG", "STD.SDTMCT"}
    for name in ("crf.json", "sdtm.json"):
        report = validate(tmp_path / name, fetch=False)
        assert not report.findings, report.to_text()


def test_a_down_trace_finds_consumers_in_the_links_folder_only():
    root = trace(CRF, "IT.CRF.VSDAT", links_dir=DEMO, direction="down", fetch=False)["root"]
    assert {c["instance"] for c in root["children"]} == {"sdtm.json"}


# -- the build is reproducible ---------------------------------------------------------------

@pytest.mark.skipif(not os.environ.get("DDE_REPO"), reason="set DDE_REPO to a data-definition-engine checkout")
def test_build_is_reproducible(tmp_path):
    import build_traceability_demo as build
    repo = Path(os.environ["DDE_REPO"])
    files = {}
    for key, path in (("fixture", build.FIXTURE_PATH), ("usdm", build.USDM_PATH)):
        rev = build.PINNED[key][0]
        files[key] = tmp_path / f"{key}.json"
        files[key].write_bytes(subprocess.run(["git", "-C", str(repo), "show", f"{rev}:{path}"],
                                              check=True, capture_output=True).stdout)
    out = tmp_path / "out"
    assert build.main(["--fixture", str(files["fixture"]), "--usdm", str(files["usdm"]), "--out", str(out)]) == 0
    for produced in sorted(out.rglob("*.json")):
        committed = DEMO / produced.relative_to(out)
        assert produced.read_bytes() == committed.read_bytes(), committed
