# Time and cost per label change: by hand vs with VariantSafe

Synthetic family, small studies: an **estimate**, not a field result. MEASURED numbers come from the study files named below; ASSUMPTION numbers are team estimates that the v2 timing study must replace before anyone quotes them as results.

## Measured inputs

- Labels affected per change: **14.55** (mean over 22 change events with affected labels; cycle-time run 20261209-142311).
- Machine time per label (impact, draw, read back, check): **0.72 s** (21 events ran the full cycle; stopped events are listed in the cycle-time results).
- Impact by hand: **1.5 min/label**; with the tool **1.5 min/label** (timing study v1, 2 reviewers: no saving on this step).
- Proofreading by hand: **2.229 min/label**; 4 outside readers took 26, 35, 24, 22 min for 12 labels and caught **23/32** seeded faults. The app: **7 found + 1 sent to review / 8**, none passed silently (the app changed after the test was locked).

## Minutes per affected label (base scenario)

| Step | By hand | Basis | With VariantSafe | Basis |
|---|---|---|---|---|
| impact | 1.50 | MEASURED | 1.50 | MEASURED |
| artwork | 20.00 | ASSUMPTION | 2.01 | ASSUMPTION + MEASURED machine time |
| proofread | 2.23 | MEASURED | 0.50 | ASSUMPTION |
| approval | 6.00 | ASSUMPTION | 6.00 | ASSUMPTION (same both ways) |
| **total** | **29.73** | | **10.01** | |

## Per change and per year

| Scenario | Hours per change (hand / tool) | Time saved | Person-hours per year | People cost per year, INR | Escaped faults per year | Escape cost per year, INR |
|---|---|---|---|---|---|---|
| low | 4.78 / 3.16 | 34.0% | 96 / 63 | 57,411 / 37,865 | 2.8 / 0.0 | 140,500 / 0 |
| base | 7.21 / 2.43 | 66.3% | 360 / 121 | 360,464 / 121,396 | 14.1 / 0.0 | 2,810,000 / 0 |
| high | 12.06 / 2.12 | 82.4% | 1206 / 212 | 1,808,892 / 318,718 | 56.2 / 0.0 | 56,200,000 / 0 |

**low** = every assumption least favourable to VariantSafe. Approval time is assumed equal in both arms: no saving is claimed for RA and QA review.

## What is not shown yet

- Artwork and tool-side proofreading minutes are ASSUMPTIONS. The v2 timing study (docs/timing-study-v2/PROTOCOL.md) measures them on the full cycle.
- Escape cost and faults per change are ASSUMPTIONS; the catch rates are MEASURED on 12 seeded labels and 4 readers, far too few for a precise rate.
- One synthetic family; real portfolios and real reviewers may differ.
