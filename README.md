# CDISC Data Definition Specification (DDS)

![under development](https://img.shields.io/badge/under-development-blue)
![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)
![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)

This repository contains the model for the CDISC **Data Definition Specification (DDS)**, a machine-readable
data contract for the metadata that drives automation in clinical research data pipelines. DDS is developed as
part of the [CDISC 360i Program](https://github.com/cdisc-org/360i).

📖 **Model documentation:** [cdisc-org.github.io/DataExchange-DDS](https://cdisc-org.github.io/DataExchange-DDS/)

## What is DDS?

DDS is a structured, version-controlled specification for generating, transforming, and exchanging
CDISC-compliant clinical research data. Expressed as a [LinkML](https://linkml.io/) model and delivered in JSON,
DDS defines the schema, semantics, constraints, and declarative transformations required to create or expose
standardized datasets.

DDS explicitly describes **both source and target datasets, and the logic required to produce one from the
other**. It does not contain the data itself, but it may reference existing datasets or systems — enabling data
virtualization and the dynamic generation of data views without physically moving or transforming data upfront.

The model complements CDISC USDM, ODM, and Dataset-JSON, and carries semantic mappings that let it act as a
Rosetta Stone across SDMX, FHIR, OMOP, RDF, and CDISC representations.

### Objective

Incrementally develop DDS into a published, machine-readable CDISC data exchange standard for the metadata
needed to describe datasets and transformations. CDISC will implement and release DDS incrementally, inviting
developers to apply the model in order to test and improve it. Development is guided by profiles that target a
prioritized set of use cases.

## DDS Profiles (DDS-P)

Implementations typically use a **DDS Profile (DDS-P)** that targets a specific use case. A profile carves a
use-case-specific, machine-readable slice out of the base model. It:

- tightens cardinality,
- narrows value sets,
- prunes irrelevant classes,
- fixes values where the use case demands them, and
- adds declared extensions where necessary.

Implementers build against the profile - smaller, stricter, and unambiguous - rather than against the full DDS
model. Profiles will be normative, published as a required component of DDS Implementation Guides (DDS-IG), and
may be further extended or constrained to meet specific research needs. Accompanying `SKILL.md` files will guide
generative AI agents in implementing DDS-based solutions.

A profile is authored as a sparse **differential** LinkML schema (`profile.yaml`) and resolved into a
self-contained **snapshot** (`snapshot.yaml`) from which a JSON Schema is generated. Profiles can be layered: a
child profile uses its parent's snapshot as its base and may only tighten it further. The rules are set out in the
[DDS Profiling Specification](specification/profiling.md) (draft), and
[`tools/dds_profile_snapshot.py`](tools/dds_profile_snapshot.py) is the reference resolver.

### Profiles in this repository

All profiles are drafts.

| Profile | Base | Contents |
|---------|------|----------|
| [`define-xml`](profiles/define-xml/profile.yaml) | DDS model | Common Define-XML v2.1 constraints shared by the SDTM and ADaM profiles |
| [`define-xml-sdtm`](profiles/define-xml-sdtm/) | `define-xml` | SDTM tabulation datasets: differential, snapshot and JSON Schema |
| [`define-xml-adam`](profiles/define-xml-adam/) | `define-xml` | ADaM analysis datasets, including analysis results metadata: differential, snapshot and JSON Schema |
| [`crf`](profiles/crf/) | DDS model | ODM v1.3.2 and v2.0 CRF and aCRF generation: differential, snapshot and JSON Schema |

[`profiles/define-xml-adam/examples/example-adsl-minimal.json`](profiles/define-xml-adam/examples/example-adsl-minimal.json) is a minimal ADaM example instance.
The DTA profile is planned (see [Roadmap](#roadmap)).

## Use Cases

The prioritized use cases guiding model development are listed in the table below. The top 3 use cases are targeted
for the DDS v0.1.0 release, together with a plan for provenance/traceability.

| # | Use Case | Description |
|---|----------|-------------|
| 1 | **Define-XML** | Metadata needed to generate Define-XML specifications as a regulatory submission artifact. SDTM Define-XML generation is complete under 360i. |
| 2 | **CRF / aCRF** | Metadata needed to generate CRFs and aCRFs in ODM v1.3.2 and ODM v2.0. |
| 3 | **Data Transfer Agreement** | Metadata supporting the new Data Transfer Agreement (DTA) model, including transformation of source DTA data into SDTM or other targets. |
| 4 | **Raw → SDTM conversions** | Source datasets, target datasets, and the methods needed to transform source into target. |
| 5 | **Pipeline automation** | Metadata needed to automate an end-to-end research data pipeline. |
| 6 | **ODM metadata** | Metadata supported by ODM v2.0 beyond basic CRF representation, covering hierarchical and tabular datasets. |
| 7 | **End-to-end traceability** | Lineage sufficient to represent traceability in a manner that supports regulatory review. |
| 8 | **RWD interoperability** | Data exchange with real-world data standards such as FHIR and OMOP. |

Some use cases map 1:1 to a profile, some group together into a single profile, and others — traceability, for
example — are features expressed across profiles. Provenance/traceability has been identified as a key feature for DDS 
given that generative AI will be used to load the DDS as well as to drive automation using the DDS metadata.

Secondary use cases are outside the initial project scope but may be included in a future release. They include Biomedical Concept conversion, BC registry/MDR,
SDTM→ADaM and ADaM→ARD metaprogramming, analysis dimensions and groupings in Analysis Results Data, impact
analysis visualization, and dataset specializations with surrogates.

## Deliverables

| # | Deliverable | Description                                                      |
|---|-------------|------------------------------------------------------------------|
| 1 | **Specification** | Normative DDS standard specification in Markdown                 |
| 2 | **Model and Schema** | DDS model in LinkML plus the generated DDS JSON Schema           |
| 3 | **User Guide** | How to implement DDS and profiles; a living document             |
| 4 | **Profiles** | Three initial profiles: Define-XML, CRF/aCRF, DTA                |
| 5 | **Examples** | Profile example files in this repository                         |
| 6 | **Skills** | `SKILL.md` files to guide DDS-P implementations by generative AI |

## Repository Layout

| Path                                       | Contents                                                                  |
|--------------------------------------------|---------------------------------------------------------------------------|
| `model/dds.yaml`                           | The DDS LinkML model, the single source of truth                          |
| `model/examples/`                          | Example instances for parts of the model (currently ODM v2.0 methods)     |
| `profiles/`                                | DDS profiles, one folder each (differential, snapshot, schema, examples, rules, `SKILL.md`) |
| `docs/`                                    | MkDocs site source: generated by `make docs`, except `Versioning.md` and `js/` |
| `generated/`                               | Build output (JSON Schema, Pydantic models); created by `make setup`, not committed |
| `specification/`                           | Normative specification text: the DDS Profiling and Traceability Specifications |
| `user-guide/`                              | User Guide articles (non-normative), including how to record and check traceability |
| `examples/traceability/`                   | The traceability demonstrator: linked eCRF and SDTM instances, and broken copies that each raise one rule |
| `skills/`                                  | `SKILL.md` files for AI agents, starting with the DDS traceability skill  |
| `tools/`                                   | Tooling: the profile snapshot resolver, and the `dds` traceability tools (`validate`, `trace`, `split`, `merge`) |
| `tests/`                                   | Example validation, profile resolution and traceability rule checks, run by `make test` and CI |
| `project/`                                 | Project charter, milestones and slide decks                               |
| `archive/`                                 | Archive of the original [define-json](https://github.com/TeMeta/define-json) work, to be removed later |

Day-to-day work is merged into the `dev` branch and promoted to `main` from there.

## Getting Started

Prerequisites: Python 3.12 and `make`.

```bash
git clone https://github.com/cdisc-org/DataExchange-DDS.git
cd DataExchange-DDS

python -m venv .venv
source .venv/bin/activate

make setup    # installs requirements.txt and creates the generated/ folder
```

Run `make help` to list all targets.

### Validate the model

```bash
make check-syntax    # YAML syntax check
make validate        # Load the schema with the LinkML SchemaView
make lint            # yamllint style check
make linkml-lint     # LinkML schema linter
make test            # Validate the examples and resolve every profile
```

### Generate artifacts

```bash
make generate-json-schema   # -> generated/dds-json-schema.json
make generate-pydantic      # -> generated/dds.py
```

The examples in [`model/examples/methods/`](model/examples/methods/README.md) can be checked against the
generated JSON Schema with the script in that folder's README.

### Resolve a profile

`make profiles` regenerates every profile snapshot and JSON Schema; `make test` fails if a committed one is stale.
The resolver merges a differential onto its base and can write the profile's JSON Schema in the same step. A child
profile is resolved against its parent's snapshot.

```bash
# Parent Define-XML profile against the DDS model
python tools/dds_profile_snapshot.py --base model/dds.yaml \
    --differential profiles/define-xml/profile.yaml \
    --output profiles/define-xml/snapshot.yaml --allow-unversioned-base

# SDTM child profile against the parent snapshot
python tools/dds_profile_snapshot.py --base profiles/define-xml/snapshot.yaml \
    --differential profiles/define-xml-sdtm/profile.yaml \
    --output profiles/define-xml-sdtm/snapshot.yaml \
    --json-schema profiles/define-xml-sdtm/define-xml-sdtm.schema.json
```

`--allow-unversioned-base` is needed for now because `model/dds.yaml` does not yet declare a `version`, while the
profiles pin `baseVersion: "1.0.0"`.

### Check traceability

`dds` validates the lineage, links, provenance and profile conformance of DDS instances, and traces any item
back to where its data enters the study. See the [how-to](user-guide/traceability.md) and
[`tools/dds`](tools/dds/README.md).

```bash
make validate-instances   # dds validate on every profile example
make traceability         # validate and trace the demonstrator, and run its acceptance tests
PYTHONPATH=tools python -m dds trace examples/traceability/sdtm.json IT.VS.VSSTRESN
```

### Build the documentation

```bash
make docs          # Generate LinkML class/slot/enum docs into docs/
make docs-serve    # Serve the site locally at http://127.0.0.1:8000
make docs-build    # Build the static site into site/
```

Pushes to `main` that touch `docs/` or `mkdocs.yml` publish the site to GitHub Pages automatically. Changes to
`model/dds.yaml` on `main` are also copied to the
[Data Definition Engine](https://github.com/cdisc-org/data-definition-engine) repository.

## Project Status

DDS is in the early stages of development. The model is pre-release and evolving during Phase 2 of the CDISC 360i
Program, so expect rough edges, exploratory work, and breaking changes between iterations. Nothing here
should be treated as a published CDISC standard yet.

Recent changes to the model include ODM v2.0 method content (`MethodSignature`, `ExternalCodeLib`, `orderNumber`,
the exactly-one-body rule on `FormalExpression`, `SourceItem.parameter` and ISO 8601 `DataType` values), the
first draft profiles for Define-XML (SDTM and ADaM), the CRF base-model additions and the CRF profile, and the
traceability model: linked instances, a root conformance claim, and metadata provenance (`inputs`, `generation`,
`implements`, `generatedBy`), with the `dds` validator and trace tools, the Traceability Specification, and a
demonstrator built from the CDISC 360i DDE vital signs form.

This project is provided "as is" without any warranty or guarantee of suitability for any particular purpose.

### Roadmap

The goal is to release DDS v0.1.0 as a draft standard in development for the CDISC EU Interchange on May 7, 2027.
See [DDS High-Level Milestones and Timeline](project/milestones.md) for details.

| Milestone | Target |
|-----------|--------|
| Traceability plan | End of November 2026 |
| Define-XML profile | End of 2026 |
| CRF and DTA profiles | End of January 2027 |
| Specification, model, schemas and examples | End of March 2027 |
| User Guide | End of April 2027 |
| DDS v0.1.0 release | May 7, 2027 |

## Related Projects

- [Data Definition Engine](https://github.com/cdisc-org/data-definition-engine) — tooling built on the DDS model
- [CDISC 360i Program](https://github.com/cdisc-org/360i) — the program DDS is part of
- [DDS project board](https://github.com/orgs/cdisc-org/projects/24) — planned and in-flight work
- [Project charter](project/charter.md) — objective, scope, deliverables and assumptions
- [define-json](https://github.com/TeMeta/define-json) — the original work by Jeremy Teoh that DDS is based on

## Contributing

Contribution is very welcome. When you contribute to this repository you do so under the licenses below. Please
see [Contributing](CONTRIBUTING.md) for details. All
contributions must adhere to the [Code of Conduct](CODE_OF_CONDUCT.md).

## License

### Code & Scripts

Code and scripts use the [MIT](http://www.opensource.org/licenses/MIT "The MIT License | Open Source Initiative")
license (see [`LICENSE`](LICENSE.md)).

### Content

Content files such as documentation and minutes are released under
[CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/). This does not include trademark permissions.

## Re-use

When you re-use the source, keep or copy the license information in the source code files as well. When you
re-use the source in proprietary software or distribute binaries (derived or underived), additionally copy the
license text into a third-party-licenses file or similar.

When you want to re-use and refer to the content, please do so like the following:

> Content based on [Data Definition Specification (GitHub)](https://github.com/cdisc-org/DataExchange-DDS) used
> under the [CC-BY-4.0](https://creativecommons.org/licenses/by/4.0/) license.
