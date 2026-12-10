# Round 2 deck (PROJECT.md §10)

**Current deck (10 Dec):** [PowerPoint](VariantSafe_Final_Optimized.pptx) and [PDF](VariantSafe_Final_Optimized.pdf),
10 slides on the official template (`teliport-s4-template.pptx`, from the organiser's zip). Build: `uv run python
docs/deck/build_deck_optimized.py`, then export the PDF with PowerPoint. Earlier decks were removed; the notes below
record their history. Video: [video-script.md](video-script.md).

| # | Slide | Criterion | Evidence |
|---|---|---|---|
| 1 | Cover | | Template |
| 2 | Where the 18-step process fails | 1 | PROJECT.md §12, §16.3; scores are team judgements |
| 3 | The gap | 1 | `docs/reviews/2026-12-06-openfda-recheck.md`; held-out run `20261122-ccbe61b-20261122-heldout` |
| 4 | One sentence updates 24 labels | 5 | Screens 1, 3, 4: test copy of the clean start, 9 Dec, AI off (Agent Run, Live Scanner with a simulated photo, Review & Evidence of `rev-624e7fb934`); label 2: `artifacts/evaluation/20261208-hand-run-P2-D3/` |
| 5 | Five agents | 4 | `artifacts/evaluation/20261208-practice-run-P3-P4/` (AI layout there was a stand-in; the slide claims none) |
| 6 | AI designs the label | 3 | `20261208-120212-everyday-layouts-REPLAY`, `20261208-074046-everyday-LIVE`, `20261208-084903-everyday-changes-LIVE` |
| 7 | Platform, regulation watch, Change Forecast, AI rule proposals | 2, 4 | `20261208-timer-online-check-P4`; forecast screen of 9 Dec (test copy); AI runs of 22 Nov; performance_review.md §1; 1,001 tests (9 Dec) |
| 8 | Accuracy, time, cost | 6 | Held-out run; timing study of 1 Dec; cost is an assumed scenario |
| 9 | Traceability | 7 | `assets/trace_MR_CONDITIONS_STATEMENT.json`; "Why am I here?" screen of 9 Dec (test copy) |
| 10 | Ten approaches and roadmap | 5 | Requirement and ADR numbers in the notes (pictures FR-79, Live Scanner FR-78, Change Forecast FR-80); the roadmap is the team's plan |

**9 Dec update:** new screens of the redesigned app on slides 4 and 9 (Agent Run, Live Scanner, signature cards with fingerprints, "Why am I here?"), Change Forecast on slide 7, approaches 2, 4, 8 and 9 on slide 10 (photos, Change Forecast, Live Scanner: tried with simulated photos only), 1,001 tests. Screens taken on a test copy, so the demo data is unchanged; the old images stay in `assets/`. PPTX about 2.4 MB, PDF about 1.4 MB.

**Portal, read on 8 Dec:** 10 slides, PPT/PPTX/PDF under 5 MB; **3-minute MP4 video, at most 50 MB, with presenter and
solution**; file name `Leader's First Name_Team Name_Institute Name`; only the team leader uploads; 13 Dec, 11:59 PM IST.
**Open:** college and leader name, the video, the upload.

Everything below describes the earlier deck (`archive-20261206/`).

---

The current submission is [VariantSafe PowerPoint](VariantSafe_Final_Optimized.pptx) or [PDF](VariantSafe_Final_Optimized.pdf). The original LabelTwin files below document the earlier submission.

**6 Dec story fix (user: 'fix the deck', one name = VariantSafe):** slide 1 now states the change-to-release story and shows three measured headline figures read from the held-out run (`20261122-ccbe61b-20261122-heldout`): affected variants 262/262 vs where-used 226/262, new required elements 4/4 vs 0/4 (one event), seeded defects blocked 191/192 with 0/54 false alarms. The earlier slide 1 (9 Fr vs 7 Fr pouch, 13 pt, 3 of 3 scans, 0 selection sessions) is folded into the slide 4 panel as the look-alike check. Every on-slide "LabelTwin" now reads "VariantSafe" (slide 1 notes record the rename); slide 3 labels WR-83 as the second synthetic family; slide 4 is retitled "One Change, End to End". Not changed yet: slide 4 screen 1 still shows "LABELTWIN" inside the 22 Nov app capture (recapture pending), and the other review items (PostgreSQL count on slide 5, 10 vs 11 rules; both fixed later on 6 Dec, see below).

**6 Dec contradictions fixed (user: 'Yes, fix contradictions'):** slide 5 Rules box now reads "10 + 1 via review" (10 ACTIVE rules plus the EU manufacturer name/address rule finished through review from the slide 6 AI proposal; all 11 citations signed off by the project author; slide notes say so); slide 5 stack line now reads "PostgreSQL 16 tested: 674 passed, 6 Dec" (latest full PostgreSQL run in the progress log; the later 681-test SQLite run was not re-run on PostgreSQL, noted on the slide notes); slide 7 Limits now says the benchmark covers one synthetic family and that the WR-83 check on slide 3 is a separate, unfrozen exercise, and calls the open challenge "blinded outside". The slide 10 timing clash was fixed with the approach map. Only the stale slide 4 screenshot remains.

**6 Dec automation opportunity matrix (user: 'Yes, add the matrix'):** slide 2's two text blocks are replaced by a matrix of the 18 steps: rows = miss risk (the amber steps, team judgement [I]), columns = how VariantSafe handles the step (automated / assisted, a person decides / human sign-off / simulated or roadmap), using the PROJECT.md §16.3 allocation (11 / 3 / 2 / 1 / 1). The column says "assisted", not "AI-assisted": step 10 is helped by the rule-based release-risk order, not a model (slide notes say so). Kicker now names the case study's asks: process map · FMEA · automation opportunity matrix. FMEA table unchanged.

**6 Dec slide 9 reframe (user: 'Yes, reframe slide 9'):** title "What It Saves: Missed Labels First, Time Later" (kicker: measure & evaluate · error reduction · time · cost). It leads with an error-reduction card read from the held-out run (misses = n − x, same inputs): affected variants missed 36 → 0 (where-used B2), new required elements 4 → 0 (one event), seeded defects passed 35 → 1 (artwork diff B1), correct labels flagged 30 → 0 (B1), with the caveat that the baselines are automated stand-ins, not measured human error rates. The reviewer timing panel now says outright that both methods were 8/8 with no time saving on an 8-label task. The ₹0 / 2.5 s / 218 MB facts and the ASSUMED scenario table stay, smaller, on the right.

**6 Dec screen recapture (user: 'Yes, re-seed and recapture', then 'Rename, then capture', then 'Skip screen 4'):** dev DB re-seeded; 8 visible "LabelTwin" strings in the web app renamed to VariantSafe; Demo A run as the demo engineer (change `chg-20261206-60ad93d3`, ECO `eco-20261206-60ad93d3`, revision `rev-2d78a314c6`). New `assets/shot_impact.png` (cropped to the counts, new requirements and where-used rows; reads VARIANTSAFE), `assets/shot_validation.png` and `assets/shot_judge.png` (sandbox `rev-sbx-9e401cee83`). `assets/shot_review.png` (slide 4 screen 4) is still the 22 Nov capture with the old symbol: the RA/QA sign-off was skipped. Old images in the session scratchpad (`oldshots`). Slide 4 and 8 notes name the new IDs. **Screen 4 recaptured later on 6 Dec:** the user signed the pouch `rev-2d78a314c6` and its shelf carton `rev-b7ecfc6172` (drafted and verified by the demo engineer for ADR-037) as RA and QA and released them together (ledger #107, #108); `assets/shot_review.png` now shows the released pouch, artifact `sha256:f1bad156`, current symbols. Deck and PDF rebuilt.

**6 Dec approach map (user: 'Yes, approach map', chose 'Rework slide 10' to keep 10 slides):** slide 10 is now "Ten Approaches: 8 Built, 1 Simulated, 1 Roadmap", a table of the case study's approaches 1–10 with what VariantSafe does, the screen and a status (BUILT / SIMULATED / ROADMAP with a qualifier such as rule-based, on request, typed not voice, no AR). Row 3 reads 262/262 from the held-out run. Below it: which approaches call a live model (1, 6, 7, 10) and what stays simulated, then the pilot plan; step 2 now says the reviewer timing was run (n=2, no time saving seen) instead of "protocol ready". The former Built/Simulated/Roadmap column items that no longer fit on the slide are listed in its speaker notes, with the FR/ADR and run ID behind each row.

**6 Dec two-halves story (user: 'Both halves', 'Yes, re-run them', ADR-037 'Both (a) and (b)'):** slide 1 subtitle now says both halves: right content (closure) and right variant (identity; pouch and carton released together, checked on the line). Slide 2 FMEA has a new [I] row 'Pouch and carton disagree' (S8 O4 D7, RPN 224, control 'Joint release + scan'). Slide 3 is 'Two Ways a Variant Goes Wrong, Both Closed': an FDA evidence band read from `artifacts/evidence/openfda-recheck-20261206/summary.json` (re-run 6 Dec; record `docs/reviews/2026-12-06-openfda-recheck.md`) plus the research file's 50-case coding, labelled PRELIMINARY on the slide; then the closure half (4/4 vs 0/4 and stale 30/30 vs 0/30 read from run files) and the identity half. The WR-83 example moved to slide 3's notes and slide 7's limits line. Slide 4 strip now says pouch and carton release together and a pre-change pouch is held. Screen 4 (Released) is still the 22 Nov capture (item 3a needs the user's RA and QA sign-off).

- **Files:** `LabelTwin_Round2.pptx` (editable, 10 slides, ~680 KB) and `LabelTwin_Round2.pdf`
  (exported by PowerPoint, ~560 KB). Both are under the portal's reported 5 MB limit.
- **Updated 23 Nov (review fixes 1–7):** slides 2, 4, 5, 6, 7, 8, 9 and 10. Rebuild the label images
  first with `uv run python docs/deck/make_assets.py` (offline; current renderer), then the deck.
- **Rebuild:** `uv run python docs/deck/build_deck.py` (needs the dev-only `python-pptx`, installed
  with the user's approval on 22 Nov). Every benchmark number is read from
  `artifacts/evaluation/20261122-ccbe61b-20261122-heldout/` and the post-hoc run; the script stops if a
  run file is missing. Latency figures come from `context/performance_review.md` (probe runs).
- **Screens:** real captures of the local app on 22 Nov (synthetic family): change
  `chg-20261122-32636773`, revision `rev-59dd0f48bf` (verified → RA → QA → released) and sandbox
  `rev-sbx-f385b2ebf8` (CORRUPT_GTIN refused). Images in `assets/`.

The 2 December update compares the original [WR-83-L device-name miss](../reviews/2026-11-28-wr83-second-family-reviewer-variation.md) with the [reconstructed rename regression](../../tests/integration/test_printed_change_impact.py) on slide 3. Slide 4 separates the catheter screenshots from the [WR-83-S lot-tracking browser release](../reviews/2026-12-02-clean-checkout-verification.md).

## Slide-by-slide sources

| # | Slide | Evidence |
|---|---|---|
| 1 | Title | Run `20261122-ccbe61b-20261122-heldout` (benchmark.md §10) |
| 2 | 18-step process | PROJECT.md §12, §16.3; FMEA scores are **[I] team judgements**; step 17 now a SIMULATED demo (ADR-025), step 18 roadmap |
| 3 | Obligation closure vs baselines | benchmark.md §3 (B2 generous, D-001); Demo A = frozen key CE-01; **B3 line POST-HOC** from `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2` (benchmark.md §11) |
| 4 | One change, end to end | Screens 1, 3, 4: app captures of 22 Nov (predate ADR-022: old placeholder mark in thumbnails; recapture pending); tile 2: Demo A redline re-rendered offline (`make_assets.py`); lower panel: WR-83-S lot-tracking release on verified commit `1e04ae4` |
| 5 | Architecture, AI boundary | performance_review.md §1 (probe runs, named hardware) |
| 6 | AI lab | Live runs read from `artifacts/ai_runs/…-blinded_v1/scores.json` (pre-registered) and `…-POSTHOC/scores.json` (labelled post-hoc); BL-01 chain and redline from `artifacts/ai_runs/bl01-demo-20261122-192133/` (ADR-023); cases by the system's author (H-6) |
| 7 | Benchmark | `ci_summary.json` of the held-out run; D-003 post-hoc run shown separately; **POST-HOC (labelled on the slide):** B3 bars from `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2`, clustered 95% CIs (T1 computed from the pre-registered run's own files, T2 from `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2`) |
| 8 | Failure + trace | Sandbox refusal; trace of `MR_CONDITIONS_STATEMENT` (no missing links) |
| 9 | Cost per change | **Scenario model, every input ASSUMED — NOT MEASURED** (user decision): manual 120/360/900 min, assisted 60/120/240, ₹1,200/2,000/3,000 per hour, correction 15/30/60 min, upkeep 8/16/32 h/month. **Observed reviewer time** panel: read from the latest `artifacts/timing_study/*/results.json`; shows PENDING until the study is run |
| 10 | Built / simulated / roadmap | Status words per CLAUDE.md §6; H-1/H-7 closed by the project author; H-2…H-6 open and disclosed in the notes; outside clause review findings (M-13, 1 Dec) disclosed in the Roadmap column and notes; 6 Dec: Built column adds the advisory checks (FR-45 to FR-49) and AI helpers (FR-64 to FR-66), H-8 to H-12 named as provisional in the Roadmap column and notes, source re-check result of 6 Dec in the notes |

## §10.1 final submission checks

| Check | Status |
|---|---|
| Exactly the slide count of the live portal; all 7 criteria represented | 10 slides; 7 criteria labelled. **Portal count to confirm by the user** |
| Every metric has run ID, n, split, hardware, date | Yes (slide 7 + notes; latency: probe runs, hardware named) |
| Every item labelled PUBLIC / SYNTHETIC / SIMULATED / BUILT / ROADMAP | Yes (slide footer labels) |
| No "compliant", "FDA approved", "100% accurate", "Part 11 certified" | Yes (automated text scan, 22 Nov) |
| Slide 3 baseline vs compiler without a strawman | Yes (generous B2; contracts fixed before results) |
| Slide 7 shows at least one miss | Yes (D-003) |
| Video and artifact links open signed out; deck meaningful without links | **Pending**: video not recorded yet (user: at the end); no hosted link (ADR-010) |
| Readable text, tested fonts, filename/format/size checked on portal | Fonts Cambria/Calibri (ship with Office); PowerPoint render checked. **Filename to match the portal: user** |
| Team leader uploads and reopens before 12 Dec | **User** |

**Before upload:** replace `[TEAM NAME]` and `[MEMBERS]` on slide 1, add the video link on slide 10,
recapture screens 1, 3, 4 (slide 4) and the judge screen (slide 8) after a demo re-seed so the
thumbnails show the current symbols, and rebuild once the timing study and the independent
challenge have results (slide 9 panel; slide 7 limits line). Open human reviews (H-2…H-6) are
disclosed on slides 6, 7 and 10 rather than cleared.
