---
name: dds-traceability
description: Draft. How an AI agent that creates, loads or edits DDS instances records lineage and provenance as it works, links instances, and checks the result with dds validate and dds trace before handing back. Use it with the skill of the profile the instance claims.
---

# DDS traceability skill (draft)

Use this skill whenever you create, load, edit or split a DDS instance. It applies to every profile; use it
with the profile's own skill (for example [`profiles/crf/SKILL.md`](../../profiles/crf/SKILL.md)).

Record provenance and lineage **as you load**, not in a later pass. Validate before you hand back.

The rules are in the [DDS Traceability Specification](../../specification/traceability.md). For a worked
example, see the [traceability demonstrator](../../examples/traceability/README.md). The
[how-to](../../user-guide/traceability.md) walks through each step with JSON.

## Before you write anything

1. Find out which instance or instances you are writing, and which profiles each claims. A tabulation DDS
   claims both `crf` and `define-xml/sdtm`. An eCRF instance of its own claims `crf` only.
2. List your inputs: every file, API, library product or package you will read, with its version. Do not guess
   a version. If you cannot find one, stop and ask, or record what you know (for example an API version) and
   say so in your answer.
3. Read the existing `inputs`, `generation` and `linkedInstances` if the instance already exists.

## While you write

**Root.**
- Set the root `profile` claims, `fileOID`, `version` and `creationDateTime`.
- Add every input to `inputs` with its `type` and `version`.
- Add `checksum` to a file input (`sha256:` and the hex digest of the file's bytes).
- Add `retrieved` to an API input that changes in place.

**Your activity.**
- Add one `generation` entry for your work. Give `tool` and `toolVersion`, `used` (every input you read), and
  `informedBy` (the activities whose output you changed).
- Add `aiAssistance` with your model, its version, this skill and the profile skill (with their versions if
  known), and your `role`: `generate`, `edit` or `review`.
- If the instance already had an activity, stamp every element you add or change with `generatedBy`, naming
  your activity.

**`implements`.**
- Give each element you create an `implements` reference to the external element it instantiates: the SDTMIG
  or CDASHIG variable, the COSMoS biomedical concept or dataset specialization, the Library CRF
  specialization, or the USDM element (as `{USDM input href}#{id}`).
- Each reference names exactly one declared `standard` or `input`.
- Give an item with a Protocol origin a reference to its USDM element.

**Lineage.** Write it on the consumer: each item names its own sources.
- **Collected via a field**: name the eCRF or DTA field as the source item. The field itself names none.
- **Different sources per test**: add a `ValueList` slice (`wasDerivedFrom` the parent item) with one
  value-level item per test. Give each its `applicableWhen` where clause and its own origin.
- **Assigned**: you may name the item whose value decided the assignment.
- **Derived**:
  - give the item a `method`;
  - make its source items exactly the items the method's parameters read;
  - write the method's `description` from what you know;
  - do not invent a `FormalExpression`. Leave it out unless you were given the code.
- **Predecessor**: exactly one source item, and no method.
- **Other**: cite a document. It never completes a chain, so prefer a specific origin type.
- **Matching fields to variables**: match on structured data (the shared biomedical concept, the dataset
  specialization's test code, `crfSdtmTarget`), not on annotation text. List every field you could not match
  in your answer. Do not drop it silently, and do not guess a match.

**Links.**
- Refer to an element of another instance as `prefix:OID`, with the prefix declared in `linkedInstances`, and
  give the declaration's `fileOID`, `version`, `href` and checksum (`dds checksum FILE`).
- Never make an upstream instance refer to a downstream one: an eCRF instance of its own names no SDTM item
  OIDs.
- No OID may contain `:`.
- To move content between instances, use `dds split` and `dds merge` rather than editing references by hand.

## Before you hand back

Run, from the repository root (or use `dds` if it is installed):

```bash
PYTHONPATH=tools python -m dds validate INSTANCE... [--links DIR]
PYTHONPATH=tools python -m dds trace INSTANCE --all [--links DIR]
```

- Fix every error. Fix warnings or explain each one you leave.
- Every item you wrote lineage for should trace to a complete chain. Explain any that does not.
- If you changed an instance that others link to, give its new `version` and checksum. Name the instances
  whose pins must be updated.

In your answer, report:

- the instances you wrote or changed, and the profiles each claims;
- your generation activity and the inputs it used, flagging any version you could not confirm;
- the validation result (errors, warnings, and the rules run) and the trace summary;
- the fields or elements you could not match or trace, and why.

## Things not to do

- Do not invent versions, checksums, URIs or OIDs of external elements. Use what the inputs give you.
- Do not copy a checksum from another file. Compute it.
- Do not remove findings by weakening lineage. For example, do not change Derived to Assigned to silence
  LN-01, or delete a source item to silence LN-03. Fix the cause.
- Do not write lineage forward: never add consumer lists to upstream items.
- Do not leave provenance for later.
