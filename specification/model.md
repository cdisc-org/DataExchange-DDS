# DDS Model Specification

**The normative description of the Data Definition Specification (DDS) base model**

| | |
|---|---|
| Status | First draft, for review |
| Version | 0.1.0 |
| Base model | Data Definition Specification (DDS), LinkML representation (`https://cdisc.org/dds`), [`model/dds.yaml`](../model/dds.yaml) |
| Repository | https://github.com/cdisc-org/DataExchange-DDS |

---

This chapter describes the classes, slots and enumerations of the base model. The LinkML model in
`model/dds.yaml` remains the single source of truth for structure; this text says what each part means and how it
is used. Profiles are specified in the [Profiling Specification](profiling.md) and traceability, including the
`LinkedInstance`, `Input`, `GenerationActivity`, `AIAssistance` and `ExternalReference` classes, in the
[Traceability Specification](traceability.md).

The keywords **must**, **must not**, **should** and **may** are used in their conventional sense.

## About this draft

The sections below follow the review packages in [#62](https://github.com/cdisc-org/DataExchange-DDS/issues/62).
Each one is a first draft written from `model/dds.yaml` at commit `bee093d`, for the reviewer of the linked issue to
correct rather than write from scratch.

- The prose at the start of each section is drafted from the model's descriptions and is the part most in need of
  review.
- The reference tables are generated from the model: one table per class (slot, range, cardinality, definition) and
  one per enumeration. Cardinality `0..*` means optional and repeating, `1..1` required and single. Where a table and
  `model/dds.yaml` disagree, the model wins and the table should be regenerated.
- **Questions for the reviewer** lists the places where the model is unclear, inconsistent or possibly incomplete.
  The draft does not guess the answers. Resolve each one in the text, in the model, or as a new issue.

The data cube (SDMX) classes have no section, since SDMX is expected to be removed from the model. The introduction
and conformance language ([#94](https://github.com/cdisc-org/DataExchange-DDS/issues/94)) will open this chapter once
the sections have settled.

## 1. Foundations

_Review in [#83](https://github.com/cdisc-org/DataExchange-DDS/issues/83)._

Every DDS class is built from a small set of abstract base classes and mixins. They give each element an identity, human-readable labels, governance and provenance metadata, and, where needed, versioning and formatting. This section defines those building blocks once, so the later sections only describe what each class adds.

### 1.1 Namespaces

The model's default prefix is `dds` (`https://cdisc.org/dds`) and its default slot range is `string`. The prefixes below are declared for the semantic mappings (`exact_mappings`, `close_mappings` and so on) that tie DDS classes to other standards. A mapping is informative: it says which construct in another standard a DDS class corresponds to, and does not import that standard's rules.

| Prefix | Namespace | Used for |
| --- | --- | --- |
| `odm` | `https://cdisc.org/odm2/` | CDISC ODM v2.0 |
| `usdm` | `https://cdisc.org/usdm/` | CDISC USDM |
| `sdtm` | `https://cdisc.org/cosmos/sdtm_v1.0#` | CDISC COSMoS SDTM specializations |
| `NCIT` | `http://purl.obolibrary.org/obo/NCIT_` | NCI Thesaurus concepts |
| `fhir` | `http://hl7.org/fhir/` | HL7 FHIR |
| `omop` | `https://omop.org/omop-cdm/` | OMOP Common Data Model |
| `qb`, `sdmx` | `http://purl.org/linked-data/cube#`, `http://purl.org/linked-data/sdmx#` | RDF Data Cube and SDMX |
| `dprod`, `dcat`, `dcterms` | `https://ekgf.github.io/dprod/`, `http://www.w3.org/ns/dcat#`, `http://purl.org/dc/terms/` | Data products and catalogues |
| `prov` | `http://www.w3.org/ns/prov#` | W3C PROV provenance |
| `skos` | `http://www.w3.org/2004/02/skos/core#` | SKOS concept schemes |
| `osb` | `https://openstudybuilder.com/` | OpenStudyBuilder |
| `linkml` | `https://w3id.org/linkml/` | LinkML types |

### 1.2 Identity

An element that other elements refer to mixes in `Identifiable`. Its `OID` is the element's identifier within the instance, and references between elements are made by OID. A reference into another DDS instance uses a qualified OID, `prefix:OID`, where the prefix is declared in `MetaDataVersion.linkedInstances` (see the [Traceability Specification](traceability.md)). For regulatory submissions the OID should follow the CDISC OID conventions; for internal use any string unique in the instance is allowed. `uuid` carries a globally unique identifier where one exists.

`IdentifiableElement` (identity and labels) and `GovernedElement` (identity, labels and governance) are the two abstract bases that most classes extend.

### 1.3 Labels and meaning

`Labelled` gives an element its `name` (a short, machine-friendly name such as a variable name), `label` (shown in user interfaces), `description`, `aliases` and `coding`. `label`, `description` and string aliases may be plain strings or `TranslatedText` for multilingual content (Section 4). `coding` attaches terms from a code system, such as an NCI Thesaurus concept, that say what the element means.

### 1.4 Governance and provenance

`Governed` records whether an element is `mandatory`, its `comments`, `purpose`, `owner` and `lastUpdated` time, and three provenance links: `implements` (the external specification element it instantiates, such as an SDTMIG variable), `generatedBy` (the generation activities that created or changed it) and `wasDerivedFrom` (another element in this DDS it was derived from, such as the template item a value-level item specializes). `implements` and `generatedBy` are defined in the [Traceability Specification](traceability.md).

### 1.5 Versioning and other mixins

`Versioned` adds a `version` and an `href`. The DDS uses copy-and-link versioning, described in [`docs/Versioning.md`](../docs/Versioning.md): an element taken from a standard or library is copied into the instance and linked back to its source with its version, rather than inherited by reference, so that a study's metadata stays stable when the source changes.

`IsProfile` adds conformance claims (`profile`), security tags and a validity period. `Formatted` adds display and precision properties. `IsODMItem`, `IsODMStandard`, `ODMFileMetadata` and `StudyMetadata` carry the ODM and Define-XML attributes of items, standards, files and studies, and are mixed into `Item`, `ItemGroup`, `CodeList` and `MetaDataVersion`.

### 1.6 Reference

#### IdentifiableElement

Abstract. Mixes in `Identifiable`, `Labelled`.

#### GovernedElement

Abstract. Mixes in `Identifiable`, `Labelled`, `Governed`.

#### Identifiable

A mixin that provides slots for making an entity addressable within a study or context

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `OID` | `string` | 0..1 | Local identifier within this study/context. Use CDISC OID format for regulatory submissions, or simple strings for internal use. Identifier. |
| `uuid` | `string` | 0..1 | Universal unique identifier |

#### Governed

A mixin that provides slots for audit trail and standards governance, including mandatory status, comments, and attribution

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `mandatory` | `boolean` | 0..1 | Is this element required? |
| `comments` | `Comment` | 0..* | Comment on the element, such as a rationale for its inclusion or exclusion |
| `siteOrSponsorComments` | `SiteOrSponsorComment` | 0..* | Comment on the element, such as a rationale for its inclusion or exclusion |
| `purpose` | `string` or `TranslatedText` | 0..1 | Purpose or rationale for this data element |
| `lastUpdated` | `datetime` | 0..1 | When the resource was last updated |
| `owner` | `User` or `Organization` or `string` | 0..1 | Party responsible for this element |
| `implements` | `ExternalReference` | 0..* | The external specification elements this element instantiates, such as an SDTMIG variable, a CDASHIG field, a COSMoS biomedical concept or dataset specialization, a CDISC Library CRF specialization, or a USDM element. Each reference names the declared standard or input it belongs to, which supplies its version. Distinct from coding (what the element means as a term in a code system), wasDerivedFrom (an element inside this DDS it was derived from), and standard (the standard a group or item as a whole follows). |
| `generatedBy` | `GenerationActivity` | 0..* | The generation activities that created or last changed this element. May be omitted when the instance has a single generation activity, which then covers every element. |
| `wasDerivedFrom` | `Item` or `ItemGroup` or `MetaDataVersion` or `CodeList` or `ReifiedConcept` or `ConceptProperty` or `Condition` or `Method` or `NominalOccurrence` or `Dataflow` or `CubeComponent` or `DataProduct` or `ProvisionAgreement` | 0..1 | Reference to another item that this item implements or extends, e.g. a template Item definition. A ValueList slice uses it to name the item whose value-level metadata it holds. |

#### Labelled

A mixin that provides slots for detailing meanings and multilingual descriptions

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `name` | `string` | 0..1 | Short name or identifier, used for field names |
| `description` | `string` or `TranslatedText` | 0..1 | Detailed description, shown in tooltips |
| `coding` | `Coding` | 0..* | Semantic tags for this element |
| `label` | `string` or `TranslatedText` | 0..1 | Human-readable label, shown in UIs |
| `aliases` | `string` or `TranslatedText` or `Alias` | 0..* | Alternative name or identifier. Use an Alias to give the context the name applies in, as ODM Alias does (for example context SDTM, name VS). |

#### Formatted

A mixin that provides slots for reporting, exchange, or storage formatting

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `decimalDigits` | `integer` | 0..1 | For decimal values, the number of digits after the decimal point |
| `displayFormat` | `string` | 0..1 | A display format for the item |
| `significantDigits` | `integer` | 0..1 | For numeric values, the number of significant digits |

#### Versioned

A mixin that provides version and connectivity information, including version numbers and resource references

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `version` | `string` | 0..1 | The version of the external resources |
| `href` | `string` | 0..1 | Machine-readable instructions to obtain the resource e.g. FHIR path, URL |

#### IsProfile

A mixin that provides additional metadata for FHIR resources and Data Products, including profiles, security tags, and validity periods

Mixin. Mixes in `Versioned`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `profile` | `string` | 0..* | Profiles this resource claims to conform to |
| `security` | `Coding` | 0..* | Security tags applied to this resource |
| `authenticator` | `User` or `Organization` or `string` | 0..1 | Who/what authenticated the resource |
| `validityPeriod` | `Timing` | 0..1 | Time period during which the resouce is valid |

#### IsODMItem

A mixin that provides additional attributes for CDISC Operational Data Model items, including roles, completion instructions, and implementation notes

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `role` | `string` or `TranslatedText` | 0..1 | Identifies the role of the item within the containing context, taken from the roleCodeList |
| `roleCodeList` | `CodeList` | 0..1 | Reference to the CodeList that defines the roles for this item |
| `hasNoData` | `boolean` | 0..1 | True if this is a manifest and there is no data for this item |
| `crfCompletionInstructions` | `string` or `TranslatedText` | 0..1 | CRFCompletionInstructions reference: Instructions for the clinical site on how to enter collected information on the CRF |
| `cdiscNotes` | `string` or `TranslatedText` | 0..1 | CDISCNotes reference: Explanatory text for the variable |
| `implementationNotes` | `string` or `TranslatedText` | 0..1 | ImplementationNotes reference: Further information, such as rationale and implementation instructions, on how to implement the CRF data collection fields |
| `collectionExceptionCondition` | `Condition` | 0..1 | Condition that defines when collection may be exempted |
| `preSpecifiedValue` | `string` or `TranslatedText` | 0..1 | Prefill value or a default value for a field that is automatically populated. |
| `question` | `string` or `TranslatedText` | 0..1 | The question put to the person completing the form, for example "What was the date of the measurement?" |
| `prompt` | `string` or `TranslatedText` | 0..1 | A short label shown with the field on a form, for example "Date". ODM v2.0 Prompt; ODM v1.3.2 carries it as an Alias with context prompt. |
| `definition` | `string` or `TranslatedText` | 0..1 | The definition of the field's content, such as the CDASHIG definition. |
| `mappingInstructions` | `string` or `TranslatedText` | 0..1 | Instructions for mapping the collected value to its target standard, such as the CDASHIG mapping instructions to SDTM. |
| `unitsItem` | `Item` | 0..1 | Reference to the item that holds this item's unit of measure (ODM v2.0 ItemRef/@UnitsItemOID). |

#### IsODMStandard

A mixin that provides properties to indicate standards compliance

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `standard` | `Identifiable` | 0..1 | Reference to the standard being implemented |
| `isNonStandard` | `boolean` | 0..1 | One or more members of this set are non-standard extensions |

#### ODMFileMetadata

A mixin that provides ODM file-level metadata attributes including file identifiers, timestamps, and system information

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `fileOID` | `string` | 1..1 | Unique identifier for the ODM file |
| `asOfDateTime` | `datetime` | 0..1 | Date and time when the data snapshot was taken |
| `creationDateTime` | `datetime` | 1..1 | Date and time when the ODM file was created |
| `odmVersion` | `string` | 1..1 | Version of the ODM standard used |
| `fileType` | `string` | 1..1 | Type of ODM file (e.g., Snapshot, Transactional) |
| `originator` | `string` | 0..1 | Organization or system that created the ODM file |
| `sourceSystem` | `string` | 0..1 | Source system that generated the data |
| `sourceSystemVersion` | `string` | 0..1 | Version of the source system |
| `context` | `string` | 0..1 | Define-XML context (usually "Other" for Define-XML) |
| `defineVersion` | `string` | 0..1 | Version of Define-XML specification used |

#### StudyMetadata

A mixin that provides study-level metadata attributes including study identification and protocol information

Mixin.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `studyOID` | `string` | 1..1 | Unique identifier for the study |
| `studyName` | `string` | 0..1 | Name of the study |
| `studyDescription` | `string` | 0..1 | Description of the study |
| `protocolName` | `string` | 0..1 | Protocol name for the study |

### 1.7 Questions for the reviewer

1. `Identifiable.OID` is the identifier but is not required. Must every element that is referenced have an OID, and what happens when an element has only a `uuid`?
2. `Governed.mandatory` is a boolean. Define-XML uses Yes/No on ItemRef. Does `mandatory` on an Item mean mandatory in its item group (the ItemRef sense), and what does it mean on other classes?
3. `comments` and `siteOrSponsorComments` have the same definition. How should a producer choose between them?
4. `Versioned.version` is described as "the version of the external resources". Is it the version of this element, or of the external resource it points to through `href`?
5. `wasDerivedFrom` lists `Dataflow` and `CubeComponent` in its range. Should they go if SDMX is removed from the model?
6. `IsODMStandard.standard` has range `Identifiable` rather than `Standard`. Is that deliberate?
7. `ODMFileMetadata` requires `fileOID`, `creationDateTime`, `odmVersion` and `fileType` on every MetaDataVersion. Are these right for instances that are never serialized as ODM, such as a DTA?
8. `IsODMItem` mixes CRF fields (`question`, `prompt`, `crfCompletionInstructions`) into every Item, including SDTM and ADaM variables. Should these move to a CRF-specific mixin or be left to profiles to prune?
9. Typo: `IsProfile.validityPeriod` says "resouce".

## 2. Study container, standards and parties

_Review in [#84](https://github.com/cdisc-org/DataExchange-DDS/issues/84)._

A DDS instance has one root, a `MetaDataVersion`. It holds one version of the metadata for one usage context, such as a study's tabulation datasets or its data collection forms, and contains every other element either directly or through the elements it holds.

### 2.1 The root element

`MetaDataVersion` carries the study identification (`studyOID`, `studyName`, `protocolName`) from `StudyMetadata` and the file metadata (`fileOID`, `creationDateTime`, `odmVersion`, `fileType`) from `ODMFileMetadata`. Its `version` is the version of this instance, independent of the model and profile versions; semantic versioning is recommended, and downstream instances pin it. Its `profile` slot lists the instance's conformance claims, one canonical profile URI per profile the instance claims (see the [Profiling Specification](profiling.md), Section 9). Claims are checked, never trusted.

The root's collections hold the definitions that other elements reference by OID: `itemGroups`, `items`, `codeLists`, `codings`, `concepts`, `whereClauses`, `conditions`, `methods`, `analyses`, `displays`, `relationships`, `dictionaries`, `standards`, `studyEvents`, `resources`, `annotatedCRFs` and `dataProducts`. The traceability collections `linkedInstances`, `inputs` and `generation` are defined in the [Traceability Specification](traceability.md).

### 2.2 Standards

A `Standard` declares an implementation guide or a controlled terminology package that the instance follows, with its `name`, `type` (IG or CT), `publishingSet`, `version` and `status`. Item groups, items and code lists point to the standard they follow through `IsODMStandard.standard`, and mark sponsor extensions with `isNonStandard`.

### 2.3 Parties and comments

`Organization` and `User` describe the parties involved, such as a sponsor, a site, a vendor or the person who entered data. `DataProvider` (Section 8) extends `Organization`. A `Comment` is explanatory text attached to any governed element, and may cite documents. A `SiteOrSponsorComment` records a comment made by a site or sponsor, with who made it.

### 2.4 Reference

#### MetaDataVersion

A container element that represents a given version of a specification, linking to a particular usage context such as a study, dataset, or data collection instrument.

Is a `GovernedElement`. Mixes in `ODMFileMetadata`, `StudyMetadata`, `IsProfile`. Mappings (close: `usdm:StudyDesign`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `linkedInstances` | `LinkedInstance` | 0..* | The upstream DDS instances this instance references, each pinned by version and optionally by checksum. A reference into a linked instance is a qualified OID: the declaration's OID, a colon, and the element's OID in that instance. |
| `inputs` | `Input` | 0..* | Everything this instance was generated from, with versions: USDM study designs, CDISC Library products, COSMoS packages, controlled terminology, sponsor metadata, other DDS instances. |
| `generation` | `GenerationActivity` | 0..* | The activities that created or changed this instance's content, in order. |
| `itemGroups` | `ItemGroup` | 0..* | Item groups, containing items, defined in this version of the metadata |
| `items` | `Item` | 0..* | Template or top-level items (not belonging to any item group) defined in this version of the metadata |
| `conditions` | `Condition` | 0..* | Logical conditions that apply to this version of the metadata. |
| `whereClauses` | `WhereClause` | 0..* | Data contexts that apply to this version of the metadata. |
| `methods` | `Method` | 0..* | Methods defined in this version of the metadata. |
| `analyses` | `Analysis` | 0..* | Analyses defined in this version of the metadata. |
| `codeLists` | `CodeList` | 0..* | Code lists defined in this version of the metadata. |
| `codings` | `Coding` | 0..* | Codings defined in this version of the metadata |
| `concepts` | `ReifiedConcept` | 0..* | Structured Concepts defined in this version of the metadata |
| `relationships` | `Relationship` | 0..* | Relationships between items, item groups, and other elements in this version of the metadata. |
| `dictionaries` | `Dictionary` | 0..* | Dictionaries defined in this version of the metadata |
| `standards` | `Standard` | 0..* | Standards defined in this version of the metadata |
| `annotatedCRFs` | `DocumentReference` | 0..* | Reference to annotated case report forms |
| `resources` | `DocumentReference` or `Resource` | 0..* | References to resources and documents that describe this version of the metadata. |
| `dataProducts` | `DataProduct` | 0..* | Indexed data flows with clear ownership |
| `displays` | `Display` | 0..* | Displays defined in this version of the metadata. |
| `studyEvents` | `StudyEvent` | 0..* | Study events (visits) and the forms collected at each, as in ODM StudyEventDef. |

Slot usage: {"version": {"description": "The version of this instance, independent of the model and profile versions. Semantic versioning is recommended. Downstream instances pin it in LinkedInstance.version."}, "href": {"description": "The canonical URI of this instance, or a location it can be resolved from."}, "profile": {"description": "Conformance claims: the canonical URI, with its version segment, of each profile this instance claims to conform to, for example https://cdisc.org/dds/profiles/define-xml/sdtm/1.0. An instance that holds several lifecycle stages lists one claim per profile. Claims are checked, never trusted."}}

#### Standard

A collection element that groups related standards within a specific context, used for defining CDISC implementation guides and controlled terminologies

Is a `IdentifiableElement`. Mixes in `Governed`. Mappings (exact: `odm:Standard`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `name` | `StandardName` | 0..1 | Name of a standard |
| `type` | `StandardType` | 0..1 | Type of a standard |
| `publishingSet` | `PublishingSet` | 0..1 | Publishing Set of a Controlled Terminology |
| `version` | `string` | 0..1 | Version of an Implementation Guide or of a Controlled Terminology |
| `status` | `StandardStatus` | 0..1 | Status of an Implementation Guide or of a Controlled Terminology |

#### Organization

An entity that represents organizational information, such as a site or sponsor

Is a `IdentifiableElement`. Mappings (exact: `odm:Organization`, `usdm:Organization`, `sdmx:Organisation`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `role` | `string` | 0..1 | The role of the organization in the study. |
| `type` | `OrganizationType` | 0..1 | The type of organization (e.g., site, sponsor, vendor). |
| `location` | `string` | 0..1 | The physical location of the organization. |
| `address` | `string` | 0..1 | The address of the organization. |
| `partOfOrganization` | `Organization` | 0..1 | Reference to a parent organization if this organization is part of a larger entity. |

#### User

An entity that represents information about a specific user of a clinical data collection or data management system

Is a `IdentifiableElement`. Mappings (exact: `odm:User`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `userType` | `UserType` | 0..1 | User's role in the study. |
| `userName` | `string` | 0..1 | The username of the user. |
| `fullName` | `string` | 0..1 | The full name of the user. |
| `organization` | `Organization` | 0..1 | The organization the user belongs to. |

#### Comment

A descriptive element that contains explanatory text provided by a data or metadata handler

Is a `GovernedElement`. Mappings (exact: `odm:CommentDef`, `usdm:CommentAnnotation`, `fhir:Annotation`, `sdmx:Annotation`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `text` | `string` or `TranslatedText` | 1..1 | The comment text. |
| `documents` | `DocumentReference` | 0..* | References to documents that contain or are referenced by this comment |

#### SiteOrSponsorComment

A feedback element that contains comments from a site or sponsor, distinct from the general Comment class

Is a `GovernedElement`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `text` | `string` or `TranslatedText` | 1..1 | The comment text. |
| `sourceType` | `OriginSource` | 0..1 | who made the comment, such as Investigator, Sponsor. |
| `source` | `User` or `Organization` or `string` | 0..1 | ID of the comment provider |

#### StandardName (enumeration)

An enumeration that defines permissible values for standard names

| Value | Meaning |
| --- | --- |
| `ADaMIG` | Analysis Data Model Implementation Guide |
| `BIMO` | Bioresearch Monitoring |
| `CDASH` | Clinical Data Acquisition Standards Harmonization Model |
| `CDASHIG` | Clinical Data Acquisition Standards Harmonization Implementation Guide |
| `CDISC/NCI` | CDISC/NCI Controlled Terminology |
| `SDTMIG` | Study Data Tabulation Model Implementation Guide |
| `SDTMIG-AP` | SDTMIG Associated Persons |
| `SDTMIG-MD` | SDTMIG Medical Devices |
| `SENDIG` | Standard for Exchange of Non-clinical Data Implementation Guide |
| `SENDIG-AR` | SENDIG Adverse Reactions |
| `SENDIG-DART` | SENDIG Developmental and Reproductive Toxicology |
| `SENDIG-GENETOX` | SENDIG Genetic Toxicology |

#### StandardType (enumeration)

An enumeration that defines permissible values for standard types

| Value | Meaning |
| --- | --- |
| `CT` | Controlled Terminology |
| `IG` | Implementation Guide |

#### StandardStatus (enumeration)

An enumeration that defines permissible values for standard status

| Value | Meaning |
| --- | --- |
| `DRAFT` | Draft version of the standard |
| `FINAL` | Final version of the standard |

#### PublishingSet (enumeration)

An enumeration that defines permissible values for publishing sets

| Value | Meaning |
| --- | --- |
| `ADaM` | Analysis Data Model |
| `CDASH` | Clinical Data Acquisition Standards Harmonization |
| `DEFINE-XML` | Define-XML Standard |
| `SDTM` | Study Data Tabulation Model |
| `SEND` | Standard for Exchange of Non-clinical Data |

#### UserType (enumeration)

An enumeration that defines the types of users in a clinical data collection or management system

| Value | Meaning |
| --- | --- |
| `Sponsor` |  |
| `Investigator` |  |
| `Lab` |  |
| `Other` |  |
| `Subject` |  |
| `Monitor` |  |
| `Data analyst` |  |
| `Care provider` |  |
| `Assessor` |  |

#### OrganizationType (enumeration)

An enumeration that defines the types of organizations involved in clinical research

| Value | Meaning |
| --- | --- |
| `Sponsor` |  |
| `Site` |  |
| `CRO` |  |
| `Lab` |  |
| `TechnologyProvider` |  |
| `Other` |  |

### 2.5 Questions for the reviewer

1. MetaDataVersion has no collection for `Organization` or `User`. Where should those instances live, so that `owner`, `source` and `organization` references resolve?
2. Comments are held inline on each element (`Governed.comments`) rather than in a root collection, unlike Define-XML's shared CommentDefs. Should a comment be reusable across elements by OID?
3. `StandardName` lists implementation guides and `CDISC/NCI`, but not models (SDTM, ADaM), ODM, USDM or Define-XML. Is the list complete for v0.1.0?
4. `Standard.name`, `type` and `version` are optional. Define-XML requires them. Should the base model require them or leave it to the Define-XML profile?
5. `SiteOrSponsorComment.sourceType` uses the `OriginSource` enumeration (Investigator, Sponsor, Subject, Vendor). Is that the right value set for who made a comment?
6. `UserType` and `OrganizationType` values have no definitions or terminology codes. Should they be bound to NCI Thesaurus terms?

## 3. Datasets and variables

_Review in [#85](https://github.com/cdisc-org/DataExchange-DDS/issues/85)._

Item groups and items describe the structure of data: datasets and their variables, forms and their fields, and the value-level slices of a variable.

### 3.1 Item groups

An `ItemGroup` is a collection of items with a role given by its `type`: a `Table` (a dataset or data frame), a `Form`, `Section` or `Concept` on a CRF, a `ValueList` (the value-level metadata for one variable), a `DatasetSpecialization`, an `Object` (a FHIR resource profile) or a `DataCube`. Its `items` are the variables or fields in order. `keySequence` lists the items that sort the group and make its records unique, in order of precedence; unlike dataset dimensions they may be null. `domain`, `structure`, `isReferenceData`, `hasNoData`, `repeating` and `observationClass` carry the Define-XML and ODM attributes of the group.

`slices` holds subsets of the group, such as a value list. A slice names the item whose value-level metadata it holds through `wasDerivedFrom` (Section 1.4). `applicableWhen` restricts a group to the situations described by where clauses (Section 6).

### 3.2 Items

An `Item` is one variable or field. It merges what ODM splits into ItemDef and ItemRef: the definition of the variable and its use in a group. Its `dataType` is required; `length`, `codeList`, `decimalDigits`, `displayFormat` and `significantDigits` constrain its values. `origin` says where its value comes from and `method` how it is derived (Section 7). `rangeChecks` hold checks on its values and `applicableWhen` restricts it to the situations its where clauses describe.

Where clauses in `applicableWhen` combine with OR: the item applies if any referenced where clause holds. Within one where clause, conditions combine with AND.

### 3.3 Classes and relationships

`observationClass` gives an item group its CDISC model class, such as FINDINGS or SUBJECT LEVEL ANALYSIS DATASET, through a `DefClass`, with optional nested `SubClass` values. A `Relationship` links two identifiable elements with a predicate from the COSMoS SDTM linking phrases, such as an item that "is the unit for" another.

### 3.4 Reference

#### ItemGroup

A collection element that groups related items or subgroups within a specific context, used for tables, FHIR resource profiles, biomedical concept specializations, or form sections

Is a `GovernedElement`. Mixes in `IsProfile`, `IsODMStandard`. Mappings (close: `odm:ItemGroupDef`, `odm:ItemGroupRef`, `osb:ActivityInstance`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `domain` | `string` | 0..1 | Domain abbreviation for the dataset. |
| `structure` | `string` or `TranslatedText` | 0..1 | Data structure of the item group, indicating how the records are organized. If this is a FHIR Resource, is it nested or flattened? If this is a structured concept, is it a Biomedical/Derivation/Analysis concept? |
| `isReferenceData` | `boolean` | 0..1 | Set to Yes if this is a reference item group. |
| `type` | `ItemGroupType` | 0..1 | Type of item group |
| `repeating` | `RepeatingType` | 0..1 | Whether, and how, the item group repeats within its parent (ODM ItemGroupDef/@Repeating). ODM v1.3.2 maps every value other than No to Yes. |
| `items` | `Item` | 0..* | Items in this group |
| `keySequence` | `Item` | 0..* | Ordered list of Items that define the dataset key structure for sorting and uniqueness. Each entry is an OID reference to an Item in the items array. Order determines sorting precedence, merge operations, and record uniqueness. These are allowed to be null, unlike stricter dataset dimensions or primary keys. |
| `slices` | `ItemGroup` | 0..* | Slices are specific subset ItemGroups that belong to, or are used by this ItemGroup |
| `implementsConcept` | `ReifiedConcept` | 0..1 | Reference to a abstract concept topic that this item group is a specialization of |
| `applicableWhen` | `WhereClause` | 0..* | References to different situations that define when this item applies. Multiple whereClauses are combined with OR logic: the item applies if ANY referenced WhereClause matches. Within each WhereClause, conditions are combined with AND logic: all conditions must be true. Example: whereClause: ["WC.SYSBP", "WC.DIABP"] means the item applies when (all conditions in WC.SYSBP are true) OR (all conditions in WC.DIABP are true). |
| `hasNoData` | `boolean` | 0..1 | Used to indicate that this ItemGroup has no data, e.g. for a manifest. |
| `observationClass` | `DefClass` | 0..1 | Identifies the predefined CDISC model Class. |

#### Item

A data element that represents a specific piece of information within a defined context, with data type, constraints, and derivation methods

Is a `GovernedElement`. Mixes in `IsODMItem`, `IsODMStandard`, `Formatted`. Mappings (close: `odm:ItemRef`, `odm:ItemDef`, `qb:ComponentSpecification`, `sdmx:DataAttribute`, `sdmx:MetadataAttribute`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `dataType` | `DataType` | 1..1 | The data type of the item. |
| `length` | `integer` | 0..1 | The maximum length of the data item in characters. |
| `codeList` | `CodeList` | 0..1 | Reference to the CodeList that constrains the item values. |
| `method` | `Method` | 0..1 | Reference to the Method element that describes how to derive this item's value. Required for Derived origins and not allowed for Predecessor origins. A qualified OID (prefix:OID) refers to a method in a linked instance. |
| `rangeChecks` | `RangeCheck` | 0..* | Range checks applied to this item (e.g. edit checks, CORE rules) |
| `applicableWhen` | `WhereClause` | 0..* | References to different situations that define when this item applies. Multiple whereClauses are combined with OR logic: the item applies if ANY referenced WhereClause matches. Within each WhereClause, conditions are combined with AND logic: all conditions must be true. Example: whereClause: ["WC.SYSBP", "WC.DIABP"] means the item applies when (all conditions in WC.SYSBP are true) OR (all conditions in WC.DIABP are true). |
| `origin` | `Origin` | 0..* | The origin of the data |
| `conceptProperty` | `ConceptProperty` | 0..1 | Reference to a abstract concept property that this item is a specialization / instance of. |

#### DefClass

The predefined CDISC model Class that applies to an ItemGroupDef.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `name` | `DefClassNameEnum` | 0..1 | Name of the General Observation Class following CDISC Controlled Terminology. |
| `subClasses` | `SubClass` | 0..* | One or more SubClasses that further identify the specific SubClass within a Class. |

#### SubClass

A specific SubClass within a CDISC model Class.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `name` | `SubClassNameEnum` | 0..1 | Name of the SubClass following CDISC Controlled Terminology for SubClass. |
| `parentClass` | `DefClassNameEnum` or `SubClassNameEnum` | 0..1 | Name of the parent Class or SubClass following CDISC Controlled Terminology. |
| `subClasses` | `SubClass` | 0..* | Nested SubClass(es) for multi-level SubClass hierarchy. |

#### Relationship

A semantic link that defines connections between elements such as Items or ItemGroups, capturing relationships like "is the unit for" or "assesses seriousness of"

Is a `IdentifiableElement`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `subject` | `IdentifiableElement` | 1..1 | The starting element of the relationship (e.g., an Item or ItemGroup). |
| `object` | `IdentifiableElement` | 1..1 | The ending element of the relationship. |
| `predicateTerm` | `PredicateTermEnum` | 1..1 | Short variable relationship linking phrase for programming purposes. |
| `linkingPhrase` | `LinkingPhraseEnum` | 1..1 | Variable relationship descriptive linking phrase. |

#### DataType (enumeration)

An enumeration that defines the fundamental data types available for items

| Value | Meaning |
| --- | --- |
| `text` | Character text with no length restriction. |
| `integer` | Integer numbers. |
| `float` | Floating-point numbers (decimals). |
| `date` | Calendar date. |
| `time` | Time of day. |
| `datetime` | Calendar date and time of day. |
| `boolean` | Logical values (true/false). |
| `double` | Double-precision floating-point numbers. |
| `hex` | Hexadecimal number. |
| `base64` | Base-64 encoded binary data. |
| `hexBinary` | Hexadecimal encoded binary data. |
| `durationDatetime` | ISO 8601 duration value representing a span of time (e.g., P1Y2M3DT4H5M6S). |
| `partialDate` | ISO 8601 date, possibly with right-truncated components (e.g., 2026, 2026-11). |
| `partialTime` | ISO 8601 time, possibly with right-truncated components (e.g., 14, 14:30). |
| `partialDatetime` | ISO 8601 date and time, possibly with right-truncated components (e.g., 2026-11-19T14). |
| `intervalDatetime` | ISO 8601 time interval (e.g., 2026-11-01/2026-11-19). |
| `incompleteDatetime` | ISO 8601 date and time with missing components marked by a hyphen (e.g., 2026---19T14:30:-). |
| `incompleteDate` | ISO 8601 date with missing components marked by a hyphen (e.g., 2026---19). |
| `incompleteTime` | ISO 8601 time with missing components marked by a hyphen (e.g., 14:-:30). |

#### ItemGroupType (enumeration)

An enumeration that defines the roles of an item group within a specific context

| Value | Meaning |
| --- | --- |
| `DataCube` | A Data Structure Definition for an Analysis Data Cube of dimensions, measures, and attributes. |
| `Table` | A simple table or data frame. |
| `Object` | An object or profile of a FHIR resource. |
| `DatasetSpecialization` | A data specialization of a concept. |
| `ValueList` | A list of topic-specific items for a specific column (from Define-XML). |
| `Section` | A section of a form. |
| `Form` | A data collection form. |
| `Concept` | The fields of a form that collect one biomedical concept (ODM v2.0 ItemGroupDef Type=Concept). |

#### RepeatingType (enumeration)

Whether, and how, an item group repeats (ODM v2.0 ItemGroupDef/@Repeating).

| Value | Meaning |
| --- | --- |
| `No` | The item group occurs once. |
| `Simple` | The item group repeats an unspecified number of times. |
| `Static` | The item group repeats a fixed number of times, set by its parameters. |
| `Dynamic` | The item group repeats a number of times determined from data. |

#### DefClassNameEnum (enumeration)

Class names permitted in Define-XML v2.1.

| Value | Meaning |
| --- | --- |
| `BASIC DATA STRUCTURE` |  |
| `MEDICAL DEVICE BASIC DATA STRUCTURE` |  |
| `OCCURRENCE DATA STRUCTURE` |  |
| `SUBJECT LEVEL ANALYSIS DATASET` |  |
| `ADAM OTHER` |  |
| `DEVICE LEVEL ANALYSIS DATASET` |  |
| `MEDICAL DEVICE OCCURRENCE DATA STRUCTURE` |  |
| `REFERENCE DATA STRUCTURE` |  |
| `EVENTS` |  |
| `FINDINGS ABOUT` |  |
| `FINDINGS` |  |
| `INTERVENTIONS` |  |
| `RELATIONSHIP` |  |
| `SPECIAL PURPOSE` |  |
| `STUDY REFERENCE` |  |
| `TRIAL DESIGN` |  |

#### SubClassNameEnum (enumeration)

Union of every legal SubClass name across all Classes.

| Value | Meaning |
| --- | --- |
| `NON-COMPARTMENTAL ANALYSIS` |  |
| `POPULATION PHARMACOKINETIC ANALYSIS` |  |
| `TIME-TO-EVENT` |  |
| `MEDICAL DEVICE TIME-TO-EVENT` |  |
| `ADVERSE EVENT` |  |

#### LinkingPhraseEnum (enumeration)

An enumeration that defines variable relationship descriptive linking phrases from the COSMoS SDTM BC model

| Value | Meaning |
| --- | --- |
| `assesses seriousness of` |  |
| `assesses the severity of` |  |
| `associates the tumor identified in` |  |
| `decodes the value in` |  |
| `describes actions taken` |  |
| `describes relationship of` |  |
| `describes the outcome of` |  |
| `further describes the test in` |  |
| `further specifies the anatomical location in` |  |
| `groups tumor assessments used in overall response identified by` |  |
| `groups values in` |  |
| `groups, within an individual subject, values in` |  |
| `identifies a pattern of` |  |
| `identifies an observation described by` |  |
| `identifies overall response supported by tumor assessments identified by` |  |
| `identifies the image from the procedure in` |  |
| `identifies the tumor found by the test in` |  |
| `indicates occurrence of the value in` |  |
| `indicates pre-specification of the value in` |  |
| `indicates severity of` |  |
| `indicates the previous irradiation status of the tumor identified by` |  |
| `indicates the progression status of the previous irradiated tumor identified by` |  |
| `is a dictionary-derived term for the value in` |  |
| `is a dictionary-derived class code for the value in` |  |
| `is a dictionary-derived class name for the value in` |  |
| `is decoded by the value in` |  |
| `is original text for` |  |
| `is the administered amount of the treatment in` |  |
| `is the administration anatomical location for the treatment in` |  |
| `is the aspect of the event used to define the date in` |  |
| `is the clinical significance interpretation for` |  |
| `is the code for the value in` |  |
| `is the dictionary code for the test in` |  |
| `is the dictionary-derived term for the value in` |  |
| `is the dictionary-derived class code for the value in` |  |
| `is the dictionary-derived class name for the value in` |  |
| `is the duration for` |  |
| `is the end date for` |  |
| `is the epoch of the performance of the test in` |  |
| `is the frequency of administration of the amount in` |  |
| `is the identifier for the source data used in the performance of the test in` |  |
| `is the material type of the subject of the activity in` |  |
| `is the medical condition that is the reason for the treatment in` |  |
| `is the method for the test in` |  |
| `is the part of the body through which is administered the treatment in` |  |
| `is the physical form of the product in` |  |
| `is the result of the test in` |  |
| `is the role of the assessor who performed the test in` |  |
| `is the specimen tested in` |  |
| `is the start date for` |  |
| `is the subject position during performance of the test in` |  |
| `is the subject's fasting status during the performance of the test in` |  |
| `is the unit for the value in` |  |
| `is the unit for` |  |
| `specifies the anatomical location in` |  |
| `specifies the anatomical location of` |  |
| `specifies the anatomical location of the performance of the test in` |  |
| `specifies the anatomical location of the tumor identified by` |  |
| `specifies the severity of` |  |
| `values are grouped by` |  |
| `was the subject position during performance of the test in` |  |
| `identifies the reference used in the genomic test in` |  |
| `indicates heritability of the genetic variant in` |  |
| `is an identifier for a published reference for the genetic variant in` |  |
| `is an identifier for the copy, on one of two homologous chromosones, of the genetic variant in` |  |
| `is an identifier for the genetic sequence of the genetic entity represented by` |  |
| `is the chromosome that is the position of the result in` |  |
| `is the clinical trial or treatment setting for` |  |
| `is the date of occurrence` |  |
| `is the date of occurrence for` |  |
| `is the intended disease outcome for` |  |
| `is the method of secondary analysis of results in` |  |
| `is the numeric location, within a chromosone, genetic entity, or genetic sub-region, of the result in` |  |
| `is the symbol for the genomic entity that is the position of the result in` |  |
| `is the type of genomic entity that is the position of the result in` |  |
| `is the genetic sub-location of the result in` |  |
| `is the object of the observation in` |  |
| `is an identifier for the evaluator with the role in` |  |
| `is the severity of the toxicity in` |  |
| `is a grouping of values in` |  |
| `is the textual description of the intended dose regimen for` |  |
| `is the reason for stopping administration of` |  |
| `is the value of the property identified by` |  |
| `is the name of the reference terminology for` |  |
| `is the version of the reference terminology in` |  |

#### PredicateTermEnum (enumeration)

An enumeration that defines short variable relationship linking phrases for programming purposes from the COSMoS SDTM BC model

| Value | Meaning |
| --- | --- |
| `ASSESSES` |  |
| `CLASSIFIES` |  |
| `DECODES` |  |
| `DESCRIBES` |  |
| `GROUPS` |  |
| `GROUPS_BY` |  |
| `IDENTIFIES` |  |
| `IDENTIFIES_OBSERVATION` |  |
| `IDENTIFIES_PRODUCT_IN` |  |
| `IDENTIFIES_TUMOR_IN` |  |
| `INDICATES` |  |
| `IS_ATTRIBUTE_FOR` |  |
| `IS_DECODED_BY` |  |
| `IS_DERIVED_FROM` |  |
| `IS_EPOCH_OF` |  |
| `IS_GROUPED_BY` |  |
| `IS_INDICATOR_FOR` |  |
| `IS_ORIGINAL_TEXT_FOR` |  |
| `IS_POSITION_FOR` |  |
| `IS_REASON_FOR` |  |
| `IS_RESULT_OF` |  |
| `IS_SPECIMEN_TESTED_IN` |  |
| `IS_SUBJECT_STATE_FOR` |  |
| `IS_TIMING_FOR` |  |
| `IS_UNIT_FOR` |  |
| `PERFORMED` |  |
| `PERFORMS` |  |
| `QUALIFIES` |  |
| `SPECIFIES` |  |
| `IS_VALUE_OF` |  |
| `IS_REFERENCE_TERMINOLOGY_FOR` |  |

### 3.5 Questions for the reviewer

1. Item merges ODM ItemDef and ItemRef. When one variable, such as USUBJID, appears in many datasets, is it one Item referenced from many groups or one Item per group? How are per-group properties such as `mandatory`, order and key sequence kept apart?
2. There is no `orderNumber` on items in a group. Is the order of `ItemGroup.items` normative?
3. `isReferenceData` says "Set to Yes" but is a boolean. Same for `hasNoData`.
4. `RepeatingType` `Static` repeats "a fixed number of times, set by its parameters", but ItemGroup has no slot for that number. Where does it go?
5. `ItemGroupType` `DataCube` depends on the SDMX classes. Should it go if SDMX is removed?
6. `Relationship` requires both `predicateTerm` and `linkingPhrase`. Are both needed, or is one derivable from the other?
7. `DataType` has both `partial*` and `incomplete*` date and time types. Is the difference clear enough for implementers, and does every Define-XML and ODM data type map to one of these values?

## 4. Terminology and concepts

_Review in [#86](https://github.com/cdisc-org/DataExchange-DDS/issues/86)._

This section covers controlled values (code lists and dictionaries), the codes that give elements meaning, translated text, and the reified concepts that let different implementations point at the same meaning.

### 4.1 Code lists

A `CodeList` is the set of permitted values for an item or parameter. Each `CodeListItem` has a `codedValue`, an optional `decode`, and an optional `coding` that ties it to a term in a code system, such as its NCI Thesaurus code. `weight` supports scored questionnaires and `other` marks a catch-all value. A code list may instead point to an `externalCodeList` resource, such as MedDRA, and follow a `Standard` (Section 2.2).

### 4.2 Codings and dictionaries

A `Coding` is a code from a code system, with `code` and `codeSystem` required and the system's version optional. Codings appear on any labelled element (Section 1.3) and in the root `codings` collection. `aliasType` says how the code relates to the element, as an exact, broader, narrower or related synonym. A `Dictionary` names a code system and its version, and may list some of its terms.

### 4.3 Aliases and translations

An `Alias` gives an element another name in a named context, as ODM Alias does, such as the SDTM annotation of a CRF field. A `TranslatedText` holds the translations of one piece of text, each a `Translation` with a `language` and a `value`.

### 4.4 Reified concepts

A `ReifiedConcept` makes an abstract concept, such as a biomedical concept, an explicit element that implementations reference. Its `properties` are `ConceptProperty` elements, each with cardinality (`minOccurs`, `maxOccurs`) and an optional code list. An item group points to the concept it specializes with `implementsConcept`, and an item to the property it implements with `conceptProperty`, so that different datasets and forms can be recognised as representing the same meaning.

### 4.5 Reference

#### CodeList

A value set that defines a discrete collection of permissible values for an item, corresponding to the ODM CodeList construct

Is a `GovernedElement`. Mixes in `Versioned`, `IsODMStandard`. Mappings (exact: `odm:CodeList`, `omop:Vocabulary`, `fhir:ValueSet`; close: `skos:Collection`, `sdmx:ItemScheme`, `qb:codeList`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `dataType` | `DataType` | 0..1 | The data type for the values in the code list |
| `formatName` | `string` | 0..1 | Name of a standard format definition |
| `codeListItems` | `CodeListItem` | 0..* | The individual values that make up this CodeList. The type of CodeListItem included determines its behaviour |
| `externalCodeList` | `Resource` | 0..1 | Reference to a code list that is defined externally to this study |

#### CodeListItem

A structured member of a CodeList that extends the Coding class with additional context-specific properties

Mappings (exact: `odm:CodeListItem`; close: `usdm:AliasCode`, `usdm:ResponseCode`, `fhir:CodeableConcept`, `omop:Concept`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `codedValue` | `string` | 1..1 | The value of the CodeListItem before decoding |
| `decode` | `string` | 0..1 | The decoded value of the CodeListItem |
| `description` | `string` or `TranslatedText` | 0..1 | A detailed description of the code (e.g., for documentation purposes) |
| `coding` | `Coding` | 0..1 | The dictionary definition of the CodeListItem |
| `aliases` | `string` or `TranslatedText` | 0..* | Alternative labels for the code (ODM Alias, skos:altLabel) |
| `weight` | `decimal` | 0..1 | Numeric significance of the code (e.g., for scoring) |
| `other` | `boolean` | 0..1 | Flag to indicate that the term represents "other" content |

#### Coding

A semantic reference that provides standardized codes and their meanings from controlled vocabularies

Mappings (exact: `odm:Coding`, `usdm:Code`, `fhir:Coding`; close: `omop:Concept`, `skos:Concept`, `skos:Label`, `sdmx:Code`, `sdmx:Concept`, `sdmx:ISOConceptReference`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `code` | `string` | 1..1 | The code value |
| `decode` | `string` or `TranslatedText` | 0..1 | Human-readable meaning |
| `codeSystem` | `string` | 1..1 | The code system identifier |
| `codeSystemVersion` | `string` | 0..1 | The code system version |
| `aliasType` | `AliasPredicate` | 0..1 | How this coding is related in the context of its parent element |

#### Dictionary

A dictionary that defines a set of codes and their meanings

Is a `IdentifiableElement`. Mixes in `Versioned`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `terms` | `Coding` | 0..* | Terms in this dictionary - leave this empty in most cases to keep the file small |
| `publishedBy` | `Organization` or `string` | 0..1 | Associates the Data Provider that reports/publishes the data. |

#### Alias

An alternative name for an element in a named context, such as the SDTM annotation of a CRF field or the USDM identifier of a form.

Mappings (exact: `odm:Alias`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `context` | `string` | 1..1 | The context in which the alias name applies, for example SDTM, CDASH, USDM or prompt. |
| `name` | `string` | 1..1 | The alias name in that context. |

#### Translation

A text representation that provides content in a specific language, used for multilingual support

Mappings (exact: `odm:TranslatedText`, `sdmx:InternationalString`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `language` | `string` | 1..1 | The language of the translation |
| `value` | `string` | 1..1 | The translated text |

#### TranslatedText

A container of the language-specific translations of a single piece of text (a set of localised strings), as opposed to one Translation.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `translations` | `Translation` | 0..* | |

#### ReifiedConcept

A canonical information layer that makes abstract concepts explicit and referenceable, showing how different data implementations represent the same underlying meanings through a star schema structure with multiple properties

Is a `GovernedElement`. Mixes in `Versioned`. Mappings (close: `sdmx:MetaDataStructureDefinition`, `sdmx:Concept`, `osb:Activity`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `properties` | `ConceptProperty` | 0..* | Properties of the reified object, which can be other governed elements or simple values |

#### ConceptProperty

A reified property concept that exists within the context of its containing topic concept

Is a `GovernedElement`. Mappings (close: `sdmx:MetaDataAttribute`, `sdmx:Concept`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `minOccurs` | `integer` | 0..1 | Minimum number of occurrences of this property in the context. Set to >0 to mandate some number of occurrences |
| `maxOccurs` | `integer` | 0..1 | Maximum number of occurrences of this property in the context. Leave empty for unbounded. Set to 0 to disable property |
| `codeList` | `CodeList` | 0..1 | Reference to a CodeList that constrains the values of this property |

#### AliasPredicate (enumeration)

An enumeration that defines permissible values for the relationship between an element and its alias

| Value | Meaning |
| --- | --- |
| `EXACT_SYNONYM` | Codes have identical meaning e.g. "diabetes mellitus" and "DM" |
| `RELATED_SYNONYM` | Codes are related but not equivalent e.g. "diabetes" and "mellitus" |
| `BROAD_SYNONYM` | Target is broader than source e.g. "diabetes" is broader than "type 2 diabetes" |
| `NARROW_SYNONYM` | Target is narrower than source e.g. "type 2 diabetes" is narrower than "diabetes" |

### 4.6 Questions for the reviewer

1. `CodeListItem` is not identifiable and has no OID. Is it ever referenced from elsewhere, for example by a range check or a where clause?
2. `CodeListItem.decode` is a plain string, while `Coding.decode` and labels allow `TranslatedText`. Define-XML Decode is translated text. Should `decode` allow translations?
3. `CodeListItem.aliases` allows strings and translated text but not `Alias`, unlike `Labelled.aliases`. Should they match?
4. `CodeList.codeListItems` says "the type of CodeListItem included determines its behaviour", but there is only one type. Define-XML distinguishes EnumeratedItem from CodeListItem. How is that expressed?
5. `Dictionary.publishedBy` mentions "the Data Provider", which reads like SDMX wording. What is meant here?
6. `ConceptProperty` has no data type. Should a property say what kind of value it holds?
7. The `ReifiedConcept` description mentions a "star schema". Is there a plainer definition for the spec?

## 5. Timing and events

_Review in [#87](https://github.com/cdisc-org/DataExchange-DDS/issues/87)._

Timing and events place data in the study schedule.

### 5.1 Study events

A `StudyEvent` is a visit or other event in the schedule, with the forms collected at it. Its `type` (Scheduled, Unscheduled or Common) is required. `itemGroups` references the Form item groups collected at the event, `repeating` says whether a subject can have the event more than once, and `category` can hold its epoch. `occurrence` points to a `NominalOccurrence` that says when the event happens, and `collectionExceptionCondition` to a condition under which it need not take place.

### 5.2 Nominal occurrences and timings

A `NominalOccurrence` is a named point in the study, such as a planned visit or an adverse event, with a required `timing`. A `Timing` has a required `type` (Fixed, Before or After) and `value`. A relative timing names the occurrences it is measured from or to, and may give a window (`windowLower`, `windowUpper`), a `frequency` and an `imputation` method. `recalled` marks a timing reported from memory.

### 5.3 Reference

#### Timing

A temporal element that describes the timing of an event or occurrence, which can be absolute, relative, or nominal

Is a `IdentifiableElement`. Mappings (exact: `usdm:Timing`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `type` | `TimingType` | 1..1 | The type of timing: Fixed, Before (Relative), or After (Relative). |
| `isNominal` | `boolean` | 0..1 | Indicates whether the timing is nominal (event-based) or not. |
| `value` | `string` | 1..1 | The value of the timing, which can be a date/time, duration, or event reference. |
| `relativeTo` | `NominalOccurrence` | 0..1 | Reference to the event or occurrence that this timing is relative to. |
| `relativeFrom` | `NominalOccurrence` | 0..1 | Reference to the event or occurrence that this timing is relative to. |
| `windowLower` | `datetime` | 0..1 | Start date/time of the timing |
| `windowUpper` | `datetime` | 0..1 | End date/time of the timing |
| `recalled` | `boolean` | 0..1 | Indicates whether the timing is recalled or not (recalled timings are less reliable). |
| `frequency` | `string` | 0..1 | Frequency. Use dose frequency terminology e.g. "BID" if applicable. |
| `imputation` | `Method` | 0..1 | The imputation method used for the Timing. |

#### NominalOccurrence

An event element that represents occurrences such as planned or unplanned encounters or adverse events

Is a `GovernedElement`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `timing` | `Timing` | 1..1 | A named event reference, that can nest further named timing references. |
| `event` | `string` | 0..1 | The ID of the event in a Schedule. |
| `condition` | `Condition` | 0..* | A condition that must be met for this occurrence to be valid. |

#### StudyEvent

A study event, such as a scheduled visit, and the forms collected at it. NominalOccurrence gives its timing; StudyEvent adds the forms and the ODM StudyEventDef attributes.

Is a `GovernedElement`. Mappings (close: `odm:StudyEventDef`, `usdm:Encounter`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `type` | `StudyEventType` | 1..1 | Whether the event is scheduled, unscheduled, or common to all visits. |
| `repeating` | `boolean` | 0..1 | Whether the event can occur more than once for a subject (ODM StudyEventDef/@Repeating). |
| `category` | `string` | 0..1 | Category of the event, such as the study epoch it falls in (ODM StudyEventDef/@Category). |
| `itemGroups` | `ItemGroup` | 0..* | References to the Form item groups collected at this event (ODM v1.3.2 FormRef, ODM v2.0 ItemGroupRef). |
| `occurrence` | `NominalOccurrence` | 0..1 | When the event occurs. |
| `collectionExceptionCondition` | `Condition` | 0..1 | Condition under which the event need not take place (ODM StudyEventRef/@CollectionExceptionConditionOID). |

#### TimingType (enumeration)

An enumeration that defines CDISC timing type values indicating the temporal relationship of an observation to a reference point

| Value | Meaning |
| --- | --- |
| `After` | NCIT:C201356 |
| `Before` | NCIT:C201357 |
| `Fixed` | NCIT:C201358 |

#### StudyEventType (enumeration)

The type of a study event (ODM StudyEventDef/@Type).

| Value | Meaning |
| --- | --- |
| `Scheduled` | A planned visit. |
| `Unscheduled` | A visit that was not planned. |
| `Common` | Data collected across visits, such as adverse events or concomitant medications. |

### 5.4 Questions for the reviewer

1. No code uses `Timing` or `NominalOccurrence` yet. Do they cover what the CRF and DTA use cases need, and how do they map to USDM Timing and ScheduledActivityInstance?
2. `Timing.relativeTo` and `relativeFrom` have the same definition. What is the difference?
3. `windowLower` and `windowUpper` are datetimes. USDM windows are durations relative to the anchor (for example -P2D). Which is meant?
4. `Timing.value` is required even for a nominal timing. What should a producer put there?
5. `NominalOccurrence.timing` is required and `Timing.relativeTo` references a `NominalOccurrence`. Is the intended structure a chain of occurrences, and where does it start?
6. `Timing` is not governed, so it cannot carry comments or provenance. Is that deliberate?

## 6. Conditions and value-level metadata

_Review in [#88](https://github.com/cdisc-org/DataExchange-DDS/issues/88)._

Conditions describe when something applies or whether a value is acceptable. They drive Define-XML value-level metadata, ODM collection exceptions and edit checks.

### 6.1 Where clauses

A `WhereClause` describes a situation, such as "VSTESTCD is SYSBP", by a list of `conditions` that must all hold. Item groups, items, parameters and analyses refer to where clauses through `applicableWhen`; several referenced where clauses combine with OR.

### 6.2 Conditions

A `Condition` is a reusable, nestable boolean expression. It is true when its parts, combined by its `operator`, are true. The parts are `rangeChecks`, child `conditions` and `expressions`. With `AND` all parts must hold, with `OR` at least one, and with `NOT` none. With `EXPRESSION`, the condition is evaluated by its formal expression instead. When no operator is given, a condition with an expression uses `EXPRESSION` and one without uses `AND`. `implementsCondition` can name an external condition, such as a USDM condition, that this one implements.

### 6.3 Range checks

A `RangeCheck` compares the value of an `item` with its `checkValues` using a `comparator` (LT, LE, GT, GE, EQ, NE, IN or NOTIN). If no item is named, the check applies to the enclosing context, such as the item that holds it. `softHard` says whether a failed check is an error (Hard) or a warning (Soft). Range checks are used both inside conditions (as the tests of a where clause) and on items (as edit checks).

### 6.4 Reference

#### WhereClause

A conditional element that describes the circumstances under which a containing context applies, linking conditions to structures where they are used

Is a `GovernedElement`. Mappings (close: `sdmx:AttachmentConstraint`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `conditions` | `Condition` | 0..* | Logical conditions that apply in this context (combined with AND) |

#### Condition

A reusable, composable, and nestable logical construct allowing for complex expressions. Conditions are most useful when given a meaningful name and linked to Study Definitions.

Is a `GovernedElement`. Mappings (close: `odm:ConditionDef`, `usdm:Condition`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `rangeChecks` | `RangeCheck` | 0..* | Range checks that compose this condition |
| `implementsCondition` | `string` | 0..1 | Reference to a external (e.g. USDM) condition definition that this implements |
| `expressions` | `FormalExpression` | 0..* | Logical expression, resolving to a boolean, that implements this condition in a specific context |
| `operator` | `LogicalOperator` | 0..1 | Logical operator for combining child conditions or range checks. Defaults to ALL if not specified. |
| `conditions` | `Condition` | 0..* | Child conditions to combine using the operator. Multiple conditions are composed according to the operator (AND/OR/NOT). Rearrange and nest to compose XOR, or combinations of AND and OR. Unless the operator is EXPRESSION, in which case the formalExpression is used instead. Use OID references to reuse conditions defined elsewhere. |

#### RangeCheck

A validation element that performs a simple comparison check between a referenced item's value and specified values, resolving to a boolean result

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `comparator` | `Comparator` | 0..1 | The type of comparison to be performed |
| `checkValues` | `string` | 0..* | Values to compare against |
| `item` | `Item` or `Dimension` or `Measure` or `DataAttribute` | 0..1 | Reference to the Item element whose value is being checked. If not specified, check applies to the enclosing context |
| `softHard` | `SoftHard` | 0..1 | Indicates whether a validation check is an error ("Hard") or a warning ("Soft") |
| `expressions` | `FormalExpression` | 0..* | A formal expression for complex checks |
| `operator` | `LogicalOperator` | 0..1 | Logical operator for combining child conditions or range checks. Defaults to ALL if not specified. |

#### Comparator (enumeration)

An enumeration that defines the types of comparison operations available for a RangeCheck

| Value | Meaning |
| --- | --- |
| `LT` | Less than |
| `LE` | Less than or equal |
| `GT` | Greater than |
| `GE` | Greater than or equal |
| `EQ` | Equal |
| `NE` | Not equal |
| `IN` | In set |
| `NOTIN` | Not in set |

#### LogicalOperator (enumeration)

Logical operators for combining conditions in Boolean expressions. For complex expressions, use the EXPRESSION value.

| Value | Meaning |
| --- | --- |
| `EXPRESSION` | Evaluate condition using expression. Default if expression is present. |
| `AND` | All child conditions must be true (all_of). Default if expression is not present. |
| `OR` | At least one child condition must be true (any_of). |
| `NOT` | Negates the child condition(s) (not_any_of). |

#### SoftHard (enumeration)

An enumeration that indicates whether a validation check should be treated as an error or a warning

| Value | Meaning |
| --- | --- |
| `Soft` | Warning |
| `Hard` | Error |

### 6.5 Questions for the reviewer

1. `Condition.operator` says it "defaults to ALL", but `LogicalOperator` has no ALL value. The enumeration's descriptions give the defaults used in 6.2. Which is right?
2. `RangeCheck` has an `operator` but no child conditions. What does it combine?
3. `RangeCheck.item` includes `Dimension`, `Measure` and `DataAttribute` in its range. Should they go if SDMX is removed?
4. `checkValues` are strings, so a check cannot compare one item with another item. Is that needed (for example an end date after a start date), or is a formal expression the intended way?
5. Should a where clause be allowed to use OR or NOT within itself, or must that always go through a nested condition?

## 7. Methods and derivations

_Review in [#89](https://github.com/cdisc-org/DataExchange-DDS/issues/89)._

Methods say how a value is computed, and origins say where it comes from. Together they carry the derivation and lineage that the [Traceability Specification](traceability.md) builds on.

### 7.1 Methods

A `Method` is a reusable procedure, referenced from items through `Item.method`. Its `type` is Computation, Imputation, Transformation, Analysis or Display. Its `signature` lists its ordered input `parameters` and `returnValues`; the signature governs its expressions. `expressions` hold the executable or descriptive forms of the method, and `documents` cite documents that describe it. `implementsConcept` names a derivation concept it implements.

### 7.2 Formal expressions

A `FormalExpression` holds exactly one of an inline `expression` or an `externalCodeLib`, a routine in an external code library named by `library`, `method` and `ref`. Its `context` names the language and version, such as Python 3.12 or SAS 9.4, so a run can be tied to the expression it executed.

### 7.3 Parameters and return values

A `Parameter` is a named, typed input. It may be bound to a `value`, have a `defaultValue`, be restricted by `codeList` and `conditions`, and read `items` in this instance or a linked one. Where a derived item's method reads items, those items must equal the item's source items. A `ReturnValue` describes an output. `orderNumber` gives the position of each in the signature, starting at 1.

### 7.4 Origins and source items

An item's `Origin` says where its value comes from: its `type` (Collected, Derived, Assigned, Protocol, Predecessor, Not Available or Other), its `source` (Investigator, Sponsor, Subject or Vendor), the `sourceItems` it is taken from and any `documents` that describe it. Lineage is recorded backward, on the consumer: an item names its sources, and a source never lists its consumers. The origin type fixes what lineage is required:

| Origin type | Source items | Method | Starts a chain |
| --- | --- | --- | --- |
| Collected | Optional | Not stated in the model | When it names no source items |
| Assigned | Optional | No | When it names no source items |
| Protocol | None | No | Yes |
| Not Available | None | No | Yes |
| Derived | At least one | Required | Never |
| Predecessor | Exactly one | No | Never |
| Other | Optional | Optional, must cite a document | Never completes a chain on its own |

A `SourceItem` names an `item`, locally or as a qualified OID in a linked instance, and may name the method `parameter` it feeds. It can instead point to a document, a resource or a coding.

### 7.5 Reference

#### Method

A reusable computational procedure that describes how to derive values and can be referenced by Items. Analysis and Derivation concepts can be implemented by a Method. Properties can be referenced by Parameters in its expressions.

Is a `GovernedElement`. Mappings (exact: `odm:MethodRef`, `odm:MethodDef`; close: `fhir:Expression`, `omop:Transformation`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `type` | `MethodType` | 0..1 | The type of method e.g. Computation, Imputation, Transformation. |
| `signature` | `MethodSignature` | 0..1 | Parameters and return values of this method. The signature governs its expressions. |
| `expressions` | `FormalExpression` | 0..* | Formal expressions used by this method |
| `documents` | `DocumentReference` | 0..* | Reference to a document that describes this method in detail. |
| `implementsConcept` | `ReifiedConcept` | 0..1 | Reference to a specific concept that this Method implements. |

#### MethodSignature

The inputs and outputs of a Method: its named, typed and ordered parameters and return values.

Mappings (exact: `odm:MethodSignature`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `parameters` | `Parameter` | 0..* | Inputs of the method |
| `returnValues` | `ReturnValue` | 0..* | Outputs of the method |

#### FormalExpression

A computational element that defines the execution of a data derivation within a specific context

Is a `IdentifiableElement`. Exactly one of: `{'expression': {'required': True}}`, `{'externalCodeLib': {'required': True}}`. Mappings (exact: `odm:FormalExpression`, `odm:FormalExpressionRef`, `fhir:Expression`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `context` | `string` | 0..1 | The specific context within the containing element to which this formal expression applies. For an executable expression, name the language and its version, for example Python 3.12 or SAS 9.4, so that a run can be tied to the expression it executed. |
| `expression` | `string` | 0..1 | The actual text of the formal expression (renamed from 'code' for disambiguation). Exactly one of expression or externalCodeLib is present. |
| `externalCodeLib` | `ExternalCodeLib` | 0..1 | Reference to an implementation in an external code library, used instead of inline code. Exactly one of expression or externalCodeLib is present. |
| `returnType` | `string` | 0..1 | Return type of the expression |
| `parameters` | `Parameter` | 0..* | Parameters used in the expression |
| `returnValue` | `ReturnValue` | 0..1 | Return value details |
| `externalCodeLibs` | `Resource` | 0..* | External code libraries referenced Deprecated: Use externalCodeLib. ODM v2.0 allows one ExternalCodeLib per FormalExpression. |

#### ExternalCodeLib

A reference to a routine in an external code library that implements a formal expression.

Mixes in `Versioned`. Mappings (exact: `odm:ExternalCodeLib`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `library` | `string` | 1..1 | Name of the code library, e.g. sdtm.oak |
| `method` | `string` | 0..1 | Routine within the library, e.g. derive_study_day |
| `ref` | `string` | 0..1 | Reference into the library, such as a file path or anchor |

#### Parameter

A variable element that describes an input used in a formal expression

Is a `IdentifiableElement`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `dataType` | `DataType` | 0..1 | The data type of the parameter. |
| `codeList` | `CodeList` | 0..* | A list of allowed values for the parameter. |
| `value` | `string` | 0..1 | A specific bound value for the parameter. |
| `defaultValue` | `string` | 0..1 | A default value for the parameter. |
| `items` | `Item` or `Dimension` or `Measure` or `DataAttribute` | 0..* | The items the parameter reads, as local OIDs or qualified OIDs (prefix:OID) into a linked instance. For a Derived item, the items its method's parameters read must equal its source items. |
| `conceptProperty` | `ConceptProperty` | 0..* | Reference to a specific concept property that this parameter represents or modifies. |
| `applicableWhen` | `WhereClause` | 0..* | References to different situations that define when this parameter is applicable or required in the containing expression. Multiple whereClauses are combined with OR logic: the parameter applies if ANY referenced WhereClause matches. Within each WhereClause, conditions are combined with AND logic. Example: applicableWhen: ["WC.ADULT", "WC.PEDIATRIC"] means the parameter is needed when (all conditions in WC.ADULT are true) OR (all conditions in WC.PEDIATRIC are true). |
| `conditions` | `Condition` | 0..* | Validation conditions that constrain this parameter's value beyond controlled terminology. Multiple conditions are combined with AND logic: all must be satisfied. Use these for parameter validation rules, distinct from applicableWhen which determines if the parameter is needed at all. Example: A parameter AGE might have conditions ensuring it's >= 0 and <= 120. or conditions might make up part of a componsed expression. |
| `required` | `boolean` | 0..1 | Indicates whether this parameter must be provided when the containing expression is evaluated (technical constraint). Default `False`. |
| `orderNumber` | `integer` | 0..1 | Position of the parameter in its method signature, starting at 1 Minimum 1. |

#### ReturnValue

An output specification that defines the details of what a formal expression returns

Is a `IdentifiableElement`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `dataType` | `DataType` | 0..1 | The data type of the return value. |
| `valueList` | `string` | 0..* | A list of possible return values. |
| `orderNumber` | `integer` | 0..1 | Position of the return value in its method signature, starting at 1 Minimum 1. |

#### Origin

A provenance element that describes the source of data for an item. Lineage is recorded backward, on the consumer: an item names its source items, and a source never lists its consumers. The origin type fixes what lineage the item must state (see OriginType). A chain of source items is complete when every path back from an item ends at an item with no source items whose origin type is Collected, Assigned, Protocol, or Not Available.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `type` | `OriginType` | 0..1 | The type of origin: Assigned, Collected, Derived, Protocol, Predecessor, Not Available, or Other. |
| `source` | `OriginSource` | 0..1 | The source of the data, such as Investigator, Sponsor, Subject, or Vendor. |
| `sourceItems` | `SourceItem` | 0..* | The items this item's value comes from, locally or in a linked instance. Derived origins name at least one, Predecessor origins exactly one, and Collected or Assigned origins may name the upstream item, such as the eCRF field an SDTM variable was collected through. |
| `documents` | `DocumentReference` | 0..* | Reference to a document that describes this origin in detail. |

#### SourceItem

A data source that provides the origin of information for an item

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `item` | `Item` | 0..1 | Reference to the source item. An unqualified OID is local. A qualified OID, prefix:OID, refers to an item in the linked instance declared in MetaDataVersion.linkedInstances with that prefix, for example crf:IT.CRF.SYSBP_VSORRES. |
| `document` | `DocumentReference` | 0..* | Reference to an external document |
| `resource` | `Resource` or `string` | 0..* | Path to a resource (e.g. File, FHIR datasource) that is the source of this item |
| `coding` | `Coding` | 0..* | A coding that describes the source of the item |
| `parameter` | `string` | 0..1 | Name of the parameter, in the signature of the owning item's method, that this source item feeds. |

#### MethodType (enumeration)

An enumeration that defines the types of computational methods available for data processing

| Value | Meaning |
| --- | --- |
| `Computation` | Mathematical computation using values of other items. |
| `Imputation` | Assignment of a value based on a estimation (imputation) procedure. |
| `Transformation` | Transformation of the item's value according to a standard algorithm, such as a change in units. |
| `Analysis` | Creation of analysis results dataset. |
| `Display` | Creation of rendered output for display. |

#### OriginType (enumeration)

An enumeration that defines the types of origins for data items. Values sourced from NCI Thesaurus subset C170449. Each description ends with what the origin type requires for lineage: whether the item names source items, whether it has a method, and whether it can start a chain of source items.

| Value | Meaning |
| --- | --- |
| `Assigned` | A value that is derived through designation, such as values from a look up table or a label on a CRF. Lineage: source items optional, for example the field whose value determined the assignment; no method. Starts a chain when it names no source items. |
| `Collected` | A value that is actually observed and recorded by a person or obtained by an instrument. Lineage: source items optional; an SDTM variable collected through an eCRF field or a data transfer field names that upstream item. Starts a chain when it names no source items. |
| `Derived` | A value that is calculated by an algorithm or reproducible rule, and which is dependent upon other data values. Lineage: at least one source item and a method are required, and the items the method reads must equal the source items. Never starts a chain. |
| `Not Available` | A value that is not discoverable or accessible. Lineage: no source items and no method. Starts a chain. |
| `Other` | Different than the one(s) previously specified or mentioned. (NCI) Lineage: source items and method optional; must cite a document. Never completes a chain on its own. |
| `Predecessor` | A value that is copied from another variable. Lineage: exactly one source item and no method. Never starts a chain. |
| `Protocol` | A value that is included as part of the study protocol. Lineage: no source items and no method; should implement the USDM element it comes from. Starts a chain. |

#### OriginSource (enumeration)

An enumeration that defines the sources of data origin Values sourced from NCI Thesaurus subset C170450.

| Value | Meaning |
| --- | --- |
| `Investigator` | NCIT:C25936 |
| `Sponsor` | NCIT:C70793 |
| `Subject` | NCIT:C41189 |
| `Vendor` | NCIT:C68608 |

### 7.6 Questions for the reviewer

1. `Method.type` is optional, but Define-XML requires it. Should the base model require it?
2. Method types `Analysis` and `Display` overlap with the `Analysis` class (Section 9). When is a Method of type Analysis used instead of an Analysis?
3. `FormalExpression` has its own `parameters`, `returnValue` and `returnType`, and `Method` has a `signature`. When both are present, which governs?
4. `FormalExpression.externalCodeLibs` is deprecated. Can it be removed before v0.1.0?
5. `Parameter.codeList` is multivalued. What does a list of code lists mean for one parameter?
6. `Parameter.items` includes SDMX classes in its range. Should they go if SDMX is removed?
7. `Origin.type` is optional, but the lineage rules depend on it. Should it be required?
8. `Item.origin` is multivalued. What does an item with two origins mean, and how do the lineage rules apply?
9. `OriginType` says Assigned has no method but is silent for Collected. May a Collected item have a method?
10. Collected origins in Define-XML cite aCRF pages. Is that `Origin.documents` with `DocumentReference.pages`, or `SourceItem.document`?

## 8. Data products and agreements

_Review in [#90](https://github.com/cdisc-org/DataExchange-DDS/issues/90)._

These classes describe data as something supplied and consumed: who provides it, under what agreement, through which services and in which formats. They follow the W3C DCAT and DPROD vocabularies and, for agreements, the SDMX provision model.

### 8.1 Data products

A `DataProduct` is a purpose-driven assembly of datasets and services with an owner (`dataProductOwner`) and a `lifecycleStatus` (Ideation, Design, Build, Deploy or Consume). It defines the boundary of accountability between producers and consumers. Its input and output ports are `DataService` elements; its input and output interfaces are described by dataflows before concrete datasets exist, and by datasets once they do. `hasPolicy` lists the policies that govern its use.

### 8.2 Distributions and services

A `Distribution` is one way of getting a dataset: a `format`, the `conformsTo` specification and an `accessService`. A `DataService` is an API or endpoint, with a `protocol` and a `securitySchemaType`. `DataService` extends `Resource`.

### 8.3 Providers and agreements

A `DataProvider` is an organization that supplies data. A `ProvisionAgreement` records an agreement between a `provider` and a `consumer` covering a dataflow and a `source`.

### 8.4 Resources and documents

A `Resource` is an external source of data, such as an ODM file or a FHIR server, with a `resourceType`, the `attribute` that holds the value and `selection` expressions that pick out the data. A `DocumentReference` points to a document, such as an annotated CRF or a reviewer's guide, with its `title`, Define-XML `leafID`, specific `pages` and its `relationship` to the referencing element.

### 8.5 Reference

#### DataProduct

A governed collection that represents a purpose-driven assembly of datasets and services with an owning team and lifecycle. The DataProduct defines the boundary of accountability between data producers and consumers.

Is a `GovernedElement`. Mixes in `Versioned`. Mappings (exact: `dprod:DataProduct`, `dcat:DataService`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `dataProductOwner` | `User` or `Organization` or `string` | 0..1 | The person or team accountable for this data product |
| `domain` | `string` | 0..1 | The functional domain or business area this product serves |
| `lifecycleStatus` | `DataProductLifecycleStatus` | 0..1 | Current lifecycle status of the data product |
| `inputPort` | `DataService` | 0..* | Services that provide input into this data product |
| `outputPort` | `DataService` | 0..* | Services that expose output from this data product |
| `inputDataflow` | `Dataflow` | 0..* | Description of the input interface before concrete Datasets exist. Dataflows referenced here represent the demand side of a ProvisionAgreement. |
| `outputDataflow` | `Dataflow` | 0..* | Description of the output interface before concrete Datasets exist. Dataflows referenced here represent the supply side of a ProvisionAgreement. |
| `inputDataset` | `Dataset` | 0..* | Source datasets used by the data product |
| `outputDataset` | `Dataset` | 0..* | Output datasets produced by the data product |
| `hasPolicy` | `string` | 0..* | Policies governing the use and access of the data product |

#### Distribution

A technical representation that provides a specific format or access method for a dataset

Mappings (exact: `dprod:Distribution`, `dcat:Distribution`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `accessService` | `DataService` | 0..1 | Service that provides access to this distribution |
| `conformsTo` | `string` or `DataStructureDefinition` | 0..1 | The standard or specification the distribution conforms to |
| `isDistributionOf` | `Dataset` | 0..1 | Dataset this distribution represents |
| `format` | `string` | 0..1 | File format or serialization used in the distribution |

#### DataService

A service element that provides an API or endpoint for serving or receiving data

Is a `Resource`. Mappings (exact: `dprod:DataService`, `dcat:DataService`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `isAccessServiceOf` | `Distribution` | 0..1 | Distribution(s) for which this service provides access |
| `protocol` | `string` | 0..1 | Protocol used by the service (e.g., HTTPS, FTP) |
| `securitySchemaType` | `string` | 0..1 | Security or authentication method used (e.g., OAuth2) |

#### DataProvider

An organization element that provides data to a Data Consumer, which can be a sponsor, site, or any other entity that supplies data

Is a `Organization`. Mappings (close: `sdmx:DataProvider`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `providesDataFor` | `Dataflow` | 0..* | The Dataflows that this provider supplies data for |
| `provisionAgreements` | `ProvisionAgreement` | 0..* | The ProvisionAgreements that this provider has with Data Consumers |
| `source` | `Resource` | 0..* | Association to a data source |

#### ProvisionAgreement

An agreement element that describes the contractual relationship between a Data Provider and a Data Consumer regarding data provision

Is a `GovernedElement`. Mixes in `Versioned`. Mappings (close: `sdmx:ProvisionAgreement`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `provider` | `DataProvider` | 0..1 | The Data Provider that is part of this agreement |
| `consumer` | `DataProduct` or `Organization` or `string` | 0..1 | The Data Consumer that is part of this agreement |
| `dataFlow` | `Dataflow` | 0..1 | The Dataflow that is covered by this agreement |
| `source` | `Resource` | 0..1 | The source of the data provided under this agreement |

#### Resource

An external reference that serves as the source for a Dataset, ItemGroup, or Item

Is a `IdentifiableElement`. Mixes in `Versioned`. Mappings (close: `odm:Resource`).

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `resourceType` | `string` | 0..1 | Type of resource (e.g., "ODM", "HL7-FHIR", "HL7-CDA", "HL7-v2", "OpenEHR-extract") |
| `attribute` | `string` | 0..1 | Field provided by the Name attribute where the data or information can be obtained. Examples are "valueQuantity.value" or "valueQuantity.unit". |
| `selection` | `FormalExpression` | 0..* | Machine-executable instructions for selecting data from the resource. |

#### DocumentReference

A comprehensive reference element that points to an external document, combining elements from ODM and FHIR

Is a `IdentifiableElement`. Mixes in `Versioned`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `title` | `string` | 0..1 | Document title |
| `leafID` | `string` | 0..1 | Leaf identifier for document reference in Define-XML |
| `pages` | `integer` | 0..* | Reference to specific pages in a PDF document |
| `relationship` | `string` | 0..1 | Relationship to the referencing entity |

#### DataProductLifecycleStatus (enumeration)

An enumeration that defines the lifecycle stages for a DataProduct

| Value | Meaning |
| --- | --- |
| `Ideation` |  |
| `Design` |  |
| `Build` |  |
| `Deploy` |  |
| `Consume` |  |

### 8.6 Questions for the reviewer

1. SDMX is expected to be removed. `DataProduct`, `Distribution`, `DataProvider` and `ProvisionAgreement` reference `Dataset`, `Dataflow` and `DataStructureDefinition`. What replaces them, for example an `ItemGroup` of type Table?
2. Only `DocumentReference` is used by code today. Do the DTA use case (#34, #56) and its provider-consumer agreement fit `DataProvider` and `ProvisionAgreement`, or does the DTA need its own classes?
3. MetaDataVersion holds `dataProducts` but no collection for providers, agreements, distributions or services. Where do they live?
4. `DataProduct` maps exactly to both `dprod:DataProduct` and `dcat:DataService`. Is the DCAT mapping right?
5. `DataService.isAccessServiceOf` is single-valued but described as "Distribution(s)".
6. `DocumentReference.pages` is a list of integers. Define-XML PDFPageRef also allows page ranges and named destinations. Is that needed?
7. `DataProductLifecycleStatus` values have no definitions. Where do they come from?

## 9. Analysis and displays

_Review in [#93](https://github.com/cdisc-org/DataExchange-DDS/issues/93)._

Analyses and displays carry analysis results metadata, in the spirit of CDISC Analysis Results Standard (ARS) and Define-XML analysis results metadata.

### 9.1 Analyses

An `Analysis` is a `Method` with analysis-specific metadata: the `analysisReason` and `analysisPurpose`, the generic `analysisMethod` it applies, the `inputData` it reads (item groups or slices, local or in a linked instance) and `applicableWhen` conditions such as a population or a time period. As a method, it can have a signature and expressions, which may be generic or implementation-specific. If a parameter reads an analysis variable, the item group that holds that variable should be listed in `inputData`.

### 9.2 Displays

A `Display` is a rendered output of an analysis result, such as a table, listing or figure. It names its `analysis`, its `displayType` and the `location` documents that contain it. Validator rule LN-13 requires a display to reference an analysis that resolves.

### 9.3 Reference

#### Analysis

Analysis extends Method to capture analysis-specific metadata including the reason for analysis, its purpose, and data traceability for the results used. Expressions and parameters from Method can be generic or implementation-specific.

Is a `Method`. Mixes in `Versioned`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `analysisReason` | `string` | 0..1 | The reason this analysis was performed. |
| `analysisPurpose` | `string` | 0..1 | The purpose or role of this analysis in the study. |
| `analysisMethod` | `Method` | 0..1 | Generic method used to perform this analysis. |
| `applicableWhen` | `WhereClause` | 0..* | The conditions (e.g. population, time period etc.) that must be met for this analysis to be applicable. |
| `inputData` | `ItemGroup` or `Dataset` | 0..* | Datasets or slices/subsets of datasets asked for by this analysis, as local OIDs or qualified OIDs (prefix:OID) into a linked instance. If a Item is referenced by a Parameter e.g. Analysis Variable, make sure to include its parent ItemGroup here. |

#### Display

A rendered output of an analysis result.

Is a `GovernedElement`. Mixes in `Versioned`.

| Slot | Range | Card. | Definition |
| --- | --- | --- | --- |
| `analysis` | `Analysis` | 0..1 | Analysis result this display represents. |
| `displayType` | `string` | 0..1 | The type of display this result represents. e.g. table, listing, figure, dashboard. |
| `location` | `DocumentReference` | 0..* | Reference to documents / location containing the display. |

### 9.4 Questions for the reviewer

1. `Display.analysis` is optional in the model, but validator rule LN-13 requires it. Should the model require it?
2. How do `Analysis` and `Display` map to ARS (AnalysisMethod, Analysis, Output, Display, OperationResult)? ARS separates the method, the analysis and the result. Is a class for results needed (#31)?
3. `analysisReason` and `analysisPurpose` are free text. ARS and Define-XML ARM use controlled terminology for both. Should they be bound to code lists?
4. `Analysis.inputData` includes `Dataset` in its range. Should it go if SDMX is removed?
5. `Display.displayType` is free text. Should it be an enumeration (table, listing, figure)?
