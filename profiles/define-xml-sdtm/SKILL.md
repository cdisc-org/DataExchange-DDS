---
name: dds-define-xml-sdtm
description: Draft. How to create and check DDS documents that conform to the define-xml-sdtm profile.
---

# define-xml-sdtm profile skill (draft)

This skill will guide AI agents that create or check DDS documents for the `define-xml-sdtm` profile (charter deliverable 6).
It is a placeholder until the profile, its examples and its conformance rules are stable.

## Files

- [`profile.yaml`](profile.yaml): the differential, which says what this profile constrains
- [`snapshot.yaml`](snapshot.yaml): the resolved schema
- [`define-xml-sdtm.schema.json`](define-xml-sdtm.schema.json): the JSON Schema that documents must validate against
- [`examples/`](examples/): example documents
- [`rules/`](rules/): conformance rules

## Traceability

Every document for this profile records its inputs, generation activities, `implements` references and
lineage, and claims the profile on its root. Follow the
[DDS traceability skill](../../skills/dds-traceability/SKILL.md) as you write, and run `dds validate` before
handing back.

When `profile.yaml` changes, update the examples, the rules and this skill in the same pull request.
