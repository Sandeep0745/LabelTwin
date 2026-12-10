# Re-confirmation packet for the RA reviewer (10 Dec 2026)

**For:** the reviewer of `2026-12-10-raghav-sharma-ra-review.md`. **From:** Team Zenith.
**Purpose:** for each finding where we changed something, show what changed and how it was tested, and ask you to decide.
The decision fields are blank on purpose: we do not fill them for you. Findings we have not worked on are listed at the end, so
you can see nothing has been hidden.

How to read each record: *original behaviour* is what the prototype did when you reviewed it. *Corrected behaviour* is what it does now.
Every test named here runs offline: `uv run pytest <file>`. A proposed rule is not active: it changes no frozen result and the release
gate still blocks its draft wording until an RA approves it.

Decision options: **Accepted** · **Changes required** · **Rejected** · **Not yet reviewed** (the default until you answer).

---

## R-1 · Major finding: a new UDI-DI after a qualifying change (MDR Annex VI Part C 3.9)

| | |
|---|---|
| Citation | Regulation (EU) 2017/745 Annex VI Part C, 3.9 (saved: `data/sources/eu-mdr-annex-vi-part-c.json`) |
| Original behaviour | No check. A change of packaged sterile status gave no UDI-DI warning (your Task C finding) |
| Corrected behaviour | `labeltwin.udi_di` compares product facts before and after every change, for every SKU and pack level. Status: `NEW_UDI_DI_REQUIRED` (listed element changed, GTIN did not), `NEW_UDI_DI_ASSIGNED`, `UNKNOWN` (listed element became unknown) and, since the deck audit, `REVIEW_REQUIRED` (a fact outside the list changed that may still cause misidentification: today the sterilisation method). It never creates a GTIN. It shows in the simulate result and the Impact Workspace |
| Files | `packages/labeltwin/udi_di.py`, `data/udi_di/triggers.yaml`, `data/udi_di/expected_v1.yaml` (kept), `expected_v2.yaml` |
| Tests | `tests/unit/test_udi_di.py` (positive, negative, unknown, review, order of precedence, no GTIN invented); `tests/integration/test_e2e_radiation_record.py` |
| Results | 22 of 22 frozen change events match key v2 (`artifacts/udi_di_impact/`, latest). Key v1 also matched 22/22; v2 changes one event (CE-08, EO to radiation) from "not flagged" to "review required" |
| Limits | 4 of the 7 listed elements are modelled (name, single use, packaged sterile, quantity). Not modelled: version or model, need for sterilisation before use, critical warnings. Keys written by our team. Not a release block: the RA decision is not yet recorded in the app |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |
| **Question for you** | Should a change of sterilisation method alone (still packaged sterile) be treated as needing a new UDI-DI, needing review, or not needing one? |

## R-2 · US-DATE-FORMAT: separate the legal format from the presence policy

| | |
|---|---|
| Citation | 21 CFR 801.18 (format); presence is company policy |
| Original behaviour | One rule required an expiry date and its format together |
| Corrected behaviour | Two proposed rules: `US-DATE-FORMAT` (801.18 format) and `US-EXPIRY-PRESENCE-POLICY` (presence, labelled policy, not law). Either can be removed alone |
| Files | `data/curated_rules/proposed/us-date-format.yaml`, `us-expiry-presence-policy.yaml` (commit db06bc8) |
| Tests | `tests/unit/test_us_date_split.py` |
| Limits | The engine can only say "element required", not "if printed, this format"; so `US-DATE-FORMAT` still keeps the element on the label and is classed demo |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-3 · Missing requirement: special storage and handling conditions, Annex I 23.2(k)

| | |
|---|---|
| Original behaviour | Not encoded |
| Corrected behaviour | Proposed rule `EU-STORAGE-CONDITIONS`: applies only when the new `storage_conditions` fact is set; unknown fact blocks; draft wording in EN, DE, FR |
| Files | `data/curated_rules/proposed/eu-storage-conditions.yaml` (commit cae4dc0) |
| Tests | `tests/unit/test_review_missing_rules.py` (applies, not applicable, unknown; all 24 EU labels still fit) |
| Limits | Wording is an unreviewed AI draft; rule not active |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-4 · Missing requirement: immediate warnings and precautions, Annex I 23.2(m)

| | |
|---|---|
| Corrected behaviour | Proposed rule `EU-IMMEDIATE-WARNING` with a new fact and draft wording |
| Files / tests | `data/curated_rules/proposed/eu-immediate-warning.yaml`; `tests/unit/test_review_missing_rules.py` |
| Finding from testing | With this rule, **12 unit pouches cannot be drawn** at the 6 pt minimum: the pouch template has no room. The app refuses rather than shrinking text. A larger pouch or layout is needed |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-5 · Missing requirement: investigational-device indication, Annex I 23.2(q)

| | |
|---|---|
| Corrected behaviour | Proposed rule `EU-INVESTIGATIONAL-WORDING` adds the words for an investigational device |
| Limits | It does **not** yet remove the CE mark or UDI carrier for investigational devices: those sit in active rules frozen with the benchmark. Pinned by an expected-failure test |
| Files / tests | `data/curated_rules/proposed/eu-investigational-wording.yaml`; `tests/unit/test_review_missing_rules.py` |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-6 · EU-AUTHORISED-REP and EU-DEVICE-NAME: check against approved master data

| | |
|---|---|
| Corrected behaviour | Already true by construction (printed text comes from the master fact); now proved: a label whose representative or name differs from master data is blocked |
| Tests | `tests/unit/test_master_data_checks.py` (commit db06bc8) |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-7 · Missing requirement: date of manufacture when there is no use-by date, Annex I 23.2(j)

| | |
|---|---|
| Original behaviour | Not encoded |
| Corrected behaviour | Proposed rule `EU-MANUFACTURE-DATE`: required only when `has_expiration_date` is false and the device is packaged; unknown use-by status → UNKNOWN (blocks). Applies to no catheter label today (they carry a use-by date) |
| Files / tests | `data/curated_rules/proposed/eu-manufacture-date.yaml`; `tests/unit/test_review_missing_rules.py` |
| Limits | The lot-number alternative in 23.2(j) is not modelled; printing the date is not built, so a device without a use-by date would be blocked at layout |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

## R-8 · Missing requirement: method of application or use, 21 CFR 801.109(b)(2)

| | |
|---|---|
| Original behaviour | Not encoded |
| Corrected behaviour | Proposed rule `US-METHOD-OF-USE`: prescription devices that are not surgical instruments. The surgical-instrument status is a new fact; while unknown the rule is UNKNOWN and blocks, instead of assuming. US labels now report it as a known legal requirement not yet in force (REVIEW_REQUIRED) |
| Files / tests | `data/curated_rules/proposed/us-method-of-use.yaml`; draft phrase `METHOD_OF_USE`; `tests/unit/test_review_missing_rules.py`; `tests/integration/test_regulatory_gap_rules.py` |
| Limits | Draft wording, unreviewed; release gate blocks it |
| **Your decision** | ☐ Accepted ☐ Changes required ☐ Rejected ☐ Not yet reviewed · Comment: |

---

## Still open (not worked on, listed so nothing is hidden)

EU-CE-MARK investigational and notified-body conditions · EU-LOT-NUMBER text equivalents and serial-number validation ·
EU-SINGLE-USE per-part basis · EU-UDI-CARRIER exemptions · US-MFR-NAME-PLACE packer/distributor statements · US-MR-CONDITIONAL IFU content ·
US-MR-UNSAFE text-or-symbol · US-RX-ONLY exceptions · US-UDI-LABEL exemptions · EU-MD-INDICATION alternatives ·
EU-PACKAGE-CONTENTS on unit pouches · EU-USE-BY-DATE year-month · EU-MFR-NAME-ADDRESS trade names ·
serial-number validation 23.2(g) · damaged sterile packaging 23.3(j) · intended purpose 23.2(b) · importer, Article 13(3) · language, Article 10(11) · reprocessed devices 23.2(o).

Count: 25 findings (13 rule changes and 12 missing items). Implemented in code with tests: 7 (R-1 to R-5, R-7, R-8). Already met and now tested: R-6.
Already disclosed in part: 3. Confirmed by you: 0. Open: 15 (9 rule changes, 6 missing items).

**Reviewer name / date / signature:** _________________________________
