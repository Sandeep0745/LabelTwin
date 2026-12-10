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
| New UDI-DI when the packaged sterile status changes (Timing Study Task C) | **DONE IN PART (10 Dec).** Annex VI Part C 3.9 was read on EUR-Lex and saved (`data/sources/eu-mdr-annex-vi-part-c.json`); **the reviewer's section number is correct.** `labeltwin.udi_di` compares the product facts before and after a change and flags each SKU and pack that needs a new UDI-DI (`NEW_UDI_DI_REQUIRED`), or cannot be decided (`UNKNOWN`); it shows in the simulate result and in the Impact Workspace. On the 22 frozen events it flags CE-09, CE-10 and CE-19 and nothing else, as a hand-written expectation (written first, by the same author) says. **Limits:** 4 of the 7 elements in 3.9 are modelled (name, single use, packaged sterile, quantity; and quantity is reachable by no current change type); it never invents a GTIN; it is not a label rule and does not block a release. **Still open:** a separately versioned Task C study; the Task C key was not altered |
| The 12 missing requirements | **3 added as proposed rules and 1 as a change check (10 Dec), 8 open**: see the next table |
| eIFU: the further conditions of the amended regulation | **OPEN.** `labeltwin.eifu` encodes three provisions only, and says so |

## Why so little changed in code today

The reviewer's comments are mostly about what a general-purpose compliance engine must do. This prototype's engine says "this element is
required when this fact holds" and nothing more. Most of the 13 changes need either a **new product attribute** (device class, investigational
status, conformity route) or a **new kind of obligation** (conditional format, alternatives, change-triggered requirements). Both change the
frozen product data or the engine, and they were not started on 10 Dec. Those are the next stages of work, not quick edits.

## The 12 missing requirements (open question 12)

| Requirement | Priority | Status |
|---|---|---|
| Special storage and handling conditions, 23.2(k) | High | **ADDED as a proposed rule** `EU-STORAGE-CONDITIONS` (new fact, three-language draft phrase) |
| Immediate warnings and precautions, 23.2(m) | High | **ADDED as a proposed rule** `EU-IMMEDIATE-WARNING` (new fact, three-language draft phrase) |
| Investigational-device indication, 23.2(q) | Medium | **ADDED in part** as `EU-INVESTIGATIONAL-WORDING`: it adds the words for an investigational device. It does **not** remove the CE mark or the UDI carrier, which sit in the active rules EU-CE-MARK and EU-UDI-CARRIER; those cannot change without changing the frozen benchmark. Pinned by an expected-failure test |
| Manufacturing date when no use-by date, 23.2(j) | High | OPEN: label printing support for the date is needed |
| Serial-number validation, 23.2(g) | High | OPEN |
| Damaged sterile packaging instructions, 23.3(j) | High | OPEN: the text of 23.3 is not saved in the repository |
| Device identification and intended purpose, 23.2(b) | High | OPEN (23.2(b) contents part is `EU-PACKAGE-CONTENTS`) |
| UDI-DI reassignment after qualifying changes, Annex VI Part C 3.9 | High | **ADDED as a check on the change** (`labeltwin.udi_di`), not as a label rule: see the table above. Four of the seven elements are modelled |
| US method of application or use, 21 CFR 801.109(b)(2) | High | OPEN |
| Importer information, Article 13(3) | Medium | OPEN |
| Market-specific language requirements, Article 10(11) | Medium | OPEN |
| Reprocessed single-use device information, 23.2(o) | Conditional | OPEN |

All three new rules are proposed (not active), their wording is an unreviewed draft written by the AI assistant, and the release gate blocks drafts.

### A finding from adding them: the unit pouch is full

With the earlier rules plus storage, all 24 EU labels still fit. Adding the warning as well, **12 unit pouches can no longer be drawn**: the
pouch template has no room for one more line at the 6-point minimum, and the app refuses to shrink below it. A shorter warning wording
(one line, "See the Instructions for Use.") did not help: the limit is height, not width. The shelf boxes still fit. The EU labels therefore
cannot carry every known requirement on the unit pouch without a larger template or a different layout; this is recorded and tested
(`tests/unit/test_review_missing_rules.py`), not worked around. A consequence: every EU label now shows two more known requirements as
"not in force" until those rules are activated, so the one-change release test (`test_regulatory_gap_rules.py`) states that two gaps remain.

## Addendum, later on 10 Dec (deck audit)

- **UDI-DI, sterilisation method.** The check said nothing for EO → radiation (CE-08), because the method is not one of the elements
  listed in Annex VI Part C 3.9. That turned an open question into a silent "no". It now returns `REVIEW_REQUIRED` for each pack when the
  method changes: the first sentence of 3.9 (misidentification or ambiguity in traceability) may apply, and a regulatory professional decides.
  The hand key was versioned (`data/udi_di/expected_v2.yaml`; v1 kept); 22 of 22 events match v2. Tests: `tests/unit/test_udi_di.py`.
- **US labels after EO → radiation.** No US artwork changes because none of the four encoded US rules depends on the method. That is a scope
  limit, not a finding that US labels need no change. The same run flags the US instructions-for-use sterile-barrier section.
- **One recorded end-to-end run** of that change, with refusals and a controlled barcode fault: `tests/integration/test_e2e_radiation_record.py`,
  record in `artifacts/e2e/`.
- **Re-confirmation packet** for you: `2026-12-10-reconfirmation-packet.md` (decision fields blank).
- **Two more missing requirements added as proposed rules (second round):** `EU-MANUFACTURE-DATE` (23.2(j), only without a use-by
  date) and `US-METHOD-OF-USE` (801.109(b)(2), unknown surgical-instrument status blocks). Tests in `tests/unit/test_review_missing_rules.py`.
  New count: implemented with tests 7, open 15 (9 changes, 6 missing items).
- **Recorded runs** of a PLM/ERP conflict (held, no winner, correction recalculated) and of the regulation watch (real MDR 23.2 text
  difference; RA-only acknowledgement; no rule activated): `tests/integration/test_e2e_conflict_watch_record.py`.
