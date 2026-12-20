---
name: dds-crf
description: Draft. How to create and check DDS documents that conform to the crf profile.
---

# crf profile skill (draft)

This skill will guide AI agents that create or check DDS documents for the `crf` profile (charter deliverable 6).
It is a placeholder until the profile, its examples and its conformance rules are stable.

## Files

- [`profile.yaml`](profile.yaml): the differential, which says what this profile constrains
- [`snapshot.yaml`](snapshot.yaml): the resolved schema
- [`crf.schema.json`](crf.schema.json): the JSON Schema that documents must validate against
- [`examples/`](examples/): example documents
- [`rules/`](rules/): conformance rules

When `profile.yaml` changes, update the examples, the rules and this skill in the same pull request.
