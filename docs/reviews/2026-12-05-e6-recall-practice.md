# Evidence record: E6 recall/MAUDE reviews, PRACTICE ONLY (5 Dec 2026)

**Evidence item:** E6, recall/MAUDE reviews (`docs/open-evidence-items.md`; kits
`artifacts/step6-kits/recall-R1.zip`, `recall-R2.zip`).
**Counted as:** practice forms only, on the project author's decision of 5 Dec 2026. The author
confirmed that the two reviewers did the practice forms themselves. **Practice is never scored: no
result, agreement figure or claim comes from this record. E6 scored reviews stay OPEN.**
**Data label:** PUBLIC narratives (FDA), human practice ratings (PENDING REVIEW, see gaps).
**Source:** folder `Recall-MAUDE-Reviews-4oa4ruw3/practice/` from the project author's Downloads.
**Locked copies** (git-ignored, byte-for-byte) in `artifacts/evidence/e6-practice-20261205/`:

| File | SHA-256 |
|---|---|
| `ORIGINAL-cohort.json` | `b4d2bdb006856db292c88e999cc5c7384fc7fc29e7870f333e79c3e7fa3b7b19` |
| `ORIGINAL-R1-ratings.json` (reviewer field "salil jha - R1") | `523ef2eef036f80b2c825d1b2501e70bb83353d38f4c93d50f88b29feb5b4ce3` |
| `ORIGINAL-R2-ratings.json` (reviewer field "Awnikant Ajay-R2") | `67b7b6022fe815fe1ead892a446cda705621e682e0543446c644cbeeda545aae` |

## Claude's checks (5 Dec)

| Check | Result |
|---|---|
| Cohort vs E3 package | the 20 practice cases are exactly `practice-PROVISIONAL.json` from the locked E3 package, same IDs and order, narratives unchanged |
| Forms | 20 rows each; IDs and narratives unchanged; every category is one of A–E or indeterminate; every rationale non-empty |
| Same category and visual cause | 18 of 20 (differ: recall/95400 A vs B; recall/90172 C vs D) |
| **Identical rationale text** | **18 of 20 rationales are word-for-word the same in R1 and R2** |

## Gaps and conflicts (disclosed)

1. **Independence not shown.** Two people working separately do not normally write 18 identical
   rationales. Either one form was copied from the other, or both came from a shared source. The
   author confirms the reviewers did the forms themselves; how they worked is not recorded.
2. **Earlier DEMO copy.** The same ratings (identical entries) are in the
   `DEMO-Third-Reviewer-Resolutions-tannwceq` package (`practice/DEMO-R1-ratings.json`,
   `DEMO-R2-ratings.json`). This folder was earlier named `DEMO-Recall-MAUDE-Reviews-4oa4ruw3`; its
   `file-checksums.json` (4 Dec 16:41) still lists the DEMO file names, and the ratings files were
   modified 5 Dec 15:36.
3. **Provisional cohort.** E3 is not frozen, so these 20 cases are the provisional practice set. If
   the frozen practice set differs, these forms do not carry over.
4. **Not counted from the same folder:** `scored-subset/` (8 hand-picked cases; the package's
   own summary calls it "purposive teaching examples; not a representative sample" and "not the final
   approved frozen study"). E6 scored forms must come from the frozen E3 sample.
5. Reviewers' role, independence from the project and date are not stated.

## Before the scored reviews

Each reviewer works alone and writes their own rationale, citing the narrative. Forms come back
separately. Identical rationale text in scored forms would block the E6 comparison.
