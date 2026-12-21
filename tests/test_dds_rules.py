"""Unit tests for the traceability validator rules (tools/dds).

Each rule has a folder of fixtures in tests/fixtures/rules/<RULE>/:

- ``pass-*.json`` raises no finding from the rule's family;
- ``fail-*.json`` raises the rule, and no other rule of its family, so the fixtures also check that
  one root cause gives one finding;
- ``support-*.json`` are linked instances the others point at.

Validation runs only the rule's own family, so a fixture need only be complete for that family.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

from dds import canonicalize, checksum, validate  # noqa: E402
from dds.cli import main  # noqa: E402
from dds.findings import RULES  # noqa: E402
from dds.validate import IMPLEMENTED_FAMILIES  # noqa: E402

FIXTURES = ROOT / "tests" / "fixtures" / "rules"

# Fixtures that, by the rules' definitions, also raise another rule of the family.
ALSO_EXPECTED: dict[str, set[str]] = {}


def _cases():
    for folder in sorted(p for p in FIXTURES.iterdir() if p.is_dir()):
        for path in sorted(folder.glob("*.json")):
            if path.name.startswith(("pass-", "fail-")):
                yield pytest.param(folder.name, path, id=f"{folder.name}/{path.stem}")


@pytest.mark.parametrize("rule,path", list(_cases()))
def test_rule_fixture(rule, path):
    family = rule.split("-")[0]
    report = validate(path, rules=family, fetch=False)
    found = report.rule_ids()
    if path.name.startswith("pass-"):
        assert not found, report.to_text()
    else:
        expected = {rule} | ALSO_EXPECTED.get(f"{rule}/{path.stem}", set())
        assert found == expected, report.to_text()


def test_every_implemented_rule_has_fixtures():
    folders = {p.name for p in FIXTURES.iterdir() if p.is_dir()}
    implemented = {r for r in RULES if r.split("-")[0] in IMPLEMENTED_FAMILIES}
    for rule in sorted(implemented):
        assert rule in folders, f"no fixtures for {rule}"
        names = [p.name for p in (FIXTURES / rule).glob("*.json")]
        assert any(n.startswith("pass-") for n in names), f"{rule} has no pass fixture"
        assert any(n.startswith("fail-") for n in names), f"{rule} has no fail fixture"


def test_findings_carry_paths_and_fixes():
    report = validate(FIXTURES / "LN-03" / "fail-dangling-source.json", rules="LN")
    (finding,) = report.findings
    assert finding.location == "$.itemGroups[0].items[2].origin[0].sourceItems[0].item"
    assert finding.severity == "error" and finding.fix
    data = json.loads(report.to_json())
    assert data["summary"]["errors"] == 1
    assert data["findings"][0]["path"] == finding.location


def test_links_dir_takes_precedence_over_href(tmp_path):
    upstream = json.loads((FIXTURES / "LK-02" / "support-upstream.json").read_text())
    subject = json.loads((FIXTURES / "LK-02" / "fail-href-does-not-resolve.json").read_text())
    (tmp_path / "subject.json").write_text(json.dumps(subject))
    links = tmp_path / "links"
    links.mkdir()
    (links / "anything.json").write_text(json.dumps(upstream))
    assert "LK-02" in validate(tmp_path / "subject.json", rules="LK").rule_ids()
    assert not validate(tmp_path / "subject.json", rules="LK", links_dir=links).rule_ids()


def test_rule_selection():
    path = FIXTURES / "LN-03" / "fail-dangling-source.json"
    assert validate(path, rules="LK").findings == []
    assert validate(path, rules="LN-03").rule_ids() == {"LN-03"}
    with pytest.raises(ValueError):
        validate(path, rules="XX")


# -- RFC 8785 canonical JSON -------------------------------------------------------------

def test_canonical_json_rfc8785_example():
    src = ('{"numbers": [333333333.33333329, 1E30, 4.50, 2e-3, 0.000000000000000000000000001], '
           '"string": "\\u20ac$\\u000F\\u000aA\'\\u0042\\u0022\\u005c\\\\\\"\\/", '
           '"literals": [null, true, false]}')
    expected = ('{"literals":[null,true,false],"numbers":[333333333.3333333,1e+30,4.5,0.002,1e-27],'
                '"string":"€$\\u000f\\nA\'B\\"\\\\\\\\\\"/"}')
    assert canonicalize(json.loads(src)).decode("utf-8") == expected


def test_canonical_json_sorts_by_utf16_code_units():
    keys = {"€": 1, "\r": 2, "דּ": 3, "1": 4, "\U0001F600": 5, "\u0080": 6, "ö": 7}
    assert list(json.loads(canonicalize(keys)).values()) == [2, 4, 6, 7, 1, 5, 3]


@pytest.mark.parametrize("value,text", [
    (0.0, "0"), (-0.0, "0"), (5e-324, "5e-324"), (1.7976931348623157e308, "1.7976931348623157e+308"),
    (9007199254740992, "9007199254740992"), (295147905179352830000, "295147905179352830000"),
    (1e21, "1e+21"), (1e23, "1e+23"), (0.000001, "0.000001"), (1e-7, "1e-7"), (-1.5, "-1.5"),
])
def test_canonical_json_numbers(value, text):
    assert canonicalize(value).decode() == text


def test_checksum_ignores_formatting_and_member_order():
    a = {"b": [1, 2], "a": "x"}
    b = json.loads('{\n  "a": "x",\n  "b": [1, 2.0]\n}')
    assert checksum(a) == checksum(b)
    assert checksum(a).startswith("sha256:") and len(checksum(a)) == 71


# -- command line ------------------------------------------------------------------------

def test_cli_exit_codes(capsys):
    assert main(["validate", str(FIXTURES / "LN-03" / "pass-sources-resolve.json"), "--rules", "LN"]) == 0
    assert main(["validate", str(FIXTURES / "LN-03" / "fail-dangling-source.json"), "--rules", "LN",
                 "--format", "json"]) == 1
    out = capsys.readouterr().out
    assert '"rule": "LN-03"' in out
    assert main(["validate", str(FIXTURES / "no-such-file.json")]) == 2


def test_cli_checksum(capsys):
    path = FIXTURES / "LK-02" / "support-upstream.json"
    assert main(["checksum", str(path)]) == 0
    assert capsys.readouterr().out.split()[0] == checksum(json.loads(path.read_text()))


# -- profile examples --------------------------------------------------------------------

def _examples(valid: bool):
    for path in sorted((ROOT / "profiles").glob("*/examples/*.json")):
        if path.name.startswith("invalid-") != valid:
            yield pytest.param(path, id=f"{path.parent.parent.name}/{path.stem}")


@pytest.mark.parametrize("path", list(_examples(valid=True)))
def test_valid_profile_examples_pass_the_validator(path):
    report = validate(path, fetch=False)
    assert not report.findings, report.to_text()


@pytest.mark.parametrize("path", list(_examples(valid=False)))
def test_invalid_profile_examples_fail_conformance(path):
    report = validate(path, fetch=False)
    assert "CF-02" in report.rule_ids(), report.to_text()
