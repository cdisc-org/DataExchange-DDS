# How to record and check traceability

This article shows how to give a DDS instance end-to-end traceability: lineage from every variable back to
where its data enters the study, links to the instances it builds on, and a record of what it was generated
from. It then shows how to check the result with `dds validate` and read it with `dds trace`.

The rules are in the [DDS Traceability Specification](../specification/traceability.md). Every example here
comes from the [traceability demonstrator](../examples/traceability/README.md): the PrE0102 vital signs eCRF
(`crf.json`) and SDTM VS dataset (`sdtm.json`), as two linked instances.

## Before you start

Install the tools from the repository root:

```bash
pip install -e .          # installs the dds command
dds rules                 # lists the rules dds validate runs
```

Without installing, run `PYTHONPATH=tools python -m dds` in place of `dds`.

## 1. Decide where the instance boundaries go

An instance is a release unit: content that is created, owned, versioned and frozen together. The tools work
the same whatever you choose, so pick what fits your process:

- **A tabulation DDS** holds the eCRF forms and the SDTM datasets in one instance, as the DDE builds today.
  The references between them are local OIDs.
- **An eCRF instance and an SDTM instance**, linked, suit an eCRF that is frozen at go-live or delivered to
  an EDC vendor. The SDTM instance refers to eCRF fields with qualified OIDs (`crf:IT.CRF.SYSBP_VSORRES`).

You can change your mind later: `dds split` and `dds merge` (step 6) move content between the two shapes
without hand-editing a reference.

## 2. Claim the profiles

Put one claim per profile the instance follows on the root:

```json
"profile": ["https://cdisc.org/dds/profiles/define-xml/sdtm/1.0"]
```

A tabulation DDS claims both `https://cdisc.org/dds/profiles/crf/1.0` and
`https://cdisc.org/dds/profiles/define-xml/sdtm/1.0`. `dds validate` checks each claim against the part of
the instance that profile owns.

## 3. Record what the instance was generated from

Declare each input with its version in `inputs`. A file input should carry its checksum. An API source should
carry its `href` and, if it changes in place, when it was `retrieved`.

```json
{
  "OID": "IN.USDM",
  "name": "PrE0102 (NCT01797120) USDM study definition",
  "type": "USDM",
  "version": "4.0",
  "href": "https://github.com/cdisc-org/data-definition-engine/blob/f7b597c/data/protocols/NCT01797120/NCT01797120-latest.json",
  "checksum": "sha256:a0168339e0990bfa6766acd3a123bc3c754904938be175f7a2b54a29d1609f82"
}
```

Record each tool run in `generation`: the tool, its version (and revision, for an unreleased build), the
inputs it used, and the earlier activities it builds on. If an AI agent took part, add `aiAssistance` with
the model, the skill and the role.

```json
{
  "OID": "GEN.DEMO.1",
  "tool": "DataExchange-DDS tools/build_traceability_demo.py",
  "toolVersion": "0.1.0",
  "endedAt": "2026-12-20T00:00:00+00:00",
  "used": ["IN.DDE.CRF", "IN.USDM", "IN.LIB.SDTMIG", "IN.LIB.CDASHIG", "IN.COSMOS", "IN.LIB.CRF"],
  "informedBy": ["GEN.DDE.CRF"]
}
```

When more than one activity contributed, stamp each element with the activities that produced it:
`"generatedBy": ["GEN.DEMO.1"]`. With a single activity you can leave `generatedBy` out.

## 4. Say what each element implements

Give each element an `implements` reference to the external specification element it instantiates. Each
reference names exactly one declared `standard` or `input`; the version comes from that declaration.

```json
"implements": [
  {"uri": "https://library.cdisc.org/api/mdr/sdtmig/3-4/datasets/VS/variables/VSORRES",
   "standard": "STD.SDTMIG", "label": "SDTMIG 3.4 VS.VSORRES"},
  {"uri": "https://library.cdisc.org/api/mdr/specializations/sdtm/datasetspecializations/SYSBP",
   "input": "IN.COSMOS", "label": "SDTM dataset specialization SYSBP"}
]
```

A USDM element is a fragment of the USDM input's `href`, for example `…/NCT01797120-latest.json#Activity_6`
for the form that implements the vital signs activity. An item with a Protocol origin should implement the
USDM element it comes from.

## 5. Write the lineage

Lineage is written on the consumer: each SDTM item names the items it comes from. Nothing upstream lists its
consumers.

**Collected through an eCRF field.** Name the field as the source item. The field itself has a Collected
origin with no source items, and starts the chain.

**Different sources for different tests.** When a variable's source depends on the test, as `VSORRES` does,
put value-level items in a `ValueList` slice of the dataset. Each item has a where clause and its own origin,
and the slice names its parent item with `wasDerivedFrom`:

```json
{"OID": "VL.VS.VSORRES", "type": "ValueList", "wasDerivedFrom": "IT.VS.VSORRES", "items": [
  {"OID": "IT.VS.VSORRES.SYSBP", "name": "VSORRES", "dataType": "integer", "length": 3, "mandatory": false,
   "applicableWhen": ["WC.VS.VSTESTCD.SYSBP"],
   "origin": [{"type": "Collected", "source": "Investigator",
               "sourceItems": [{"item": "crf:IT.CRF.SYSBP_VSORRES"}]}]}
]}
```

**Assigned values.** An Assigned item may name the item whose value decided the assignment. In the
demonstrator, `VSTESTCD.SYSBP` names the systolic blood pressure field.

**Derived values.** Give a Derived item a method, and make its source items the same set of items as the
method's parameters read:

```json
{"OID": "IT.VS.VSSTRESN", "method": "MT.VS.VSSTRESN",
 "origin": [{"type": "Derived", "source": "Sponsor", "sourceItems": [
   {"item": "IT.VS.VSORRES"}, {"item": "IT.VS.VSORRESU"}, {"item": "IT.VS.VSTESTCD"}]}]}
```

```json
{"OID": "MT.VS.VSSTRESN", "name": "Algorithm to derive VS.VSSTRESN", "type": "Computation",
 "description": "Numeric result in standard units: VSORRES converted from VSORRESU to the standard unit of VSTESTCD.",
 "signature": {"parameters": [
   {"OID": "PA.VS.VSSTRESN.VSORRES", "name": "VSORRES", "items": ["IT.VS.VSORRES"]},
   {"OID": "PA.VS.VSSTRESN.VSORRESU", "name": "VSORRESU", "items": ["IT.VS.VSORRESU"]},
   {"OID": "PA.VS.VSSTRESN.VSTESTCD", "name": "VSTESTCD", "items": ["IT.VS.VSTESTCD"]}]}}
```

**Where every chain must end.** Following source items back from any item must always end at an item with no
source items and an origin of type Collected, Assigned, Protocol or Not Available. A Predecessor item names
exactly one source and has no method. An Other origin never completes a chain, and must cite a document.

**eCRF targets.** On the eCRF side, `crfSdtmTarget` keeps the aCRF annotation and the SDTM variable names. It
must agree with the source items on the SDTM side (LN-11). A variable that the annotation uses only in its
condition, such as `VSTESTCD` in `VSORRES when VSTESTCD = SYSBP`, does not need a source item back to the
field. An eCRF instance of its own must not name SDTM item OIDs.

## 6. Link the instances

To refer to another instance, declare it in `linkedInstances`, pinned by version and checksum:

```json
"linkedInstances": [{
  "OID": "crf",
  "fileOID": "ODM.DDS.PRE0102.CRF",
  "version": "1.0.0",
  "href": "crf.json",
  "checksum": "sha256:386e1c3f59dd1dbd1f6ab72f05807415007c7d950b290f77d2ba536af017d426",
  "profile": ["https://cdisc.org/dds/profiles/crf/1.0"]
}]
```

`dds checksum crf.json` prints the checksum to pin. It is the SHA-256 of the instance's canonical JSON, so
reformatting the file does not change it, but any change of content does, `creationDateTime` included. When
the linked instance changes, update `version` and `checksum`, then validate again to see what the change
affects.

You can produce linked instances from a tabulation DDS, and put them back together:

```bash
dds split tabulation.json --stage crf --prefix crf -u crf.json -d sdtm.json --file-oid ODM.DDS.PRE0102.CRF
dds merge sdtm.json -o tabulation.json
```

`split` copies the definitions both sides use, prefixes the references that now cross the boundary, removes
the eCRF side's references to SDTM items, and pins the new instance. `merge` reverses it and reports any OID
that two instances define differently.

## 7. Validate

```bash
dds validate crf.json sdtm.json
```

Linked instances are found at their `href`, relative to the instance that declares them. Use `--links DIR` to
find them in a local folder instead (by `fileOID` and `version`), and `--offline` to never fetch a URL.
`--format json` gives a report for tools, and `--rules LN,LK` runs only some families.

`dds validate` exits with 1 if there is any error, which makes it a build gate. Each finding names the rule,
the instance, the JSON path to the problem and a suggested fix. One problem gives one finding: a missing
source is reported where it is missing (LN-03), not again at every chain that runs through it.

| Finding | Usual cause | Fix |
|---|---|---|
| LN-01 | A Derived item has no method | Add the method, or correct the origin type |
| LN-02 | A Derived item without source items, or a Predecessor without exactly one | Name the source items |
| LN-03 | A source item points at an OID that does not exist | Correct the OID; check the linked instance's version |
| LN-05 | A chain ends at an item that cannot start one, such as a Derived item with no sources | Give that item its sources, or the origin type that starts its chain |
| LN-06 | Items source each other | Break the cycle |
| LN-07 | A method's parameters and the item's source items differ | Make them the same set |
| LN-10 | A variable has several Collected sources and no value list | Add value-level items with where clauses |
| LN-11 | An eCRF target and the SDTM source items disagree | Add the missing source item, or correct `crfSdtmTarget` |
| LK-01 | A qualified OID's prefix is not declared | Declare the linked instance, or correct the prefix |
| LK-02 | A linked instance cannot be found, or its version or checksum does not match | Fix `href`, or re-pin with `dds checksum` |
| MP-01 | `implements` names an undeclared standard or input | Declare it, or correct the reference |
| MP-02 | A standard or input has no version | Add the version |
| MP-04 | A generation activity lacks its tool, version or inputs | Complete the activity |
| CF-01 | The root has no versioned profile claim | Add the claim |
| CF-02 | The instance does not conform to a profile it claims | Fix the element at the path given, or the claim |

The demonstrator's [`broken`](../examples/traceability/broken/) folder has one instance for each of the common
failures. Run `dds validate` on them to see each finding.

## 8. Trace

```bash
dds trace sdtm.json IT.VS.VSSTRESN                      # back to where the data enters
dds trace sdtm.json IT.VS.VSORRES.SYSBP --no-provenance # lineage only
dds trace crf.json IT.CRF.SYSBP_VSORRES --direction down --links .   # what this field feeds
dds trace sdtm.json crf:IG.CON.SYSBP_DENORMALIZED       # what an item group implements, and who made it
dds trace sdtm.json --all                               # every item, with whether its chain is complete
dds trace sdtm.json IT.VS.VSDTC --format mermaid        # a diagram for review
```

`--depth N` collapses the tree below N levels. `--format json` gives the full record for tools. `dds trace`
exits with 1 when a traced chain is incomplete, so `dds trace sdtm.json --all` also works as a build gate.

## 9. Run it in CI

Validate every instance on every change, and trace them all:

```bash
dds validate --links instances/ instances/*.json
dds trace instances/sdtm.json --all --links instances/
```

This repository does the same for its own examples with `make validate-instances` and `make traceability`.
