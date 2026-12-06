# Line check: SIMULATED line-side scan (review fix 7, ADR-025)

Not line clearance. Written offline by `scripts/demo_line_check.py` on a temporary database; RA, QA
and operator steps are scripted demo users. Pack: `CVC-7020-15-1L:unit:US-en`. R1 = released under change A (effective
20 Nov); R2 = released under change B (effective 1 Dec), which superseded R1.

| Scan | Outcome | Reasons | GS1 GTIN read | Revision code read |
|---|---|---|---|---|
| current_pack_wo1 | ACCEPT | - | 00614141702015 | rev-9184ef1034 |
| current_pack_wo2 | ACCEPT | - | 00614141702015 | rev-0dbeb7d702 |
| old_pack_wo2_superseded | HOLD | SUPERSEDED_REVISION | 00614141702015 | rev-9184ef1034 |
| old_pack_wo1_still_in_effect_21nov | ACCEPT | - | 00614141702015 | rev-9184ef1034 |
| old_pack_wo_future_stale_work_order | HOLD | WORK_ORDER_REVISION_SUPERSEDED | 00614141702015 | rev-9184ef1034 |

The old pack's GS1 barcode is identical to the new pack's (same GTIN and lot), yet it is held for
WO2: only the revision code in the print-job strip tells the two artworks apart. For WO1 (production
on 21 Nov, before B takes effect) the same old pack is correctly accepted. Every work order and scan
is a hash-chained audit event (`results.json` → `audit`; chain check: True).

Files: `print_job_old_R1.*`, `print_job_new_R2.*` (released artwork unchanged + revision strip),
`results.json` (work orders, every scan, audit events).
