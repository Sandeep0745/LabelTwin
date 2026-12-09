# Response to the outside regulatory-affairs review (10 Dec 2026): what is done, what was already true, what is open

Responds to `2026-12-10-raghav-sharma-ra-review.md` item by item. Written the same day as the first changes. Nothing here claims the
reviewer has seen or agreed with these changes: that needs the reviewer.

**Summary.** Of the reviewer's 13 "change" rules, **1 is done in part** (US-DATE-FORMAT), **3 were already satisfied or disclosed in part in the
rule file, with a remainder still open** (EU-SINGLE-USE, US-MR-CONDITIONAL-DEMO, US-MR-UNSAFE-DEMO), and **9 are open**. Of the five "accept in
limited scope" rules, two carry a follow-up that was already true by construction and is now proved by a test (EU-AUTHORISED-REP,
EU-DEVICE-NAME). The UDI-DI finding and the 12 missing requirements are open. No active rule file, no frozen answer key and no frozen
benchmark number was changed.

## The 13 rules marked "Change"

| # | Rule | Reviewer asks | Status | Evidence / reason |
|---|---|---|---|---|
| 1 | EU-CE-MARK | Investigational-device exception; notified body number only where applicable | **OPEN** | The product data has no device class, conformity route or investigational status; needs those attributes through an overlay, then a new rule version |
| 2 | EU-LOT-NUMBER | Equivalent text representations; separate serial-number validation | **OPEN** | New proposed rule and a verifier change |
| 3 | EU-SINGLE-USE | Text and symbol together are company policy, not universal law | **ALREADY DISCLOSED, in part** | The rule's citation reads "23.2(n) (symbol: company policy)". The engine has no per-obligation basis, so the app cannot show the two parts with different labels: OPEN |
| 5 | EU-UDI-CARRIER | Investigational and packaging-level exemptions; conditional UDI-PI; add Annex VI excerpt | **OPEN** | The Annex VI text is not saved in the repository (cited only) |
| 6 | US-MFR-NAME-PLACE | Manufacturer, packer or distributor statements; address exceptions | **OPEN** | |
| 7 | US-MR-CONDITIONAL-DEMO | Verify that approved MRI conditions exist in the IFU; keep guidance-based classification | **PARTLY TRUE** | Classification: already `basis: guidance`. The IFU twin has an MR Conditional section (`data/ifu/sections.yaml`) but only checks that the section exists, not its content: OPEN |
| 8 | US-MR-UNSAFE-DEMO | Accept text or symbol; separate FDA guidance from mandatory regulation | **ALREADY TRUE** | `basis: guidance` and the verification note says "Guidance, NOT binding". Text-or-symbol alternatives: OPEN |
| 9 | US-RX-ONLY | Surgical-instrument exception; separate method-of-use requirement | **OPEN** | 21 CFR 801.109(b)(2) is not encoded |
| 10 | US-UDI-LABEL | Verify production identifiers; Class I and UPC exemptions | **OPEN** | |
| 14 | EU-MD-INDICATION | Text or validated symbol; investigational wording | **OPEN** | Needs an investigational attribute |
| 16 | EU-PACKAGE-CONTENTS | Do not exempt all unit pouches | **OPEN** | The rule applies to shelf packs only; extending it to unit pouches is a new rule version |
| 17 | EU-USE-BY-DATE | Accept year-month; manufacturing-date fallback; derive applicability from shelf-life data | **OPEN** | The label generator prints YYYY-MM-DD only; accepting year-month needs a generator and verifier change |
| 18 | US-DATE-FORMAT | Separate the legal date format from the date-presence policy | **DONE IN PART (10 Dec)** | Two proposed rules now: `US-DATE-FORMAT` (the 801.18 format) and `US-EXPIRY-PRESENCE-POLICY` (presence, labelled demo policy, not law). Both justify one element and either can be removed alone (`tests/unit/test_us_date_split.py`). **Limit:** the engine can only say "this element is required", not "if a date is printed, it must look like this", so `US-DATE-FORMAT` still keeps the element on the label and stays classed `demo`. Classing it `regulation` would make the coverage check report a missing date as a missing legal requirement, which 801.18 does not impose |

## The 5 rules accepted in limited scope, and their follow-ups

| Rule | Follow-up the reviewer asked for | Status |
|---|---|---|
| EU-STERILE-INDICATION | Add sterile-packaging integrity instructions | OPEN (Annex I 23.3(j) text is not saved) |
| EU-AUTHORISED-REP | Verify the representative's identity against approved master data | **ALREADY TRUE, now tested.** The printed text comes from the master fact; a label whose representative differs is blocked (`tests/unit/test_master_data_checks.py`). Symbol-version check: OPEN |
| EU-CUSTOM-MADE | Activate only when the product is genuinely custom-made; wording review before activation | Activation: **ALREADY TRUE** (applies only when the `custom_made_device` fact is true; fixtures cover it). Wording: the phrases stay DRAFT_PENDING_REVIEW, and the reviewer's own note on translations says to keep them pending until validated |
| EU-DEVICE-NAME | Validate the rendered name against the approved product master | **ALREADY TRUE, now tested.** A header that differs from the master name is blocked (`tests/unit/test_master_data_checks.py`). Identification and intended-purpose checks: OPEN |
| EU-MFR-NAME-ADDRESS | Support registered trade names and trademarks | OPEN |

## The reviewer's major finding and missing requirements

| Item | Status |
|---|---|
| New UDI-DI when the packaged sterile status changes (Timing Study Task C) | **OPEN.** Not modelled. It needs the Annex VI text (not saved here), a comparison of the old and new product facts, and a separately versioned study; the Task C key was not altered |
| The 12 missing requirements (23.2(j), (k), (m), 23.3(j), (g), (b), Annex VI Part C, 801.109(b)(2), Articles 13(3) and 10(11), 23.2(q), 23.2(o)) | **OPEN** |
| eIFU: the further conditions of the amended regulation | **OPEN.** `labeltwin.eifu` encodes three provisions only, and says so |

## Why so little changed in code today

The reviewer's comments are mostly about what a general-purpose compliance engine must do. This prototype's engine says "this element is
required when this fact holds" and nothing more. Most of the 13 changes need either a **new product attribute** (device class, investigational
status, conformity route) or a **new kind of obligation** (conditional format, alternatives, change-triggered requirements). Both change the
frozen product data or the engine, and they were not started on 10 Dec. Those are the next stages of work, not quick edits.
