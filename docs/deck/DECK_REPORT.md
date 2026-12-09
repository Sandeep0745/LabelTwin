# Deck report: VariantSafe_Final (10 slides), 10 Dec 2026

Files: `docs/deck/VariantSafe_Final.pptx` (editable) and `.pdf` (exported by PowerPoint), built by
`docs/deck/build_deck_final.py`. The previous version is kept in `docs/deck/archive-20261210/`. The builder runs
`scripts/verify_claims.py` first and refuses to build if any published number differs from its result file.

Size: PPTX 1.6 MB, PDF 0.97 MB (limit 5 MB). Exactly 10 slides. About 2,300 words including tables and source lines,
above the 1,500-1,900 target: slide 2 alone carries the 18 stages, the opportunity matrix and the 10 pain points.

## 1. Slide-wise modifications

| # | Before | After |
|---|---|---|
| 1 | Six result cards, four pillar boxes | Product, tagline and a one-sentence promise; the obligation compiler named as the core; **four** headline metrics; a 32-label grid showing one real change reaching 24 EU labels in 3 languages and 2 pack levels; team, institute, linked GitHub profiles, repository, evidence index and a QR code |
| 2 | Process map, FMEA, pains | Same coverage, plus the concrete EO → radiation chain (1 fact → 24 labels → 2 symbols → 3 texts → 1 IFU section), patient and business consequence, and an **automation opportunity matrix** (activity, root cause, technology, control, RPN → target, status) |
| 3 | Dense stakeholder and approach tables | **Four pillars** with the 8 stakeholders mapped to them; a manual vs where-used vs VariantSafe comparison; the 10 suggested approaches as status chips |
| 4 | Small screenshots | An 8-step flow band; **genuine before/after German pouch** (both drawn by the application's renderer) with the changed line boxed; the clause (MDR Annex I 23.2(l)); IFU and UDI-DI side results; RELEASED and HOLD states from the application |
| 5 | Layout loop and agents | The loop as six steps (wish → propose → refuse → repair → pass → human picks); standard vs AI layout; the last **completed** result (7/10, prompt v3), the target not met, the newer run marked as in progress; which agents use AI and which do not |
| 6 | Four-column architecture | **Six layers**; solid = implemented, dashed = planned (live PLM/ERP link, MES); AI layer marked advisory with a red arrow into the core; human boundary named; closure formulas; why it finds new obligations; fail-closed claim limited to the encoded and tested scope |
| 7 | Mixed panels | A **nine-step genuine trace** of revision rev-59dd0f48bf (clause, rule ID, fact, element, file hash, verification, RA/QA time, release, change order eco-20261122-32636773); a blocked barcode fault; six checks beyond the label |
| 8 | Paragraph-heavy | Grouped bar chart with **counts and percentages** for all five measures vs today's methods; evidence table by who set the answer (outside fault set correctly described as team-made); the same-author limit in one short box |
| 9 | Table-heavy | 38.5 → 14.5 min chart; tiles for missed labels 26 → 1, error-free sessions, SUS, confidence; **scale line chart** (32 to 8,000 labels); cost model labelled as modelled, with the base saving ₹2.55 lakh; excluded costs stated |
| 10 | Roadmap and limits | Regulatory scope; the review as a **ladder** (25 findings, 5 implemented with tests, 3 already met in part, 0 confirmed by the reviewer, 17 open); scope notes in one place; four gated phases; closing statement; links and QR |

## 2. Claim verification (21 claims checked by `scripts/verify_claims.py`, all match)

| Claim on the slides | Value | Evidence file | Version / date | Independence |
|---|---|---|---|---|
| Affected labels | 262/262 (search 226/262) | `artifacts/evaluation/20261122-ccbe61b-20261122-heldout/ci_summary.json` | commit ccbe61b, 22 Nov | team key, frozen first |
| Existing elements | 352/352 (search 276/352) | same | same | same |
| New elements | 4/4 (search 0/4) | same | same | same |
| Seeded defects blocked | 191/192 (artwork compare 157/192) | same | same | team fault injector |
| Correct labels passed | 54/54 (artwork compare 24/54) | same | same | same |
| Outside readers | 23/32; app 7 + 1 to review / 8 | `docs/independent-test/results/20261209-081912/results.json` | 9 Dec | outside people, team-made faults |
| Timing study | 38.5 → 14.5 min (62.3%, 2.66×); missed 26 → 1; SUS 42.5 → 81.25; error-free 0/4 → 3/4 | `data/timing_study_v2/completed/` | 10 Dec | 4 outside testers; compiled by the author |
| Scale | 8,000 labels, median 12.9 s, max 13.3 s, 143 MB | `artifacts/scale/20261209-161326/results.json` | 9 Dec | synthetic clones |
| AI layouts | 7/10 (standard 4, fixed search 2) | `artifacts/evaluation/20261208-120212-everyday-layouts-REPLAY` | 8 Dec, prompt v3 | outside wishes, not blind |
| Plain-language | 20/20 and 10/10 | `artifacts/evaluation/20261208-074046-everyday-LIVE`, `-084903-everyday-changes-LIVE` | 8 Dec | outside sentences, not blind |
| UDI-DI · IFU | 22/22 · 22/22 | `artifacts/udi_di_impact/`, `artifacts/ifu_impact/` | 9-10 Dec | team key |
| RA review | 5 accept · 13 change · 0 reject | `docs/reviews/2026-12-10-raghav-sharma-ra-review.md` | 10 Dec | outside reviewer, independence not stated |
| Cost (modelled) | base ₹3.35 → ₹0.80 lakh | `artifacts/cost_model/20261209-194424/results.json` | 9 Dec | assumption-driven |
| Recall events | 1,550 | `docs/reviews/2026-12-06-openfda-recheck.md` | data to 3 Dec | public data |
| Rules | 10 active · 12 proposed | `docs/citation-review.md` (generated) | 10 Dec | — |
| Tests | 1,137 passed, 1 skipped, 1 expected failure, 0 failed | full run of 10 Dec (18 min) | commit 9f670db plus the deck changes | automated |

Corrections made while checking: the review ladder was first drawn as 26 findings / 6 implemented; the major UDI-DI
finding is also one of the 12 missing items, so the true counts are 25 and 5. The defect bar was first rounded to 100%;
it now reads 99.5%.

## 3. Case-study coverage

| Requirement | Where |
|---|---|
| Criteria 1-7: problem · regulatory · AI label design · AI platform · end-to-end · accuracy · traceability | 2-3 · 10 · 5 · 3, 5, 6 · 4 · 8-9 · 7 |
| 10 pain points | 2 (listed), answered across 3-9 |
| 8 stakeholders | 3 (mapped to pillars) |
| 18 lifecycle stages | 2 (with automation status) |
| 6 recommended steps: discover, analyse, innovate, design labels with AI, architecture and workflow, measure | 2 · 2 · 3 · 5 · 4, 6 · 8-9 |
| 10 potential approaches with status | 3 |
| Business, patient safety, sustainability, scalability | 2, 9 |

## 4. Strict criterion score (equal weights assumed: the brief gives none)

| Criterion | Score /10 | Why not higher |
|---|---|---|
| Understanding of the problem | 9.5 | — |
| Regulatory awareness | 8.5 | 17 review findings open; reviewer has not seen the fixes; no licensed ISO symbols |
| AI label design | 8.0 | 7/10 vs own target 8/10; tests not blind |
| AI / automation platform | 9.0 | PLM/ERP and line integration simulated |
| End-to-end coverage | 8.5 | line print simulated, production on roadmap, one device family |
| Accuracy and validation | 7.5 | answer keys and fault injector by the team; small human studies (n = 4); no outside-authored key |
| Traceability and auditability | 9.5 | signatures not a validated Part 11 system |
| **Total** | **60.5 / 70 = 86%** | |

**95+ is not defensible today.** The deck is now well organised and every number checks against its file; what holds the
score is evidence only outside people can add.

## 5. Remaining improvements

| Kind | Item |
|---|---|
| PPT | Trim slide 2 further if the 1,900-word target is strict; record the 3-minute video from these slides |
| Prototype code | Investigational-device exemptions (needs a frozen-benchmark rule version path); year-month dates; date-of-manufacture printing; a "format only if printed" obligation; a larger pouch template or layout for the full EU set |
| Additional testing | Finish the D2 run (3 wishes need Gemini calls); an outside-authored answer key for 10+ changes; a second device family by an independent preparer; real printed labels and phone photos |
| External regulatory confirmation | The RA reviewer confirms or corrects the response record; licensed ISO 15223-1 and 20417 checks |
