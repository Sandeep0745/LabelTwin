# Time and cost per label change: by hand vs with VariantSafe

Synthetic family, small studies: an **estimate**, not a field result. MEASURED numbers come from the study files named below; ASSUMPTION numbers are team estimates that the v2 timing study must replace before anyone quotes them as results.

## Measured inputs

- Labels affected per change: **14.55** (mean over 22 change events with affected labels; cycle-time run 20261209-142311).
- Machine time per label (impact, draw, read back, check): **0.72 s** (21 events ran the full cycle; stopped events are listed in the cycle-time results).
- Impact by hand: **1.5 min/label**; with the tool **1.5 min/label** (timing study v1, 2 reviewers: no saving on this step).
- Proofreading by hand: **2.229 min/label**; 4 outside readers took 26, 35, 24, 22 min for 12 labels and caught **23/32** seeded faults. The app: **7 found + 1 sent to review / 8**, none passed silently (the app changed after the test was locked).

- **Timing study v2** (data/timing_study_v2/completed; {'manual': 4, 'labeltwin': 4} sessions by method; medians, 24 labels per task): by hand {'impact': 0.479, 'artwork': 0.75, 'proofread': 0.375}, with the app {'impact': 0.125, 'artwork': 0.302, 'proofread': 0.177} (minutes per label for impact, artwork and proofread). These replace the v1 impact times and the proofreading and tool-side assumptions above. **Provenance:** compiled by the project author from sessions the author states were run by real people; not independently verified, facilitator not recorded, all four reviewers had seen the labels before (data/timing_study_v2/completed/PROVENANCE.md).
- **Not measured:** a person redrawing a corrected label in design software. By hand the reviewers wrote a redline sheet; the app drew the labels. That redraw stays an ASSUMPTION and is added to the by-hand artwork time.

## Minutes per affected label (base scenario)

| Step | By hand | Basis | With VariantSafe | Basis |
|---|---|---|---|---|
| impact | 0.48 | MEASURED (study v2) | 0.12 | MEASURED (study v2) |
| artwork | 20.75 | MEASURED redline + ASSUMPTION redraw | 0.30 | MEASURED (study v2) |
| proofread | 0.38 | MEASURED (study v2) | 0.18 | MEASURED (study v2) |
| approval | 6.00 | ASSUMPTION | 6.00 | ASSUMPTION (same both ways) |
| **total** | **27.60** | | **6.60** | |

## Per change and per year

| Scenario | Hours per change (hand / tool) | Time saved | Person-hours per year | People cost per year, INR | Escaped faults per year | Escape cost per year, INR |
|---|---|---|---|---|---|---|
| low | 4.27 / 1.6 | 62.5% | 85 / 32 | 51,228 / 19,218 | 2.8 / 0.0 | 140,500 / 0 |
| base | 6.69 / 1.6 | 76.1% | 335 / 80 | 334,698 / 80,074 | 14.1 / 0.0 | 2,810,000 / 0 |
| high | 11.54 / 1.6 | 86.1% | 1154 / 160 | 1,731,596 / 240,220 | 56.2 / 0.0 | 56,200,000 / 0 |

**low** = every assumption least favourable to VariantSafe. Approval time is assumed equal in both arms: no saving is claimed for RA and QA review.

## What is not shown yet

- Approval (RA and QA) time is an ASSUMPTION, equal in both arms: with it included, the saving on the whole job is much smaller than the saving on the steps the study timed.
- The by-hand redraw time is an ASSUMPTION and drives most of the by-hand total.
- Escape cost and faults per change are ASSUMPTIONS; the catch rates are MEASURED on 12 seeded labels and 4 readers, far too few for a precise rate.
- One synthetic family; real portfolios and real reviewers may differ.
