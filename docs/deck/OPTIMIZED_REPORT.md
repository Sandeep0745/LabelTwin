# VariantSafe_Final_Optimized: change report, evidence map and strict score (10 Dec 2026)

Deliverables: `docs/deck/VariantSafe_Final_Optimized.pptx` (1.4 MB) and `.pdf` (0.9 MB), 10 slides, built by
`docs/deck/build_deck_optimized.py`. Presentation only: no prototype code, dataset, test result, experiment record or
review file was changed (`git status` after the build lists only the builder, the two deck files, two copied images
and this report). The round-3 deck `VariantSafe_Final.pptx` and its builder are kept unchanged.

The builder refuses to write the deck if `scripts/verify_claims.py` reports any mismatch (25 of 25 match), **and**
if any of the 15 numbers this deck adds differs from its file (block `EXTRA CHECKS` in the builder).

## 1. Factual-consistency audit (section 7 of the brief)

| # | Point | Finding | Action |
|---|---|---|---|
| 1 | AI layout example vs successful cases | Old slide 5 showed C1, which the AI **missed** in the final run | Replaced by C2, a met wish: try 1 refused (`DOES_NOT_FIT`, needs 186.1 pt of 183.9 pt at 6 pt), try 2 accepted and met |
| 2 | Fresh vs replayed AI answers | Old slide said "live Gemini results". `result.json`: 4 LIVE tries, 16 RECORDED (replayed) | Slide 5 now says "4 new calls + 16 replayed answers" |
| 3 | Impacted labels vs released revision | 24 labels affected; 1 revision (`CVC-7020-20-3L:unit:EU-de`) released | Slide 4 card "one of the 24, governed to release" + footer |
| 4 | IFU section types vs documents | 4 IFU documents (EU-de, EU-en, EU-fr, US-en), one section (sterile barrier) | Slide 4 states 4 documents, one section |
| 5 | Frozen vs later runs | Frozen 191/192; 192/192 on 6 Dec after a fix | Slide 8 keeps 191/192, mentions 192/192 as not counted |
| 6 | Internal vs independent evidence | No independently written key exists | Slide 8 split A / B / C; "Not independently validated" stated |
| 7 | Regression count | 1,145 passed, 1 skipped, 1 xfailed, 0 failed (full run 10 Dec, see DECK_REPORT round 3) | Slide 8 |
| 8 | Active vs proposed rules | 10 active, 14 proposed (checked by verify_claims) | Slide 10 |
| 9 | Implemented vs reviewer-confirmed | 7 implemented, 0 confirmed | Slide 10 ladder |
| 10 | Physical vs simulated photos | Symbol pictures simulated; physical kit not yet printed | Slide 7 footer, slide 10 limits |
| 11 | Enterprise integration | PLM/ERP files only; live links planned | Slide 6 dashed boxes + footer |
| 12 | Measured vs modelled savings | Cost table is modelled | Slide 9 card title "modelled, not measured" |
| 13 | Sample sizes | 4 testers, 8 sessions; 4 readers; 10 wishes; 20 events | Stated on slides 1, 5, 8, 9 |
| 14 | Paths | All footer paths exist in the repository | — |
| 15 | Claims vs functionality | **Discrepancy found:** old slides 1 and 4 quoted "…by radiation instead of ethylene oxide"; the recorded run's sentence is "All catheters are sterilised by irradiation from now on" | Both slides now quote the recorded sentence |

Also corrected: slide 4 said "Audit: 10 events · chain verified". The record has 10 events **for this revision** and a
whole-chain verification of **52 events** (other test events in the same database). Both are now stated separately.
The reader-study record says the app changed after the set was locked (`app_changed_since_lock: true`); slide 8 says so.

## 2. Slide-by-slide changes

| Slide | Before | After |
|---|---|---|
| 1 | Tagline + search/compute headline | Product name 46 pt; "AI-powered medical device labeling digital twin"; four-line positioning (one change · every label · every element · every release); recorded sentence on the 32-variant matrix |
| 2 | Chain of 5 boxes | Fan-out 1 change → 24 EU labels → 3 languages → 2 pack levels; 7 consequence tags (patient safety … expertise); 10 pain points grouped into Data / Regulation / Process / Control; FDA count explained (unique events, 5 categories, whole database, data of 3 Dec); RPN labelled "est." |
| 3 | Pillars + comparison table | Side-by-side: where-used search (0/4) vs obligation compiler diagram F + R + v → Compile → UNMET / VALUE DRIFT / ORPHAN (4/4); pillars with all 8 stakeholders; 10 approaches with real status; "not against commercial products" |
| 4 | Small artwork, two screenshots | Artwork 40% larger, before/after on the same SKU with highlights; impact card 24/32 · 8 UDI-DI pairs · 4 IFU documents; governed-release card with refusals, signatures, change order, audit 10 vs 52 |
| 5 | C1 (a missed wish) | C2 six-step sequence: standard → wish → AI try 1 → exact refusal → repaired layout → result; agent strip; honest-numbers card (10/10 re-check, 3 misses, intent ≠ safety, 4 new + 16 replayed) |
| 6 | Layers | Layers renamed to the brief (versioned twin, approved terminology, unknown/conflict hold); planned items labelled; full-width trust boundary "AI proposes → rules verify → humans approve"; worked UNMET example (EU-MD-INDICATION, 24 EU labels) |
| 7 | Vertical trace + tiles | Three recorded safety scenarios A barcode · B PLM/ERP conflict · C regulation watch; horizontal 9-step trace; 7 control tiles (stale file, wrong role, signatures, 52-event chain, 3-way UDI, IFU/UDI-DI, symbols) |
| 8 | Bar chart + evidence table | A frozen benchmark with confusion matrix and precision / recall / specificity / F1 tiles; B outside people (23/32, 7/8 + 1, 0 false alarms on 4 clean, RA review); C regression (1,145 tests, 25/25 claims, outside test cases pending); same-author limit |
| 9 | Median bar + tiles | Per-tester chart (all 4 faster); per-label step table 0.48→0.12, 0.75→0.30, 0.38→0.18; quality tiles; scale chart; modelled cost; method statement (crossed design, 2 tasks, team key, not a regulatory validation) |
| 10 | Scope, ladder, roadmap | A readiness · B review → response · C gated roadmap; three differentiators; closing line "VariantSafe — Faster labeling. Traceable decisions. Safer releases." with links and QR |

Palette moved to the brief's navy #102B46, teal #007C83, green #27865A and background #F5F8FC. Amber stays #B7790F,
darker than the suggested #C49A42, so white text on amber pills keeps readable contrast. Titles 29 pt, subtitles 14 pt.

## 3. Evidence-to-claim map (numbers added or restated in this deck)

| Claim (slide) | File | Checked by |
|---|---|---|
| 262/262, 226/262, 352/352, 276/352, 4/4, 0/4, 191/192, 157/192, 54/54, 24/54 (1, 3, 8) | `artifacts/evaluation/20261122-ccbe61b-20261122-heldout` | verify_claims |
| TP 191 FN 1 TN 54 FP 0, F1 99.7% (8) | same | verify_claims |
| Recorded sentence, 24/32, 0 US, 8 UDI-DI pairs, 4 IFU documents (1, 2, 4) | `artifacts/e2e/20261210-000359/record.json` | builder EXTRA CHECKS + verify_claims |
| WORDING_MISSING, 409 STALE_ARTIFACT, 409 WRONG_STAGE, 10 revision events, 52-event chain (4, 7) | same | builder |
| Conflict 8 labels held, 0 after correction; watch 13 rules, 24 labels, 403/200 (7) | `artifacts/e2e/20261210-004931-conflict-watch/record.json` | verify_claims + builder |
| C2: 186.1 pt of 183.9 pt, met on try 2; 7/10, 2/2/4; 10 accepted, 0 fail re-check; misses C1, C3, C9; 4 LIVE + 16 RECORDED (5) | `artifacts/evaluation/20261210-001315-everyday-layouts-LIVE/result.json` | verify_claims + builder |
| 20/20, 10/10 plain-language (5) | see `scripts/verify_claims.py` | verify_claims |
| 23/32 readers; 7 + 1 / 8; 0 false alarms on 4 clean (8) | `docs/independent-test/results/20261209-081912/results.json` | verify_claims + builder |
| Testers 40/13, 54/18, 37/14, 34/15; medians, 26 → 1, SUS, steps per label (9) | `docs/timing-study-v2/RESULTS-REPORT.md` | verify_claims + builder |
| Scale 0.04 … 12.88 s, max 13.3 s, 143 MB (1, 9) | `artifacts/scale/20261209-161326` | verify_claims (max) |
| Cost low / base / high (9) | `artifacts/cost_model/` | verify_claims (base) |
| 1,550 FDA events (2) | `docs/reviews/2026-12-06-openfda-recheck.md` | manual re-run 6 Dec |
| 25 / 7 / 3 / 0 / 15; 10 active, 14 proposed (10) | `docs/reviews/2026-12-10-reconfirmation-packet.md`, `data/curated_rules/` | verify_claims (rules) |
| 1,145 tests (8) | full run 10 Dec (DECK_REPORT round 3) | test log |

## 4. Strict judging scorecard

Weights are the brief's optimisation targets, not official Tata Elxsi weights.

| Criterion (weight) | Before (round 3) | After | Reason for every mark withheld |
|---|---|---|---|
| Problem understanding (10) | 9.5 | **9.6** | One synthetic family; the FDA figure is a count of events, not a rate |
| Regulatory awareness (15) | 13.9 | **13.9** | 15 review findings open; 0 reviewer confirmations; rules provisional (AI-reviewed) |
| AI label design (15) | 12.75 | **13.1** | 7/10 wishes (target 8); wishes read by the developer first; 16 of 20 answers replayed; one label |
| AI and automation platform (15) | 13.9 | **14.1** | PLM/ERP/MES live links and cloud hosting planned only |
| End-to-end coverage (15) | 13.5 | **13.65** | No physical print or line test; 1 of 24 labels released in the recorded run; test accounts |
| Accuracy and validation (20) | 16.0 | **16.4** | Same-author key and fault injector; no outside-written test cases; 4 testers only |
| Traceability (10) | 9.5 | **9.6** | Tamper-evident ledger, not externally anchored; prototype signing keys |
| **Total** | **89.0** | **90.4 / 100** | |

(The earlier 90.0 used seven equal weights; under the brief's weights the round-3 deck scores 89.0.)

### Slide scores (presentation quality, out of 10)

| 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| 9.5 | 9.4 | 9.6 | 9.6 | 9.4 | 9.6 | 9.7 | 9.5 | 9.6 | 9.4 |

### Remaining presentation weaknesses

- About 2,800 words including footers and stage labels (brief target 1,300–1,600). Cutting further would remove scope
  labels and evidence paths that the brief also requires.
- Body text is 9.5–12 pt, not 18–22 pt; at the brief's size the required content does not fit on 10 slides.
- Slide 2 remains dense (lifecycle + matrix + pain points on one slide).

### Prototype limitations that presentation changes cannot fix

97 is not reachable on the current evidence. The missing points need outside input: an outside-written answer key for
a second family; reviewer decisions on the reconfirmation packet; physical print and camera photos; an AI layout set
written blind by outsiders (about 40 calls); a larger timing study; licensed ISO 15223-1 symbols.
