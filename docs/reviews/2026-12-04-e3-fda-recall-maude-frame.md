# Evidence record: E3 recall and MAUDE frame, received 4 Dec 2026 (NOT FROZEN)

**Evidence item:** E3 (`docs/open-evidence-items.md`). **Data label:** PUBLIC (FDA openFDA device
recall and MAUDE records), with PROVISIONAL automated screening.
**Received:** folder `FDA-Recall-MAUDE-2020-2025-qlaqm337` from the project author's Downloads,
files dated 4 Dec 2026 16:04–16:10 IST.
**Locked copy:** `artifacts/evidence/e3-fda-recall-maude-20261204/` (git-ignored, 103 MB),
byte-for-byte. Its `file-checksums.json` (SHA-256
`9b2900820f73b2baf49967482cdde51a9a6b3eb1e6d46b43a16d51fab483d86e`) lists all 23 other files;
every listed hash was re-verified by Claude on the original and on the copy. Never edit the copy;
a reviewed frame or plan is a new file.

**Collector:** not stated in the package. Its README says it was assembled with automated
screening and wrote nothing to the project. **To confirm:** who ran the download (person or AI
tool), on whose instruction.

## What was checked (Claude, 4 Dec)

| Check | Result |
|---|---|
| All 23 file hashes vs `file-checksums.json` | match; no unlisted or missing files |
| Raw pages vs `query-provenance.json` | 8 pages, hashes match; recall 6 pages = 2,849 rows = API total; MAUDE 2 pages = 928 rows = API total |
| Source update dates (`meta.last_updated`) | recall 2026-12-03; MAUDE 2026-11-25 |
| Retrieval | 2026-12-04 10:35–10:37 UTC (recall), HTTP 200; no API key in any stored URL |
| Frame | 1,936 rows, one per recall `res_event_number` / MAUDE `mdr_report_key`; no duplicate keys; no empty narratives |
| Included (automated) | recall 2020-22: 185; recall 2023-25: 182; MAUDE: 719 |
| Excluded (automated, with reasons) | recall 641; MAUDE 209 |
| Project sampler (`scripts.evaluation_freeze sample`) on the received frame and plan | accepted; reproduces the package's preview exactly: 919 scored cases (200 recall + 719 MAUDE), same order; 20 practice; pin `sha256:e5ec4754…361d` |

Hashes prove the files are consistent with each other, not when or by whom they were made, and not
that they match FDA today (no re-download was done).

## Queries (verbatim from the provenance)

- Recall: `event_date_initiated:[2020-01-01 TO 2025-12-31] AND (reason_for_recall:label* OR
  reason_for_recall:packag* OR reason_for_recall:"instructions for use" OR reason_for_recall:barcode
  OR reason_for_recall:UDI OR reason_for_recall:"wrong product" OR reason_for_recall:"wrong size")`
- MAUDE: `date_received:[20200101 TO 20251231] AND (mdr_text.text:"wrong label" OR
  mdr_text.text:mislabeled OR mdr_text.text:mislabelled OR mdr_text.text:"incorrect label" OR
  mdr_text.text:"label mix" OR mdr_text.text:"packaging mix" OR mdr_text.text:"wrong packaging")`

## Problems before a freeze

1. **Reviewer workload.** The current plan gives each reviewer **919 scored narratives** (median
   about 2,100 characters; the longest 124,805) plus 20 practice. At about 2 minutes each that is
   roughly 30 hours per reviewer, so it cannot be done by 12 Dec. The sampler always includes every
   eligible MAUDE report; it has no MAUDE quota, so reducing MAUDE needs a small code change or a
   new plan, decided and recorded **before** the freeze.
2. **Screening is automated (regex), not reviewed.** The package asks for human review of all
   1,936 inclusion and exclusion decisions before freezing. Alternative: declare the automated rule
   as the eligibility rule, disclose it, and let reviewers mark a case indeterminate.
3. **Coverage.** "All eligible MAUDE" means all within the seven text phrases above, not every
   relevant report. Sample proportions are not incidence or prevalence.
4. **Status.** `plan.json` says `PROPOSED_NOT_APPROVED_NOT_PREREGISTERED`. No reviewer forms may be
   generated until the plan is decided and the sample is frozen.

## Decisions

| Date | Decision | By | Consequence |
|---|---|---|---|
| 4 Dec | **Keep all 919 scored cases** (200 recall in two quotas of 100 + all 719 automatically eligible MAUDE) and 20 practice, as in the received `plan.json`. No MAUDE cap, no code change | User | About 30 h of reading per reviewer at ~2 min per case. Cases a reviewer does not finish are reported as missing, never dropped or replaced; agreement and prevalence are reported on the cases both reviewers completed, with that count stated |
| 4 Dec | **Review the screening by hand.** A named person checks all 1,936 automatic include/exclude decisions (1,086 included, 850 excluded) and fills `reviewer_code`, `reviewed_eligible`, `reviewed_exclude_reason` and `review_notes`, as `eligibility-review.json` provides | User | The reviewed decisions produce a new reviewed frame (the received `frame.json` stays as is); the sampler then runs on it, and the quota and practice-reserve checks are repeated before the freeze. The 919-case count can change if eligibility changes (fewer than 100 eligible in a recall stratum would need a decision) |

## Hand-review sheet (built 4 Dec)

`artifacts/evidence/e3-eligibility-review-sheet/` (git-ignored, 16 MB), made with
`python -m scripts.eligibility_review sheet` from the locked copy:

- `review-sheet.csv` (SHA-256 `3191b6dd6ce5b11df70b8504546e92910c526876d0d12cce468201183b66c7d5`):
  1,936 rows in frame order (recall 367 included / 641 excluded; MAUDE 719 / 209), each with the
  automatic decision and reason, matched term or recall product IDs, a 1,500-character excerpt
  (1,348 are cut), the full-text file name, the FDA link and four blank columns.
- `narratives/` (1,936 full texts), `HOW-TO.txt` (reviewer instructions), `sheet-binding.json`
  (SHA-256 `84f41096…ceba`; pins the frame, the form and each record's narrative hash).
- Pipeline check on a scratch copy filled by script to mirror the automatic decisions (not a
  review): `apply` accepted the Excel-style save, changed 0 decisions, and the sampler reproduced the
  same 919 cases and 20 practice in the same order.

After the review: `python -m scripts.eligibility_review apply FRAME FORM SHEET_DIR PLAN OUT_DIR`
refuses blank, inconsistent or edited rows and writes new files only (reviewed frame, filled form,
summary with the changed counts and the sampler's quota check).

Still open before the freeze: the hand review itself (reviewer named and recorded) and who collected the package.

**E3 status:** received and verified; NOT frozen. E6 and E7 wait for the freeze.
