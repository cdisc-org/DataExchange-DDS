# dds: traceability tools for DDS instances

The `dds` package validates and traces DDS instances: the lineage of every item, the links
between instances, the provenance of the metadata, and conformance to the profiles an instance
claims. The rules it runs are defined in the
[DDS Traceability Specification](../../specification/traceability.md). Each rule has an id
(`LN-03`), a severity, and fixtures in [`tests/fixtures/rules`](../../tests/fixtures/rules/).

## Running it

From the repository root, without installing:

```bash
PYTHONPATH=tools python -m dds validate profiles/define-xml-adam/examples/example-adsl-minimal.json
```

Or install it (`pip install -e .`) and use the `dds` command:

```bash
dds validate INSTANCE... [--links DIR] [--rules LN,LK,MP,CF] [--format text|json] [--offline]
                         [--profiles DIR] [--profile-schema URI=PATH]
dds trace INSTANCE OID [--links DIR] [--direction up|down] [--depth N]
                       [--no-provenance] [--format text|json|mermaid]
dds trace INSTANCE --all [--links DIR] [--format text|json]
dds split INSTANCE (--stage crf|define | --groups OIDS) --prefix P -u UPSTREAM -d DOWNSTREAM
                   [--file-oid F] [--version V] [--href H]
dds merge INSTANCE [--links DIR] [--prefix P]... -o OUTPUT
dds checksum INSTANCE...      # the sha256 pin for LinkedInstance.checksum (RFC 8785 JCS)
dds rules                     # the rule catalogue
```

`trace` follows an item's lineage up to the items its chains start at, or, with
`--direction down`, to everything built from it, across the linked set and every instance in
`--links`. It exits with 1 when a traced chain is not complete. `--all` traces every item, as
Trace-XML's every-variable report does. `split` moves item groups into a new instance that what
remains links to, pinned by version and checksum. `merge` puts linked instances back into the
instance that links them. Splitting and merging back gives the original instance, except for
`crfSdtmTarget.items`: an upstream instance never points downstream, so split drops them.

The traceability demonstrator in [`examples/traceability`](../../examples/traceability/README.md)
is a linked eCRF and SDTM pair to try these on: `make traceability` validates it, traces every
item and runs its acceptance tests.

`validate` exits with 0 when there are no errors, 1 when there are, and 2 when an instance
cannot be read. Warnings do not change the exit code.

Linked instances are looked up in `--links DIR` first (matched by `fileOID` and `version`),
then at their `href`, relative to the instance that declares them. Claimed profiles are looked
up in `profiles/*/` (their `profile.yaml` id and version, and the generated `*.schema.json`).

## Library use

```python
from dds import validate

report = validate("profiles/define-xml-adam/examples/example-adsl-minimal.json")
for finding in report.findings:
    print(finding.rule, finding.severity, finding.location, finding.message)
```

## Modules

| Module | What it does |
|---|---|
| `canonical.py` | RFC 8785 canonical JSON and `sha256:` checksums |
| `instance.py` | Loads one instance and indexes its items, groups, methods, value lists and links, with JSON paths |
| `links.py` | Loads linked instances transitively, checks pins (LK-02) and cycles (LK-03), and resolves `prefix:OID` references |
| `graph.py` | The lineage graph: source, value-level and method edges, shared by the validator and the trace command |
| `trace.py` | The trace command: trace records, and text, JSON and Mermaid output |
| `regroup.py` | `split` and `merge` |
| `rules/lineage.py` | LN-01 to LN-13 |
| `rules/linking.py` | LK-01 to LK-05 |
| `rules/provenance.py` | MP-01 to MP-06 |
| `rules/conformance.py` | CF-01 and CF-02, with strip-and-validate views for instances that claim several profiles |
| `profiles.py` | The profile registry and the views |
| `findings.py` | The rule catalogue, findings and reports |
| `validate.py`, `cli.py` | The library entry point and the command line |

## One root cause, one finding

A finding is reported once, where its cause is. A chain is not reported as incomplete (LN-05)
when the reason is a missing or unresolved source item (LN-02, LN-03, LK-01, LK-02), a cycle
(LN-06), or a Derived item without a method (LN-01). A schema error (CF-02) on an element that
already has a lineage or linking finding is not reported again. The same schema error repeated
over many elements is reported once, with a count. Rules that check one element at a time
apply to the instance being validated. Rules that check chains follow them into linked
instances.
