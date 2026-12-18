# DDS Profiles

Each profile has its own folder. The rules for writing and resolving profiles are in the
[DDS Profiling Specification](../specification/profiling.md) (draft). All profiles are drafts.

| Profile | Base | Folder contents |
| --- | --- | --- |
| [`define-xml`](define-xml/) | DDS model (`model/dds.yaml`) | Differential (`profile.yaml`) with the Define-XML v2.1 constraints shared by SDTM and ADaM |
| [`define-xml-sdtm`](define-xml-sdtm/) | `define-xml` snapshot | Differential, snapshot and JSON Schema for SDTM tabulation datasets |
| [`define-xml-adam`](define-xml-adam/) | `define-xml` snapshot | Differential, snapshot, JSON Schema and [examples](define-xml-adam/examples/) for ADaM datasets, including analysis results metadata |

CRF/aCRF and DTA profiles are planned and will follow the same layout.

## Profile folder layout

| File or folder | Content |
| --- | --- |
| `profile.yaml` | The differential: only what the profile constrains or extends |
| `snapshot.yaml` | The resolved, self-contained schema. Generated, do not edit by hand |
| `<profile>.schema.json` | JSON Schema generated from the snapshot |
| `examples/` | Valid and invalid example instances |

Keep a profile's examples next to its differential, so a change to the profile and the examples it affects are
updated together.

## Resolve a profile

Run from the repository root. A child profile is resolved against its parent's snapshot.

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
