# DDS Traceability Specification

**How DDS instances record data lineage and metadata provenance, link to one another, and are checked**

| | |
|---|---|
| Status | Draft |
| Version | 0.1.0 |
| Base model | Data Definition Specification (DDS), LinkML representation (`https://cdisc.org/dds`) |
| Reference implementation | [`tools/dds`](../tools/dds/README.md): `dds validate`, `dds trace`, `dds split`, `dds merge` |
| Demonstrator | [`examples/traceability`](../examples/traceability/README.md) |

---

## 1. Introduction

### 1.1 Scope

This specification defines how a DDS instance records where its content comes from, at two levels:

- **Data lineage**: which items each variable is sourced from, by which method, back to the point where the
  data enters the study (an eCRF field, a protocol value, an assignment). Lineage can cross from one DDS
  instance to another.
- **Metadata provenance**: what the instance was generated from (inputs and their versions), by which
  activities (tools, versions, people, AI agents), and which external specification element each DDS
  element implements.

It defines the model constructs for both, how instances identify and link to each other, the rules a
validator applies, and what a trace reports. It also defines the root conformance claim's validation, which
the [Profiling Specification](profiling.md) §9 introduces.

It does not define execution provenance (a record of the pipeline runs that produce datasets from a DDS).
That belongs in a run record kept beside the DDS; Section 11 says what v1.0 must keep stable for it.

### 1.2 Conventions

The keywords **must**, **must not**, **should** and **may** are used in their conventional sense. Slot and
class names are those of the base model (`model/dds.yaml`). JSON examples show the serialized form that the
profiles' JSON Schemas validate. The reference implementation's behavior is normative where this text says
how a rule is applied; where the two differ, this text governs and the implementation is wrong.

### 1.3 Design principles

1. **Lineage is recorded backward, on the consumer.** A target item names its sources; a source never lists
   its consumers. Upstream instances can then be frozen, and adding a downstream consumer never edits them.
   Forward views (impact analysis, aCRF annotations) are computed by inverting the graph. This matches
   Define-XML origin semantics.
2. **The model's existing structures come first.** `Origin`, `SourceItem`, `Method`, `Parameter`, `Analysis`
   and `Display` carry lineage. New classes exist only for what the model could not say: links between
   instances, inputs, generation activities, and external references.
3. **One reference form, local or linked.** A reference reads the same whether its target is in the same
   instance or a linked one, so lineage does not depend on how content is grouped into instances.
4. **Every rule is checkable.** Each rule has an identifier, a severity, and fixtures that pass and fail it.
5. **Claims are not proof.** A conformance claim or an `implements` reference is checked, never trusted.
6. **Metadata is not data.** DDS records the lineage of definitions. Runs are recorded beside DDS.
7. **Aligned with PROV-O in meaning, not in syntax.** The new classes and slots carry PROV-O mappings
   (Appendix A), so an instance graph can be exported as PROV without DDS authors writing PROV.
8. **Human-readable views are generated.** Define-XML origin text, trace reports and lineage diagrams are
   generated from DDS, not maintained by hand.

---

## 2. Instances and links

### 2.1 Release units

A DDS instance is a **release unit**: content that is created, owned, versioned and frozen together. The
model, the rules and the trace do not depend on how a study's content is grouped. A lifecycle stage may have
an instance of its own, share one with neighboring stages, or sit in a single study-wide instance; lineage
reads the same in every case. A link boundary usually belongs where ownership, freeze points, reuse,
submission package or supply changes, and content that is co-designed and changes together usually belongs
in one instance.

The recommended default for CDISC 360i studies is two release units per study: a **tabulation DDS** (eCRF
forms, SDTM datasets and the methods that map one to the other, claiming `crf` and `define-xml/sdtm`) and an
**analysis DDS** (ADaM datasets and the analyses they support, claiming `define-xml/adam`), linked to the
tabulation DDS. Data transfer agreement (DTA) instances and integrated analyses link in the same way. This is
a recommendation, not a requirement.

### 2.2 Instance identity

`MetaDataVersion` mixes in `IsProfile`, which gives the instance root:

| Slot | Meaning |
|---|---|
| `version` | The instance's own version, independent of profile and model versions. Semantic versioning is recommended. |
| `href` | The instance's canonical URI, or a resolvable location. |
| `profile` | The root conformance claims (Section 5). |

With `fileOID`, these identify an instance. An instance that another instance links to **must** have
`fileOID` and `version`.

The **checksum** of an instance is computed as Section 6 defines. It is computed by whoever pins the
instance and is never stored in the instance it describes.

### 2.3 Declaring linked instances

`MetaDataVersion.linkedInstances` lists the instances this instance references. An instance declares the
instances it consumes, never those that consume it.

| `LinkedInstance` slot | Card. | Meaning |
|---|---|---|
| `OID` | 1 | The prefix used in qualified references into the linked instance, for example `crf`. **Must not** contain `:`. |
| `fileOID` | 1 | The linked instance's `fileOID`. |
| `version` | 1 | The pinned version: the linked instance's `version`. |
| `href` | 1 | Where to resolve it: a path relative to the declaring instance, a URL, or a registry URI. |
| `checksum` | 0..1 | `sha256:` and the lowercase hex digest of the linked instance (Section 6). When present, it pins the exact content. |
| `profile` | 0..* | The profiles the linked instance is expected to claim, which shows the link points at the expected kind of stage. |
| `description` | 0..1 | A note for people. |

Links between instances **must** form a directed acyclic graph (LK-03). In particular, an upstream instance
never references the instances downstream of it.

### 2.4 Reference form

A reference to an element of a linked instance is a **qualified OID**: the declaration's `OID`, a colon,
and the element's OID in the linked instance.

```text
IT.VS.VSORRES               a local reference
crf:IT.CRF.SYSBP_VSORRES    the item IT.CRF.SYSBP_VSORRES in the instance declared with OID "crf"
```

- An unqualified OID is always local.
- A qualified OID's prefix **must** be declared in the `linkedInstances` of the instance that makes the
  reference (LK-01). A qualified reference is resolved relative to the instance that makes it, so
  `crf:IT.CRF.X` read in a linked instance means that instance's `crf` declaration.
- No OID may contain `:` (LK-04).
- These reference slots may be qualified:

  | Slot | Refers to |
  |---|---|
  | `Item.origin[].sourceItems[].item` | an item |
  | `Parameter.items`, in a method's or analysis's `signature` and `expressions` | items |
  | `Item.method` | a method |
  | `Item.applicableWhen`, `ItemGroup.applicableWhen` | where clauses |
  | `ItemGroup.wasDerivedFrom`, on a `ValueList` slice | the parent item |
  | `Analysis.inputData`, `Analysis.analysisMethod` | an item group, a method |
  | `Display.analysis` | an analysis |

No LinkML range changes for this: reference slots serialize as strings, so qualified OIDs validate against the
generated JSON Schemas. Resolution and integrity are the validator's job. The form is a CURIE, so a JSON-LD
context can expand `crf:` to the linked instance's `href`.

### 2.5 Resolving linked instances

A validator or trace resolves each linked instance as follows:

1. In a local directory named by the user (`--links DIR`), as the instance directly in it whose `fileOID` and
   `version` match the declaration. This supports offline and CI use.
2. Otherwise at `href`: a path relative to the declaring instance, a `file:` URI, or an `http(s)` URL. A tool
   **may** refuse to fetch remote URLs (`--offline`).

The instance found **must** have the declared `fileOID` and `version`, and when a `checksum` is declared, the
content **must** match it (LK-02). Checksums are verified however the instance was found. Linked instances
are resolved transitively: the links of a linked instance are resolved relative to it.

### 2.6 Grouping and regrouping

Because an unprefixed OID is local and a prefixed one is linked, moving content between instances is
mechanical:

- **Split** moves a set of top-level item groups, named or chosen by stage, into a new upstream instance.
  Definitions both sides use (code lists, where clauses, conditions, methods, standards, inputs, generation
  activities) are copied into each. The remaining instance declares the new one as a linked instance, pinned
  by version and checksum, and its references to moved items and groups are prefixed. References from the
  upstream side to downstream items are removed, because an upstream instance never references downstream
  (Section 2.7).
- **Merge** puts linked instances back into the instance that links them: prefixes are stripped, the merged
  declarations removed, and the lists of definitions merged by OID, upstream first. Identical definitions are
  kept once. Two different definitions with the same OID are a collision, which **must** be reported, not
  resolved silently.
- **Stage membership** follows each item group's `type`: Form, Section and Concept groups belong to the eCRF
  stage, every other group to the Define-XML stage. The root slots `studyEvents` (eCRF stage) and `analyses`,
  `displays` and `annotatedCRFs` (Define-XML stage) go with their stage.

Splitting an instance and merging the result gives the original, except for the forward-link item OIDs the
split removes. The reference implementation is `dds split` and `dds merge`.

### 2.7 Forward links (`crfSdtmTarget`)

The CRF profile's `crfSdtmTarget` records the forward direction, CRF field → SDTM variables, because aCRF
annotation needs it.

- The backward `sourceItems` on the SDTM side is the **authoritative** lineage. `crfSdtmTarget` is a
  rendering aid.
- Where eCRF and SDTM share an instance, `crfSdtmTarget` may name SDTM item OIDs, which are local.
- An eCRF instance of its own keeps the annotation text and SDTM variable names, but **must not** name SDTM
  item OIDs, in `crfSdtmTarget` or anywhere else.
- LN-11 checks that the two directions agree (Section 7.2).

---

## 3. Data lineage

### 3.1 The lineage graph

Validation and trace work on one directed graph built from an instance and every instance it links to,
transitively.

| Edge | From | To | Source in the model |
|---|---|---|---|
| *sourced from* | Item | Item | `Item.origin[].sourceItems[].item` |
| *derived by* | Item | Method | `Item.method` |
| *reads* | Method | Item | `Parameter.items` of the method's `signature` and `expressions` |
| *value-level part of* | parent Item | value-level Item | the `ValueList` slice's `wasDerivedFrom` (Section 3.4) |
| *conditioned by* | value-level Item | WhereClause | `Item.applicableWhen` |
| *analyzes* | Analysis | ItemGroup | `Analysis.inputData` |
| *displays* | Display | Analysis | `Display.analysis` |
| *documented by* | Origin, Method, SourceItem | DocumentReference | `documents`, `document` |

The graph **must** be acyclic (LN-06). A *chain* is a path that follows *sourced from* and *value-level part
of* edges backward from an item.

### 3.2 Origin semantics

`OriginType` keeps its NCI C170449 values. For lineage, each requires:

| Origin type | `sourceItems` | `method` | Starts a chain? |
|---|---|---|---|
| **Collected** | Optional | — | Yes, when it names no source items |
| **Assigned** | Optional | — | Yes, when it names no source items |
| **Protocol** | — | — | Yes |
| **Not Available** | — | — | Yes |
| **Derived** | Required, at least one (LN-02) | Required (LN-01) | No |
| **Predecessor** | Required, exactly one (LN-02) | Not allowed (LN-09) | No |
| **Other** | Optional | Optional | No. It **must** cite a document (LN-08). |

- An SDTM variable collected *via* an eCRF field or a DTA field names that field as its source item. The field
  itself names none, and starts the chain.
- An Assigned item **may** name the item whose value determined the assignment, for example `VSTESTCD =
  SYSBP` because the value came from the systolic blood pressure field.
- A Protocol item **should** implement the USDM element it comes from (MP-06).
- An item with several origins starts a chain when any of its origin types does.

### 3.3 Chain completeness

A chain is **complete** when it ends at an item that names no source items and has an origin of type
Collected, Assigned, Protocol or Not Available. An item whose chains are all complete is complete. An
Assigned or Collected item that names sources is not an end: its sources must resolve and their chains must
end correctly. Other never completes a chain.

### 3.4 Value-level lineage

When a variable's sources differ by value (`VSORRES` comes from the systolic blood pressure field when
`VSTESTCD = SYSBP` and the heart rate field when `VSTESTCD = HR`), lineage is stated on **value-level items**,
not on the parent variable. A `ValueList` slice of the dataset holds them, each with its `applicableWhen` and
its own `origin`. The slice names its parent item with `wasDerivedFrom`.

- A value-level item's lineage is its own origin, sources and method.
- A parent variable's lineage is its own origin and sources, and every value-level item in its value lists,
  each branch labeled with its where clause.
- A variable with more than one Collected source and no value list is ambiguous (LN-10). Value-level items
  are the fix.

`wasDerivedFrom` is overloaded: it also means "derived from a template", as for a subset code list. A
dedicated slot for a value list's parent may replace it after v1.0.

### 3.5 Method and source consistency

For a Derived item, the items its method reads **should** be exactly its source items (LN-07). A parameter item
that is not a source means the declared lineage is incomplete; a source that no parameter reads means the
method is under-specified or the source is wrong.

- A source item that names a `parameter` binds to the method parameter of that name. It counts as read by
  that parameter, even when the parameter names no items. A `parameter` that names no parameter of the
  method is reported.
- A method shared by several items is checked once per item that uses it, against that item's sources.
- `FormalExpression.context` names the language and version of an executable expression, for example
  `Python 3.12`.

### 3.6 Analysis lineage

ADaM variables follow the same rules, with the tabulation DDS as a linked instance: `ADSL.AGE` is Predecessor
from `sdtm:IT.DM.AGE`; a derived variable names its SDTM sources and method. Analyses read item groups
(`Analysis.inputData`) and variables (`Parameter.items`), and displays reference analyses (LN-12, LN-13).
DDS analyses align with the CDISC Analysis Results Standard (ARS): where a sponsor has an ARS reporting event,
a DDS `Analysis` implements its ARS analysis by reference (Section 4.4). Rules LN-12 and LN-13 belong to the
ADaM and analysis results phase after v1.0.

### 3.7 Rendering lineage into Define-XML

Define-XML origin text is generated from lineage, so the two cannot drift apart: a Predecessor origin's
description from its qualified source (`DM.AGE`); a Collected origin's `def:DocumentRef` page references from
the linked CRF item's aCRF pages; a `MethodDef` from the DDS method and its parameters. This is a generator
feature, not a validation rule.

---

## 4. Metadata provenance

### 4.1 Two levels

- **Instance level**: the inputs the instance was generated from, with versions, and the generation
  activities (tools, versions, agents) that used them.
- **Element level**: what each element implements outside the instance (`implements`), and which generation
  activities produced it (`generatedBy`).

### 4.2 Inputs

`MetaDataVersion.inputs` declares every input the instance was generated from.

| `Input` slot | Card. | Meaning |
|---|---|---|
| `OID` | 1 | For example `IN.USDM`, `IN.LIB.SDTMIG`, `IN.CT.SDTM`, `IN.COSMOS` |
| `name` | 1 | A name for people |
| `type` | 1 | `InputType`: `USDM`, `CDISC Library`, `COSMoS`, `Controlled Terminology`, `CRF Specialization`, `Sponsor Metadata`, `Data Transfer Agreement`, `DDS Instance`, `Other` |
| `version` | 1 | The release, package date or file version (MP-02) |
| `href` | 0..1 | Where the input was obtained: a file URI, an API base URL, a repository URL |
| `retrieved` | 0..1 | When it was retrieved. Needed for API sources that change in place. |
| `checksum` | 0..1 | `sha256:` and the hex digest of a file input (Section 6) |
| `standard` | 0..1 | The declared `Standard` the input supplies, for example `IN.LIB.SDTMIG` → `STD.SDTMIG` |

`standards` and `inputs` say different things and both stay: `standards` says what the instance *conforms
to*; `inputs` says what *fed the generator*. A CDISC Library product is usually both, which is why an input
can name its standard.

### 4.3 Generation activities

`MetaDataVersion.generation` records each activity that created or changed the instance's content.

| `GenerationActivity` slot | Card. | Meaning |
|---|---|---|
| `OID` | 1 | For example `GEN.CRF.1` |
| `tool`, `toolVersion` | 1, 1 | The software that ran and its release version |
| `toolRevision` | 0..1 | The version control revision, for unreleased builds |
| `startedAt`, `endedAt` | 0..1 | When it ran |
| `used` | 1..* | The declared inputs it used (MP-04) |
| `associatedWith` | 0..* | The people or organizations responsible: a `User` or `Organization` reference, or a name |
| `aiAssistance` | 0..* | Generative AI agents that took part: `model`, `modelVersion`, `skill`, `skillVersion`, and `role` (`generate`, `edit`, `review`) |
| `informedBy` | 0..* | Earlier activities this one builds on: the chain of incremental loads |
| `targetProfile` | 0..1 | The profile the activity produced content for |

`ODMFileMetadata.originator`, `sourceSystem` and `sourceSystemVersion` remain for ODM and Define-XML
compatibility. Generators fill them from the most recent activity.

### 4.4 External references (`implements`)

`Governed.implements` holds `ExternalReference` values. It is available on items, item groups, methods, code
lists, where clauses, study events and the instance itself.

| `ExternalReference` slot | Card. | Meaning |
|---|---|---|
| `uri` | 1 | The external element's identifier |
| `standard` | 0..1 | The declared standard the external element belongs to |
| `input` | 0..1 | The declared input the external element belongs to |
| `version` | 0..1 | When given, **must** equal the version of the standard or input it names (MP-03) |
| `relation` | 0..1 | `implements` (the default), `specializes` (a narrowed form, such as value-level items from a dataset specialization), or `adaptedFrom` (loosely based on, with sponsor changes) |
| `label` | 0..1 | A label for people, for example `SDTMIG 3.4 VS.VSORRES` |

Exactly one of `standard` and `input` is given, and it **must** name a declaration in the instance (MP-01).
The declaration supplies the version, so a reference carries none unless it asserts one.

URIs are CDISC Library API URIs until CDISC publishes persistent identifiers for its digital assets; the
`standard` or `input` and the version on each reference make the change mechanical. USDM element ids are
local to the USDM file, so they are written as fragments of the declared USDM input's `href`:
`{IN.USDM href}#Activity_6`. The input's version and checksum make such a reference exact.

| Element | Implements | Names |
|---|---|---|
| `IT.VS.VSORRES` | `https://library.cdisc.org/api/mdr/sdtmig/3-4/datasets/VS/variables/VSORRES` | `standard: STD.SDTMIG` |
| `IT.VS.VSORRES.SYSBP` | COSMoS SDTM dataset specialization `SYSBP` | `input: IN.COSMOS` |
| `IG.CON.SYSBP_DENORMALIZED` | Library CRF specialization `SYSBP_DENORMALIZED`; COSMoS biomedical concept `C25298`; USDM `BiomedicalConcept_7` | `input: IN.LIB.CRF`, `IN.COSMOS`, `IN.USDM` |
| `IG.FORM.VITAL-SIGNS` | USDM `Activity_6` | `input: IN.USDM` |

**Related slots.** Four slots say related but different things:

| Slot | Says | Example |
|---|---|---|
| `coding` | What the element *means*, as a term in a code system | a `VSTESTCD` value coded to NCIt `C25298` |
| `implements` | Which *external specification element* the element instantiates | `IT.VS.VSORRES` implements SDTMIG 3.4 `VS.VSORRES` |
| `wasDerivedFrom` | Which *element inside this DDS* it was derived from | a subset code list derived from the full list |
| `standard` | Which declared standard a group or item *as a whole* follows | `IG.VS` follows `STD.SDTMIG` |

The CRF profile's former extensions `crfActivityRef` and `crfSpecializationRef` are replaced by `implements`
references. `implementsConcept`, a reference to a `ReifiedConcept` in the instance, stays.

### 4.5 Element-level attribution (`generatedBy`)

`Governed.generatedBy` references the generation activities that created or last changed an element. It
**must** resolve to declared activities (MP-05).

- When an instance has exactly one generation activity, every element is attributed to it and `generatedBy`
  **may** be omitted.
- With incremental loading, each loader **should** stamp the elements it adds or changes.

### 4.6 AI-assisted loading

A generation activity in which an AI agent took part **must** record it in `aiAssistance`. With
`generatedBy`, a reviewer can list every element an AI-assisted activity produced or changed. Agents that load
DDS **should** write `inputs`, `generation` and `implements` as they load, and run the validator before handing
back.

---

## 5. Conformance claims and profile views

### 5.1 The root claim

An instance claims conformance with the root `profile` slot, one value per claimed profile, in the format of
the Profiling Specification §9: the profile's canonical URI, a `/`, and its `major.minor` version, for example
`https://cdisc.org/dds/profiles/crf/1.0`. Every instance a validator checks **must** carry at least one
versioned claim (CF-01). The instance **must** validate against every profile it claims (CF-02).

### 5.2 Views (strip-and-validate)

Each profile's closed JSON Schema rejects content another profile owns, so an instance with more than one
claim is validated against each claimed profile's **view**. With a single claim, the whole instance is
validated.

The view of an instance for a target profile is built as follows. The profile's *stage* comes from its URI:
`https://cdisc.org/dds/profiles/crf…` is the eCRF stage and `https://cdisc.org/dds/profiles/define-xml…` the
Define-XML stage. Any other profile has an unknown stage.

1. **Root slots** other than those named below are copied: the header, `inputs`, `generation`,
   `linkedInstances`, and so on.
2. **`profile`** keeps only the claims the target profile accepts.
3. **`itemGroups`** keeps the top-level groups of the target's stage: Form, Section and Concept groups for the
   eCRF stage, every other group for the Define-XML stage.
4. **`codeLists`, `whereClauses`, `conditions` and `methods`** keep the definitions the kept groups use: the
   items' `codeList`, `method`, `applicableWhen` and `collectionExceptionCondition`, and the groups'
   `applicableWhen`, through every slice. For the Define-XML stage, the analyses' `applicableWhen` and
   `analysisMethod` count too. The code lists a kept code list derives from (`wasDerivedFrom`), the conditions
   a kept where clause names, and their child conditions are kept with them.
5. **Stage-owned root slots** are kept only in their stage's view: `studyEvents` in the eCRF view;
   `analyses`, `displays` and `annotatedCRFs` in the Define-XML view.
6. **`standards`** keeps the standards that the view's content references (with a `standard` slot anywhere
   in it), and every standard that nothing in the instance references.
7. **Extensions**: every extension slot that another claimed profile declares, and that the target profile's
   schema does not define for that class, is removed.

For a profile with an unknown stage, steps 3 to 6 keep everything.

A schema error found in a view is reported at the corresponding path in the instance.

---

## 6. Checksums

A **checksum** is `sha256:` followed by the 64 lowercase hex digits of a SHA-256 digest.

- **A DDS instance** is hashed over its canonical JSON: the whole document, serialized by the
  [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) JSON Canonicalization Scheme (JCS) and encoded as
  UTF-8. Every member is included, `creationDateTime` too: a checksum pins the instance as published, and a
  re-issue with a new creation time is new content that needs a new pin. Whitespace, member order and number
  formatting in the file do not change the checksum.
- **Any other file** (a USDM study definition, a CT package) is hashed over its bytes, as obtained.

`LinkedInstance.checksum` uses the first. `Input.checksum` uses the second, even for an input that is a DDS
instance: it pins the file the generator read. The reference implementation's `dds checksum` prints an
instance's checksum.

---

## 7. Validator rules

### 7.1 How rules apply

A validator checks one instance, the *subject*, with every instance it links to, transitively.

- Rules that check one element at a time apply to the subject only. A linked instance is checked when it is
  validated as a subject itself.
- Rules that check chains (LN-05, LN-06, LN-11) follow them into linked instances. A bad end in a linked
  instance is reported once, at the subject's first reference whose chain reaches it, and names every subject
  item that depends on it.
- **One root cause, one finding.** A finding is reported once, where its cause is:
  - a chain is not reported incomplete (LN-05) when the reason is a missing or unresolved source (LN-03,
    LK-01, LK-02), a cycle (LN-06), or the origin of the item at its end being defective (LN-01, LN-02);
  - a schema error (CF-02) on an element that already has a lineage or linking finding is not reported again;
  - the same schema error repeated on many elements is reported once, with a count.
- An item with no origin that nothing references is not reported by LN-05; an item that has an origin, or is
  a source, is.

Every finding carries the rule, its severity, the instance it is in, the JSON path to the offending element,
a message, and where possible a suggested fix. A validator **must** be able to report findings as JSON for
tools and as text for people. It exits with a non-zero status when any error is found; warnings do not change
the status.

### 7.2 Lineage (LN)

| ID | Rule | Severity |
|---|---|---|
| LN-01 | Every Derived item has a method. | Error |
| LN-02 | Every Derived item names at least one source item; every Predecessor item names exactly one. | Error |
| LN-03 | Every source item resolves to an item, locally or in a declared linked instance. | Error |
| LN-04 | Every method parameter item resolves to an item. | Error |
| LN-05 | Every chain ends at an origin that starts one: Collected, Assigned, Protocol or Not Available, with no further source items. | Error |
| LN-06 | The lineage graph has no cycles. | Error |
| LN-07 | For a Derived item, the items its method reads equal its source items. | Warning |
| LN-08 | An Other origin cites a document. | Warning |
| LN-09 | A Predecessor item has no method. | Error |
| LN-10 | A variable with more than one Collected source has a value list stating which source applies when. | Warning |
| LN-11 | A CRF item's `crfSdtmTarget` and the SDTM side's source items agree in both directions. | Warning |
| LN-12 | Every `Analysis.inputData` reference resolves, and every item its parameters read belongs to an input group. | Error (ADaM and analysis phase) |
| LN-13 | Every `Display` references an `Analysis`. | Error (ADaM and analysis phase) |

LN-03 and LN-04 report references whose target does not exist. A reference that cannot be resolved for
another reason (an undeclared prefix, a linked instance that cannot be loaded) is reported by LK-01 or LK-02
instead.

**LN-11** compares each CRF item that has a `crfSdtmTarget` with the SDTM items that name it as a source:

- *In one instance*, items are compared by OID; a value-level item stands for its parent variable.
- *Across a link*, variables are compared by name, restricted to the datasets the subject defines. A
  value-level item's where clause must agree with the condition the annotation states, for example `VSORRES
  when VSTESTCD = SYSBP`.
- A variable that the annotation uses only in its condition (`VSTESTCD` in `VSORRES when VSTESTCD = SYSBP`)
  is a **condition variable**. It may be listed in the target and may name the field as a source, but neither
  is required.
- A comparison that an unresolved source item makes indeterminate is skipped; LN-03 reports the source.

### 7.3 Linking (LK)

| ID | Rule | Severity |
|---|---|---|
| LK-01 | The prefix of every qualified reference is declared in `linkedInstances`. | Error |
| LK-02 | Every linked instance resolves, and its `fileOID` and `version` match the declaration; when a `checksum` is declared, the content matches it. | Error |
| LK-03 | Links between instances form a directed acyclic graph. | Error |
| LK-04 | No OID contains `:`. | Error |
| LK-05 | A linked instance claims a profile, and claims every profile its declaration lists. | Warning |

### 7.4 Metadata provenance (MP)

| ID | Rule | Severity |
|---|---|---|
| MP-01 | Every external reference names exactly one standard or input, and the instance declares it. | Error |
| MP-02 | Every declared standard and input carries a version. | Error |
| MP-03 | A version given on an external reference equals the version of the standard or input it names. | Error |
| MP-04 | Every generation activity names a tool and version, and uses at least one input; every input it uses is declared. | Error |
| MP-05 | Every `generatedBy` and `informedBy` reference resolves to a declared generation activity. | Error |
| MP-06 | When a USDM input is declared, every Protocol-origin item implements a USDM element. | Warning |

### 7.5 Conformance (CF)

| ID | Rule | Severity |
|---|---|---|
| CF-01 | The instance root carries at least one profile claim, and each claim includes a version. | Error |
| CF-02 | The instance validates against every profile it claims, through views when it claims more than one (Section 5.2). | Error |

A claim of a profile the validator does not know is reported by CF-02, with the hint to supply the profile's
JSON Schema.

### 7.6 Fixtures

Each rule has at least one fixture that passes and one that fails it. A failing fixture raises its rule and
no other rule of its family. The reference fixtures are in
[`tests/fixtures/rules`](../tests/fixtures/rules/README.md); the demonstrator's
[`broken`](../examples/traceability/README.md) instances each raise exactly one finding.

---

## 8. Trace

A **trace** reports an element's lineage and provenance. It is Trace-XML's query feature for DDS.

### 8.1 Item traces

For an item, a trace follows lineage across the linked set:

- **Up** (the default): from the item back to the items its chains start at, through source items and,
  for a variable with value lists, through each value-level item, labeled with its where clause.
- **Down**: the inverse, for impact analysis: everything built from the item, across the linked set and any
  other instances the user names that link to it.

Each node of the tree carries the item's qualified reference, name, label, instance and version, origin
(type, source, documents), where clause, value list, method (type, description, expressions with their
context), and, unless provenance is turned off, what the item implements and which generation activities
produced it, with the inputs they used. Each leaf has a status:

| Status | Meaning |
|---|---|
| `start` | An item that starts its chain (up) |
| `incomplete` | An item with no source items whose origin does not start a chain (up) |
| `unresolved` | A reference that does not resolve |
| `cycle` | An item already on the path |
| `collapsed` | Not expanded, because the depth limit was reached |
| `end` | An item nothing is built from (down) |

The trace's summary says whether the chain is **complete**: no `incomplete`, `unresolved`, `cycle` or
`collapsed` leaves. A trace of every item in an instance gives Trace-XML's every-variable report.

### 8.2 Element traces

For an element that is not an item (an item group, a study event, a method, a code list), a trace reports its
kind, type, members, what it implements, and which generation activities produced it.

### 8.3 Output

A trace **must** be available as a JSON record for tools, and **should** be available as text for people and
as a diagram (the reference implementation emits Mermaid). Abridged text for the demonstrator:

```text
IT.VS.VSORRESU  VSORRESU  [sdtm.json 1.0.0]  via value list VL.VS.VSORRESU  Original Units
  origin      Collected (Investigator)
  ├─ when VSTESTCD = "SYSBP"  IT.VS.VSORRESU.SYSBP  VSORRESU  Assigned (Sponsor)
  │   └─ crf:IT.CRF.SYSBP_VSORRESU  SYSBP_VSORRESU  [crf 1.0.0]  Protocol (Sponsor)  ● start
  ├─ when VSTESTCD = "TEMP"  IT.VS.VSORRESU.TEMP  VSORRESU  Collected (Investigator)
  │   └─ crf:IT.CRF.TEMP_VSORRESU  TEMP_VSORRESU  [crf 1.0.0]  Collected (Investigator)  ● start
  …
  implements  SDTMIG 3.4 VS.VSORRESU  (STD.SDTMIG)
              https://library.cdisc.org/api/mdr/sdtmig/3-4/datasets/VS/variables/VSORRESU
  generated   GEN.DDE.CRF  CDISC 360i data-definition-engine CRF loader unreleased (rev 7559127)
              used IN.USDM (4.0), IN.LIB.CRF (2025-12-31), IN.COSMOS (v2), …
              GEN.DEMO.1  DataExchange-DDS tools/build_traceability_demo.py 0.1.0, 2026-12-20
              used IN.DDE.CRF (7559127), IN.USDM (4.0), IN.LIB.SDTMIG (3.4), …
  chain       complete: 6 start node(s)
```

---

## 9. Populating lineage

The model only helps if loaders fill it in. For eCRF to SDTM:

1. The **CRF loader** writes forms, concepts and fields with `implements` references (USDM activity, Library
   CRF specialization, COSMoS biomedical concept, CDASHIG field), and the instance's `inputs`, `generation`,
   `version`, `href` and claims.
2. The **SDTM loader** writes the datasets with `implements` references to SDTMIG variables and COSMoS dataset
   specializations.
3. The **linker** writes backward lineage. For each CRF field it finds the SDTM variable it maps to, or the
   value-level item when the mapping is conditional, and adds the field as a source item of that item's
   Collected or Assigned origin: a local OID in a tabulation DDS, a qualified one when the eCRF is its own
   instance (and then it declares the linked instance, pinned). It matches on structured data (the shared
   biomedical concept and the dataset specialization's test code), not on annotation text. Fields it cannot
   match are reported, not dropped.
4. The **validator** runs on every instance and gates the build.

DTA instances play the eCRF's role for data from vendors. ADaM uses the same pattern, with the tabulation DDS
linked.

---

## 10. Conformance

- An **instance** conforms to this specification when it passes every error-severity rule of Section 7 that
  applies to it.
- A **validator** conforms when it implements the rules of Section 7 as Section 7.1 applies them, resolves
  linked instances as Section 2.5 says, builds views as Section 5.2 says, and computes checksums as Section 6
  says.
- A **trace** implementation conforms when it reports what Section 8 lists.

---

## 11. Execution provenance

Execution provenance (which pipeline run produced which datasets, under which DDS) is recorded in a **run
record** kept beside the DDS, not inside it: runs are events, happen many times per DDS version, and must be
immutable once written. A run record references the DDS by identity (`href`, `version`, checksum) and its
elements by qualified OID. It is aligned with PROV-O and maps to OpenLineage. Its format is defined after
v1.0. For it to work, v1.0 keeps stable:

- instance identity: `version`, `href` and the checksum (Sections 2.2, 6);
- element identity: OIDs that do not change across versions for the same element, and `uuid`;
- executable expressions: `FormalExpression.context`;
- methods as step identifiers: every executable derivation is a `Method` with an OID.

---

## Appendix A — Mappings to PROV-O, Define-XML and ARS

| DDS | PROV-O | Define-XML v2.1 | ARS |
|---|---|---|---|
| `MetaDataVersion` | `prov:Entity` | `MetaDataVersion` | `ReportingEvent` (analysis stage) |
| `LinkedInstance` | `prov:Entity` | — | — |
| `Item` | `prov:Entity` | `ItemDef`, `ItemRef` | `Analysis.variable` target |
| `Origin` (Collected, Assigned, Protocol, Not Available) | start of a `prov:wasDerivedFrom` chain | `def:Origin` | — |
| `Origin.sourceItems` | `prov:wasDerivedFrom` | `def:Origin` description (Predecessor), `def:DocumentRef` (aCRF pages) | — |
| `Method`, `FormalExpression` | `prov:Plan` | `MethodDef`, `FormalExpression` | `AnalysisMethod`, `Operation` |
| `Parameter.items` | `prov:used` | — | `Analysis.dataset`, `Analysis.variable` |
| `Item.applicableWhen` → `WhereClause` | — | `def:WhereClauseDef` | `AnalysisSet`, `DataSubset` |
| `Analysis` | `prov:Plan` | ARM analysis result | `Analysis` |
| `Display` | `prov:Entity` | ARM result display | `Output` |
| `Input` | `prov:Entity` | — | — |
| `GenerationActivity` | `prov:Activity` | `ODM/@Originator`, `@SourceSystem` (tool only) | — |
| `GenerationActivity.used` | `prov:used` | — | — |
| `GenerationActivity.associatedWith`, `aiAssistance` | `prov:wasAssociatedWith` | — | — |
| `GenerationActivity.informedBy` | `prov:wasInformedBy` | — | — |
| `Governed.generatedBy` | `prov:wasGeneratedBy` | — | — |
| `Governed.implements` | `prov:wasDerivedFrom`, to an external entity | `def:Standard` reference (group level only) | — |

## Appendix B — Open questions

1. **A dedicated value list parent slot.** `wasDerivedFrom` serves both template derivation and a value
   list's parent (Section 3.4). A dedicated slot is clearer, but moving existing instances and generators to
   it is a breaking change best made after v1.0.
2. **Review of AI-produced content.** Should DDS record a human review or acceptance per element, or is
   `generatedBy` with `aiAssistance` enough, with review recorded elsewhere?
3. **Persistent identifiers.** External references use CDISC Library API URIs until CDISC decides on
   persistent identifiers.
4. **A registry for linked instances.** Relative `href`s work in a repository and CI. Multi-sponsor and vendor
   use needs a shared registry.
5. **Analysis groupings.** DDS has no equivalent of ARS `GroupingFactor` and `Group`, and an ARD row's
   identity lives in ARS. The analysis phase decides whether DDS adds groupings or references ARS.
6. **Tightening for linked stages.** Should a profile for an SDTM instance that links an eCRF instance require
   source items on Collected variables? That would be a profile-level rule.
7. **Composite profiles.** Should CDISC publish a composite profile for a recommended grouping such as the
   tabulation DDS, and how would conflicts between the component profiles be resolved?
8. **Study event timing.** The base model's `NominalOccurrence.timing` is a reference to a `Timing`, but no
   root slot holds `Timing` definitions, so producers write timings inline. Either the model inlines the
   timing or it gives timings a home.
