# Traceability demonstrator

This folder holds the eCRF and SDTM vital signs metadata of study PrE0102 (NCT01797120) as two
linked DDS instances, with lineage from every SDTM variable back to the eCRF fields it comes
from. It is the v1.0 demonstrator of DDS traceability: the validator rules, linked instances,
metadata provenance and the trace command all run on it.

| File | What it is |
|---|---|
| [`crf.json`](crf.json) | The eCRF: the VITAL SIGNS form (systolic and diastolic blood pressure, heart rate, temperature, weight, height), claiming the CRF profile |
| [`sdtm.json`](sdtm.json) | The SDTM VS dataset, with value lists for the tests on the form, claiming the Define-XML SDTM profile, and linking `crf.json` as `crf`, pinned by version and checksum |
| [`broken/`](broken/) | Copies of `sdtm.json` that each break one thing, and each raise exactly one rule |

## Try it

From the repository root (or use `dds` after `pip install -e .`):

```bash
DDS="env PYTHONPATH=tools python -m dds"
$DDS validate examples/traceability/crf.json examples/traceability/sdtm.json
$DDS trace examples/traceability/sdtm.json IT.VS.VSSTRESN
$DDS trace examples/traceability/sdtm.json --all
$DDS trace examples/traceability/crf.json IT.CRF.SYSBP_VSORRES --direction down --links examples/traceability
$DDS trace examples/traceability/sdtm.json crf:IG.CON.SYSBP_DENORMALIZED --format json
$DDS trace examples/traceability/sdtm.json IT.VS.VSDTC --format mermaid
$DDS merge examples/traceability/sdtm.json -o merged.json && $DDS validate merged.json
```

`make traceability` runs these checks, and `tests/test_traceability_demo.py` asserts them.

## What it shows

**SDTM variables trace back to the eCRF fields they came from.** Each trace ends at a field in
`crf.json`, or at an SDTM item whose origin starts a chain:

| SDTM variable | Trace |
|---|---|
| `VSORRES` (value list: SYSBP, DIABP, HR, TEMP, WEIGHT, HEIGHT) | each value-level item ← `crf:IT.CRF.<TEST>_VSORRES`, Collected |
| `VSORRESU` (value list) | ← `crf:IT.CRF.<TEST>_VSORRESU`. The units printed on the form for SYSBP, DIABP and HR end at the field's Protocol origin, and the SDTM items are Assigned |
| `VSPOS`, `VSLOC`, `VSLAT` (value lists) | ← the matching `crf:IT.CRF.<TEST>_VSPOS`, `_VSLOC`, `_VSLAT` fields |
| `VSDTC` | ← `crf:IT.CRF.VSDAT`, Collected |
| `VSTESTCD`, `VSTEST` (value lists) | Assigned. `VSTESTCD.<TEST>` is sourced from the result field, which implies the test. `VSTEST.<TEST>` is sourced from the fields whose targets name it: the result and unit fields. Both implement the test's SDTM dataset specialization |
| `VSSTRESN`, `VSSTRESC` | Derived by `MT.VS.VSSTRESN` and `MT.VS.VSSTRESC` from `VSORRES`, `VSORRESU` and `VSTESTCD`, down to the CRF fields |
| `VSSEQ` | Derived by `MT.VS.VSSEQ` from `USUBJID`, `VSTESTCD` and `VSDTC`. It ends at the Assigned `USUBJID` and at the CRF fields |

**The validator flags deliberately broken chains.** Each fixture in `broken/` raises exactly
one finding:

| Fixture | Breakage | Rule |
|---|---|---|
| `dangling-source.json` | `crf:IT.CRF.SYSBP_VSORRESX` does not exist in the eCRF instance | LN-03 |
| `derived-no-method.json` | `VSSTRESN` loses its method | LN-01 |
| `predecessor-no-source.json` | `VISITNUM` has a Predecessor origin with no source item | LN-02 |
| `chain-ends-derived.json` | `VSORRES.SYSBP`'s source resolves to a Derived field with no sources (in `broken/support/crf-ends-derived.json`) | LN-05 |
| `cycle.json` | `VSSTRESN` and `VSSTRESC` read each other | LN-06 |
| `undeclared-prefix.json` | `edc:IT.CRF.VSDAT`, with no `edc` linked instance | LK-01 |
| `stale-pin.json` | The declared checksum no longer matches `crf.json` | LK-02 |
| `undeclared-standard.json` | `implements` names `STD.SDTMIG33`, which is not declared | MP-01 |
| `unversioned-input.json` | `IN.USDM` has no version | MP-02 |
| `no-claim.json` | No root profile claim | CF-01 |

**The instances record their inputs, and elements resolve to what they implement.** Both
instances declare their inputs with versions. Each input is listed below:

| Input | Version | Notes |
|---|---|---|
| `IN.USDM`: the PrE0102 USDM study definition | 4.0 | DDE revision f7b597c, with its sha256 checksum |
| `IN.LIB.SDTMIG`, `IN.LIB.CDASHIG` | 3.4, 2.3 | CDISC Library |
| `IN.CT.SDTM`, `IN.CT.CDASH` | 2026-03-27 | CDISC/NCI CT packages |
| `IN.LIB.CRF`: CRF specializations | 2025-12-31 | the package date the DDE recorded |
| `IN.COSMOS`: biomedical concepts and SDTM dataset specializations | v2 | the COSMoS API version (see the gaps below) |
| `IN.DDE.CRF`: the DDE fixture | 7559127 | the DDE revision, with its sha256 checksum |

There are two generation activities. The DDE CRF loader wrote the fixture (`GEN.DDE.CRF`, tool
version `unreleased`, revision 7559127). The build script added the provenance and the lineage
(`GEN.DEMO.1`, informed by the first). Elements say which activities produced them, with
`generatedBy`. Each element's `implements` names a declared standard or input:

- the form implements USDM `Activity_6`;
- each concept group implements its CRF specialization, COSMoS biomedical concept and SDTM
  dataset specialization, and its USDM biomedical concept;
- each field implements its CDASHIG field and its USDM biomedical concept property;
- each SDTM variable implements its SDTMIG variable.

**Merged into one tabulation instance**, with `dds merge`, the two pass `dds validate`, and every
SDTM item has the same trace.

## How it was built

[`tools/build_traceability_demo.py`](../../tools/build_traceability_demo.py) builds every file
here from two files in the CDISC 360i data-definition-engine (DDE) repository:

- the CRF generator's test fixture `src/generators/crf/tests/fixtures/dds-360i-crf.json` at
  revision 7559127. It is one instance holding the vital signs form and the SDTM VS dataset, and
  the source of `crf.json` and `sdtm.json`;
- the study's USDM file `data/protocols/NCT01797120/NCT01797120-latest.json` at revision
  f7b597c. This is the latest revision whose ids (`Activity_6`, `BiomedicalConcept_7`, and so on)
  the fixture uses. Later revisions renumbered some of the concepts: systolic blood pressure is
  `BiomedicalConcept_130` at revision c4e7aac.

```bash
make traceability-demo DDE_REPO=../data-definition-engine
```

The build is deterministic. `tests/test_traceability_demo.py::test_build_is_reproducible`
rebuilds the files and compares them with these, when `DDE_REPO` is set.

The build does what the DDE loaders and linker are to do. Their work is described in the
traceability plan (sections 6 and 11) and the DDE handoff note.

1. **Normalize to the DDS CRF profile.**
   - `implements` references replace the retired `crfActivityRef` and `crfSpecializationRef`.
   - Code list item codings, written as one-element lists, become single objects.
   - `null` link items and the `SDTMItemOIDs` aliases are dropped. The aliases are forward
     references in text, which an eCRF instance on its own must not make.
   - The annotated CRF reference becomes the single object the Define-XML profile expects.
   - The study events lose their inline `occurrence` timing, which the model has no place for
     (see the gaps below).
   - The CBC form is left out, because the fixture has no SDTM dataset for it.
2. **Record provenance**: the inputs, the generation activities, and an `implements` reference
   on each element. The CDASH code lists name the CDASH CT standard.
3. **Write the backward lineage, as the linker would.**
   - Each CRF field names the SDTM variables it targets (`crfSdtmTarget`), and its concept group
     names the test.
   - A target with a `when VSTESTCD = <test>` condition becomes a value-level item with a where
     clause, and the field becomes its source item. The condition variable `VSTESTCD` is
     sourced from the result field.
   - The derived variables get methods whose parameters read exactly their source items.
4. **Split** the result into `crf.json` and `sdtm.json` with `dds split`, and **write the broken
   fixtures**.

The build also gives values the fixture lacks but the Define-XML SDTM profile requires:
the lengths of `STUDYID`, `DOMAIN`, `USUBJID`, `VSSEQ`, `VSTESTCD`, `VSTEST`, `VSPOS`, `VSLOC`,
`VSLAT`, `VSLOBXFL` and `VISITNUM`. They come from SDTMIG limits, the CRF fields' lengths, or
the study identifier. The method descriptions are the build's.

## Gaps

- **COSMoS version.** The DDE requests the latest SDTM dataset specialization through COSMoS
  API v2 and records no package date, so `IN.COSMOS` carries the API version.
- **SDTM code lists.** The VS items reference `CL.VSTESTCD`, `CL.VSTEST`, `CL.POSITION`,
  `CL.VSRESU`, `CL.LOC`, `CL.LAT` and `CL.NY`, which the fixture does not define, so `sdtm.json`
  does not either. No v1.0 rule checks code list references.
- **Study event timing.** The fixture writes `StudyEvent.occurrence.timing` as an inline object.
  The model's `NominalOccurrence.timing` is a reference to a `Timing`, and nothing in an
  instance holds `Timing` definitions. The build drops `occurrence`. Either the model inlines
  the timing, or it adds a home for timings.
- **Fixture concept properties.** Most of the fixture's field-level `conceptProperty` values
  name systolic blood pressure's properties, whatever the test. For example, `DIABP_VSORRES` has
  property 252, which belongs to systolic blood pressure, and `VSDAT` has 251, which belongs to
  the ECOG performance status concept. The build leaves them as they are. The fields' USDM
  `implements` references use the correct property of each test's concept.
