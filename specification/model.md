# DDS Model Specification

**The normative description of the Data Definition Specification (DDS) base model**

| | |
|---|---|
| Status | Outline, chapters to be drafted |
| Version | 0.1.0 |
| Base model | Data Definition Specification (DDS), LinkML representation (`https://cdisc.org/dds`), [`model/dds.yaml`](../model/dds.yaml) |
| Repository | https://github.com/cdisc-org/DataExchange-DDS |

---

This chapter describes the classes, slots and enumerations of the base model in normative prose. The LinkML model
in `model/dds.yaml` remains the single source of truth for structure; this text says what each part means and how it
is used. Profiles are specified in the [Profiling Specification](profiling.md) and traceability in the
[Traceability Specification](traceability.md).

The sections below follow the review packages in [#62](https://github.com/cdisc-org/DataExchange-DDS/issues/62).
Each section is drafted by the reviewer of the linked issue. Profiling and traceability (#91, #92) are reviewed in
their own files, and the introduction and conformance language (#94) will open this chapter once the sections have
settled.

## 1. Foundations

Prefixes and namespaces, identifiers (`OID`, `uuid`), the abstract base classes `IdentifiableElement` and
`GovernedElement`, the mixins `Identifiable`, `Governed`, `Labelled`, `Formatted`, `Versioned`, `IsProfile`,
`IsODMItem`, `IsODMStandard`, `ODMFileMetadata` and `StudyMetadata`, and copy-and-link versioning
([`docs/Versioning.md`](../docs/Versioning.md)).

_To be drafted in [#83](https://github.com/cdisc-org/DataExchange-DDS/issues/83)._

## 2. Study container, standards and parties

`MetaDataVersion`, `Standard`, `Organization`, `User`, `Comment` and `SiteOrSponsorComment`, with the enumerations
`StandardName`, `StandardType`, `StandardStatus`, `PublishingSet`, `UserType` and `OrganizationType`.

_To be drafted in [#84](https://github.com/cdisc-org/DataExchange-DDS/issues/84)._

## 3. Datasets and variables

`ItemGroup`, `Item`, `DefClass`, `SubClass` and `Relationship`, with the enumerations `DataType`, `ItemGroupType`,
`RepeatingType`, `DefClassNameEnum`, `SubClassNameEnum`, `LinkingPhraseEnum` and `PredicateTermEnum`.

_To be drafted in [#85](https://github.com/cdisc-org/DataExchange-DDS/issues/85)._

## 4. Terminology and concepts

`CodeList`, `CodeListItem`, `Coding`, `Dictionary`, `Alias`, `Translation`, `TranslatedText`, `ReifiedConcept` and
`ConceptProperty`, with the enumeration `AliasPredicate`.

_To be drafted in [#86](https://github.com/cdisc-org/DataExchange-DDS/issues/86)._

## 5. Timing and events

`Timing`, `NominalOccurrence` and `StudyEvent`, with the enumerations `TimingType` and `StudyEventType`.

_To be drafted in [#87](https://github.com/cdisc-org/DataExchange-DDS/issues/87)._

## 6. Conditions and value-level metadata

`WhereClause`, `Condition` and `RangeCheck`, with the enumerations `Comparator`, `LogicalOperator` and `SoftHard`.

_To be drafted in [#88](https://github.com/cdisc-org/DataExchange-DDS/issues/88)._

## 7. Methods and derivations

`Method`, `MethodSignature`, `FormalExpression`, `ExternalCodeLib`, `Parameter`, `ReturnValue`, `Origin` and
`SourceItem`, with the enumerations `MethodType`, `OriginType` and `OriginSource`.

_To be drafted in [#89](https://github.com/cdisc-org/DataExchange-DDS/issues/89)._

## 8. Data products and agreements

`DataProduct`, `Distribution`, `DataService`, `DataProvider`, `ProvisionAgreement`, `Resource` and
`DocumentReference`, with the enumeration `DataProductLifecycleStatus`.

_To be drafted in [#90](https://github.com/cdisc-org/DataExchange-DDS/issues/90)._

## 9. Analysis and displays

`Analysis` and `Display`.

_To be drafted in [#93](https://github.com/cdisc-org/DataExchange-DDS/issues/93)._
