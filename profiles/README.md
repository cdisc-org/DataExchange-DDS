# DDS Profiles

Each profile has its own folder. The rules for writing and resolving profiles are in the
[DDS Profiling Specification](../specification/profiling.md) (draft). All profiles are drafts.

| Profile | Base | Folder contents |
| --- | --- | --- |
| [`define-xml`](define-xml/) | DDS model (`model/dds.yaml`) | Differential, snapshot and JSON Schema with the Define-XML v2.1 constraints shared by SDTM and ADaM |
| [`define-xml-sdtm`](define-xml-sdtm/) | `define-xml` snapshot | Differential, snapshot and JSON Schema for SDTM tabulation datasets |
| [`define-xml-adam`](define-xml-adam/) | `define-xml` snapshot | Differential, snapshot, JSON Schema and [examples](define-xml-adam/examples/) for ADaM datasets, including analysis results metadata |
| [`crf`](crf/) | DDS model (`model/dds.yaml`) | Differential, snapshot, JSON Schema and [examples](crf/examples/) for generating ODM v1.3.2 and v2.0 CRFs and aCRFs |

A DTA profile is planned and will follow the same layout.

Every profile requires a root conformance claim (`MetaDataVersion.profile`) naming the profile's canonical URI with
its version segment, for example `https://cdisc.org/dds/profiles/define-xml/sdtm/1.0`, and requires the instance
to declare its `inputs` and `generation`. An instance that holds several lifecycle stages, such as a tabulation
DDS with eCRF forms and SDTM datasets, claims each profile and is validated against each by strip-and-validate.

## Profile folder layout

| File or folder | Content |
| --- | --- |
| `profile.yaml` | The differential: only what the profile constrains or extends |
| `snapshot.yaml` | The resolved, self-contained schema. Generated, do not edit by hand |
| `<profile>.schema.json` | JSON Schema generated from the snapshot |
| `examples/` | Valid and invalid example instances. Files named `invalid-*` are expected to fail |
| `rules/` | Conformance rules that the JSON Schema cannot express |
| `SKILL.md` | Guidance for AI agents that create or check documents for the profile |

Keep these next to the differential: when `profile.yaml` changes, update the examples, rules and `SKILL.md` in the
same pull request. `make test` checks every example against its profile's JSON Schema and resolves every profile.

## Resolve a profile

`make profiles` regenerates every snapshot and JSON Schema, and `make test` fails when a committed one is stale.
To resolve one profile by hand, run from the repository root. A child profile is resolved against its parent's
snapshot.

```bash
# Parent Define-XML profile against the DDS model
python tools/dds_profile_snapshot.py --base model/dds.yaml \
    --differential profiles/define-xml/profile.yaml \
    --output profiles/define-xml/snapshot.yaml --allow-unversioned-base

# ADaM child profile against the parent snapshot
python tools/dds_profile_snapshot.py --base profiles/define-xml/snapshot.yaml \
    --differential profiles/define-xml-adam/profile.yaml \
    --output profiles/define-xml-adam/snapshot.yaml \
    --json-schema profiles/define-xml-adam/define-xml-adam.schema.json
```
