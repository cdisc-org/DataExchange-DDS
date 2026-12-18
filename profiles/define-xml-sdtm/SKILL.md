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

When `profile.yaml` changes, update the examples, the rules and this skill in the same pull request.
