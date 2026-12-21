# Rule fixtures

One folder per validator rule, named by the rule's id. Any implementation of the DDS
traceability rules can use these fixtures:

- `pass-*.json` raises no finding from the rule's family (LN, LK, MP or CF).
- `fail-*.json` raises the rule and no other rule of its family. One root cause gives one
  finding.
- `support-*.json` is a linked instance that another fixture points at through its `href`.

The LN, LK and MP fixtures are only as complete as their family needs. They are not meant to
conform to a profile. The CF fixtures are built from the CRF profile's
[valid example](../../../profiles/crf/examples/example-crf-vital-signs.json).
`CF-02/pass-two-claims.json` is one instance that holds both an eCRF form and an SDTM dataset,
and claims both the CRF and the Define-XML profiles.

`tests/test_dds_rules.py` runs every fixture against the rule's family.
