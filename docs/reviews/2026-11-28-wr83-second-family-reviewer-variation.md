# Review record: WR-83 second-family exercise, reviewer variation (28 Nov 2026)

**Gap:** #1, test on a second device family. **Recorded by:** Claude, 1 Dec 2026, from the project
author's file `reviewer variation original.csv`, which the project author designates as the original
record. Copy in this repository: `docs/reviews/2026-11-28-wr83-reviewer-variation.csv` (64 rows).

## What it is

| Field | Value (project author's statement) |
|---|---|
| Family | FieldScale WR-83 wound ruler, short (WR-83-S) and long (WR-83-L); 16 label variants (US-en, EU-en/de/fr; unit and shelf) |
| Change notices | CN01 UDI update (short ruler), CN02 Rx + single-use (short ruler), CN03 printed device name change (long ruler, catalogue number unchanged), CN04 no-change control |
| Reviewers | Awnikant and Saksham: CSE engineering students; answered separately; given project context; had not seen the project code. The file holds one first-pass answer per label |
| Reviewer session | 28 Nov 2026 |
| Expected answers | Written by the project author (Pranjal Tyagi) on 26 Nov 2026, after LabelTwin ran, **without seeing LabelTwin's output**; not frozen by hash before the run |
| LabelTwin answers | CN01–CN04 run through the change-impact workflow with the WR-83 inputs; each label's action and edits copied by hand into the table. No run ID saved |
| Not recorded | WR-83 family files (product facts, label contents, notice texts): not in this repository |

## Results (scored by Claude against the expected answers)

| Notice | Labels expected to change | Reviewers found | LabelTwin found |
|---|---|---|---|
| CN01 UDI update | 4 | 3 (missed EU-English: treated as the same proof as US-English) | 4 |
| CN02 Rx + single-use | 8 | 8 (but 6 EU labels missing the do-not-reuse symbol edit) | 8, edits exact |
| CN03 device name change | 8 | 8 | **0** |
| CN04 no change (control) | 0 | 0 | 0 |
| **Total** | **20** | **19/20, 0 flagged by mistake, 6 incomplete edits** | **12/20, 0 flagged by mistake** |

**LabelTwin miss:** CN03, all 8 long-ruler labels. Logged as **D-004** in
`data/oracle_manifests/discrepancies.yaml`. **User decision, 1 Dec 2026: disclosed as a known gap** (no fix). Best hypothesis: no active rule requires the
printed device name (MDR 23.2(a)/(b) is a disclosed coverage gap, requirement.md M-11).

**Reading:** reviewers and LabelTwin missed different things. The reviewers missed a label ID and a
symbol edit that LabelTwin caught; LabelTwin missed a change type the reviewers caught.

## How to describe it

"Second device family (WR-83), 4 change notices, 64 label decisions. Expected answers written by
the project author without seeing LabelTwin's output; two CSE students' answers and LabelTwin's
output compared with them. Reviewers 19/20, LabelTwin 12/20 (missed the device-name change)."
The expected answers were written by the person who built the rules and were not frozen before the
run, so this is not the blinded independent challenge of `data/independent_challenge/` (ADR-024).
