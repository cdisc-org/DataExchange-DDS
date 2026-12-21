# Examples: crf

| File | Expected | Shows |
| --- | --- | --- |
| `example-crf-vital-signs.json` | valid | One Vital Signs form with one Concept group (systolic blood pressure), adapted from the CDISC 360i DDE CRF fixture. The form, the Concept group, a field and a study event each carry `implements` references to a declared input or standard, which replace the retired `crfActivityRef` and `crfSpecializationRef` extensions. |
| `invalid-item-without-question-or-prompt.json` | invalid | The same document with a field that shows neither a question nor a prompt. |

The complete vital signs form, linked from the SDTM VS dataset with lineage from every SDTM variable back to its
fields, is the traceability demonstrator in [`examples/traceability`](../../../examples/traceability/README.md).

Name files that are expected to fail validation with an `invalid-` prefix, so the tests in `tests/` know which
result to expect.
