# Conformance rules: crf

Conformance rules for the `crf` profile go in this folder. Rules check what the JSON Schema cannot, such as
cross-references and value dependencies.

The DDS traceability rules include one CRF-specific rule, **LN-11**, which compares each CRF item's
`crfSdtmTarget` with the source items recorded on the SDTM side: by OID when the eCRF and the SDTM datasets share
an instance, and by variable name and where clause across linked instances. `dds validate` runs it, with the other
traceability rules (see [tools/dds](../../../tools/dds/README.md)). A variable that appears only in the
annotation's condition, such as `VSTESTCD` in `VSORRES when VSTESTCD = SYSBP`, need not be sourced from the field.
The traceability demonstrator in [`examples/traceability`](../../../examples/traceability/README.md) shows LN-11
across linked instances. Rules not yet implemented anywhere:

- a `CDASHIG` standard is declared (the DDE's hand-written schema checked this with `contains`);
- every `StudyEvent.itemGroups` entry is the OID of a Form item group;
- `unitsItem` names an item in the same Concept group.

When `profile.yaml` changes, review these rules, the [examples](../examples/) and the [`SKILL.md`](../SKILL.md)
in the same pull request.
