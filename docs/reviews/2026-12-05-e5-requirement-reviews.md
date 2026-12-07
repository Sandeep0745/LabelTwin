# Evidence record: E5 requirement reviews, received 5 Dec 2026 (COUNTED, with gaps)

**Status (5 Dec 2026): E5 COUNTED** on the project author's decision, as a combined document
confirmed real by the author. Disclosed with it: the two reviews were not returned as separate
`ratings.json` files, so it is not shown that they were done without seeing each other; each
reviewer's role, independence and review date are not stated; the author of the combined sections
is not stated. Any result that uses E5 must carry these gaps.

**Evidence item:** E5, requirement reviews, 2 reviewers × 14 entries (`docs/open-evidence-items.md`;
kits `artifacts/step6-kits/requirements-R1.zip`, `requirements-R2.zip`).
**Data label:** human review, combined document (gaps disclosed below).
**Recorded by:** Claude, after the project author confirmed on 5 Dec 2026 that these are real
reviews (not a demo).
**Source file:** `Independent-Requirement-Reviews.md` from the project author's local folder, saved
5 Dec 2026 11:28 IST, 12,073 bytes.
**Locked copy:** [`2026-12-05-e5-requirement-reviews-ORIGINAL.md`](2026-12-05-e5-requirement-reviews-ORIGINAL.md),
byte-for-byte, SHA-256 `0b8c1208cdc8873c04afd7604a660b5d05b6eca87ea5b337cced14db29a286f6`
(stored verbatim: `.gitattributes` rule `docs/reviews/*-ORIGINAL.* -text`).

**Revised file (5 Dec 2026, 15:43 IST).** A second version of the same file was supplied, 12,063
bytes, locked byte-for-byte as
[`2026-12-05-e5-requirement-reviews-v2-ORIGINAL.md`](2026-12-05-e5-requirement-reviews-v2-ORIGINAL.md),
SHA-256 `23097c776b7072ab0a4153d81a36ac57a1c45f9a5a085098df474d8c327b3b01`. The only change
(checked by diff): the two "Review ID" lines read `R1` and `R2` instead of `DEMO-R1` and `DEMO-R2`.
The overview table still says DEMO-R1 and DEMO-R2. Names, categories and rationales are unchanged,
so the transcribed ratings, the comparison and the E7 `ratings_hash` below stay valid. The open
conflict below is not resolved by this version.

**Lock rule.** The locked copy is never edited. Each reviewer's own `ratings.json`, or any
corrected answer, is a new file with its own date and hash, recorded beside this one.

## Open conflict (found 5 Dec 2026; with the reviewers to fix)

E5 stays COUNTED on the project author's decision. Until this is fixed, any use of E5 must state it.

A second package, `DEMO-Third-Reviewer-Resolutions-tannwceq` (project author's Downloads; not
recorded as evidence), contains the same 14 requirement ratings under other names:

| | This record (combined document) | `requirements/DEMO-R*-ratings.json` in that package |
|---|---|---|
| R1 ratings | Sawan Kumar | "salil Jha-R1" |
| R2 ratings | Saksham Aggarwal | "Awnikant Ajay-R2" |
| Third-reviewer resolutions | — | "Saksham Aggarwal-REQ" |

1. **Same text, different authors.** Both packages' R1 and R2 ratings are identical in every
   category and rationale (all 14 entries, checked by script). The same text cannot be two
   different people's independent work, so who wrote each set is unresolved.
2. **Third reviewer is a party to the dispute.** Under this record's names, the person resolving the
   6 disputes (Saksham Aggarwal) is R2. A third reviewer must be neither R1 nor R2.
3. **Files changed after their checksums.** That package's `file-checksums.json` (4 Dec 16:48)
   does not match its 9 rating and resolution files or its summary, all modified 5 Dec 11:28; the
   names differ in spelling between files ("salil Jha", "Salil Jha"); a listed `READ-ME.txt` is missing.
4. **Marked as a demonstration.** Package and file names say DEMO; the resolutions say "For this
   demonstration" 4 times; its summary says the forms were "transcribed from previous chat".
5. **Different ratings hash.** Its resolutions bind `sha256:85c2…5751`, not this record's
   comparison hash `sha256:51d967fd…0a50d21`, so the project's `compare` would refuse them.

**To fix (reviewers):** state who wrote the R1 ratings and who wrote the R2 ratings, each with role,
independence and date; and name a third reviewer who is neither of them.

## Reviewers, as stated in the file

| Code in file | Name | Perspective (stated) | Role, independence, review date |
|---|---|---|---|
| DEMO-R1 | Sawan Kumar | Verification-focused | **Not stated** |
| DEMO-R2 | Saksham Aggarwal | Evidence-and-scope-focused | **Not stated** |

**About the "DEMO" codes.** The file labels the reviewers DEMO-R1 and DEMO-R2. The project author
confirmed on 5 Dec 2026 that the reviews are real. The codes are recorded as written.

## Claude's checks (5 Dec)

| Check | Result |
|---|---|
| IDs vs kit `ratings.json` | all 14 IDs present for each reviewer, same set and order as the kit |
| Categories | every choice is one of the kit's six categories |
| Records hash | `sha256:cf9e7873…d58c` in the file matches the kit's `records_hash` for R1 and R2. The hash is pre-filled in the blank form, so it shows the writer had the kit, not who did each review |
| Return format | **Does not match the protocol.** The kit asks each reviewer to return their own `ratings.json` privately, kept separate. This is one combined document with a joint overview, combined findings, recommended actions and an overall assessment. It does not show who wrote that text or that the two reviews were done without seeing each other |
| Rationale | present for all 28 entries |

## Category choices, R1 vs R2 (as recorded; agreement 8 of 14, counted by Claude)

| Requirement ID | R1 | R2 | Same? |
|---|---|---|---|
| EU-CE-MARK_CE_MARK | verify symbol | multiple checks | no |
| EU-CE-MARK_CE_NOTIFIED_BODY_ID | verify printed text | multiple checks | no |
| EU-LOT-NUMBER_LOT_NUMBER | multiple checks | multiple checks | yes |
| EU-SINGLE-USE_SINGLE_USE_STATEMENT | verify printed text | verify printed text | yes |
| EU-SINGLE-USE_DO_NOT_REUSE_SYMBOL | verify symbol | insufficient evidence | no |
| EU-STERILE-INDICATION_STERILE_INDICATION | multiple checks | multiple checks | yes |
| EU-UDI-CARRIER_UDI_DI | verify barcode and HRI | multiple checks | no |
| US-MFR-NAME-PLACE_MANUFACTURER_NAME | verify printed text | verify printed text | yes |
| US-MFR-NAME-PLACE_MANUFACTURER_ADDRESS | verify printed text | verify printed text | yes |
| US-MR-UNSAFE-DEMO_MR_UNSAFE_SYMBOL | verify symbol | insufficient evidence | no |
| US-RX-ONLY_RX_STATEMENT | verify printed text | verify printed text | yes |
| US-UDI-LABEL_UDI_DI | verify barcode and HRI | verify barcode and HRI | yes |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONAL_SYMBOL | verify symbol | verify symbol | yes |
| US-MR-CONDITIONAL-DEMO_MR_CONDITIONS_STATEMENT | verify printed text | insufficient evidence | no |

The six disagreements are for the third reviewer (E7). This table is a hand count from the
document, not a scored comparison; the project's comparison runs on the two `ratings.json` files.

## Transcribed ratings files and comparison (5 Dec)

The reviewers did not return `ratings.json` files. On the project author's instruction (5 Dec),
Claude transcribed each reviewer's table into the kit's own blank form, so the project's comparison
and the E7 binding can run. Folder `docs/reviews/2026-12-05-e5-ratings/`:

- `ratings-R1-transcribed.json`, `ratings-R2-transcribed.json`: kit form (`reviewer`,
  `records_hash`, IDs unchanged), category and rationale parsed by script from the locked original
  (rationales verbatim, checked; category case normalised to the kit option, e.g. "Verify barcode
  and HRI" → `verify barcode and HRI`). Each carries a `transcription` block: transcribed by Claude,
  `not_returned_by_reviewer: true`, source file and SHA-256. **These are Claude's transcription,
  not files the reviewers produced.**
- `comparison.json`: output of `python -m scripts.evaluation_freeze compare` on the kit's frozen
  `requirements-v1.json` (pin `sha256:eaa1de62…9966`, artwork hashes re-checked):
  8 of 14 agree, Cohen's kappa 0.46 (agreement Wilson 95% interval 0.33–0.79), 6 disputed,
  `complete: false`. **`ratings_hash` for E7: `sha256:51d967fd80dd4f1a8e8ee8bee99e2949fa178d8acc42d2768318cdcef0a50d21`.**
  The third reviewer's resolution file must carry this hash and resolve exactly the 6 disputed IDs.

## Points raised (summary; not yet acted on)

- Presence of a symbol, statement or identifier is not correctness or applicability.
- Company-policy requirements (do-not-reuse symbol, MR demo symbols) need controlled policy
  evidence and authoritative artwork; they should not read as legal obligations.
- UDI: also cover applicability, packaging levels, placement, wrong identifiers and decode failures.
- US manufacturer name and place: the manufacturer-only check is narrower than the provision
  (packer or distributor, qualifying wording, street-address omission, ZIP-code provisions).
- Rx: accepted alternative statements; the separate use-information requirement is not encoded.
- Negative examples exercise one failure mode each; more failure modes are needed.

These overlap with the open findings from 1 Dec (requirement.md M-13). Any change to rules or
fixtures needs the project author's decision first.

## Gaps (disclosed; would strengthen E5 if supplied later)

1. Each reviewer's own `ratings.json` from their kit, IDs and hash unchanged, returned
   separately. Their choices may be the same as in this file.
2. For each reviewer: role, independence from the project (built or saw the rules?), review date.
3. Who wrote the combined overview, findings and assessment sections, and whether either reviewer
   saw the other's ratings before finishing their own.
