# Usability study: AI rehearsal (SIMULATED, grounded in a live run)

> **SIMULATED. Not human evidence.** On 6 Dec 2026 an AI (Claude) ran the real app (fresh
> `dev.py seed`, API + web app, built-in browser) through T1–T6 as written in `task-cards.md`,
> signing in with the local demo accounts. **Every screen, message, button and count quoted below
> was observed in that run.** P1–P5 are invented personas: their times, SEQ, SUS and quotes are AI
> estimates of how first-time users would react to those observed screens. Do not copy anything
> here into `EVIDENCE-SUMMARY.md`, the deck, or any claim that users were tested.
> Data: `data/usability_study/rehearsal-SIM-20261206/` (passes `usability_study.py check --data`).

## 1. What was run (observed)

| Task | What the live app did |
|---|---|
| T1 | Signed out, Simulate → `AUTH_REQUIRED: sign in first`; sign-in box has `engineer` preselected. SKU `CVC-7020-20-3L`, fact `sterilization_method`, typed `radiation` → raw `CHANGE_INVALID` Pydantic error listing `['EO', 'RADIATION', 'STEAM']`. `RADIATION` → **6 of 32 variants affected, 26 unaffected**, where-used missed 0. |
| T2 | "Why? (rules and citations)" → `STERILE_INDICATION ← EU-STERILE-INDICATION@1.0 · Regulation (EU) 2017/745 Annex I, Chapter III, Section 23.2(l) · facts: sterile, sterilization_method`. |
| T3 | Commit → "Committed · eco-…"; "Draft labels for affected variants" appears in the same place → 6 drafts. **Each is `NEEDS_CORRECTION`: "Layout blocked: no approved phrase/symbol for STERILE_INDICATION = 'RADIATION'".** Correct fail-closed behaviour (no unapproved wording printed), but the task can't continue. A second change then gets `CHANGE_IN_FLIGHT`. After a reseed, T3–T6 were run on `mri_safety` → `MR Conditional` for the same SKU: 2 of 32 affected (US unit + shelf); the where-used panel says in red it "Cannot name new requirements that exist on no label"; 2 drafts; redline boxes the added MR Conditional symbol and statement, legend "added / changed", removed items listed. |
| T4 | Bold "Verify →" link beside the redline → Validation: "SELECTED CHECKS PASSED", barcode decoded from pixels, state → PENDING_RA. Review & Evidence shows **before any signing**: "Release gate: blocked (3)" with each missing condition, and "Released together with … shelf:US-en … not ready: verify and sign it before releasing". RA signed both (→ PENDING_QA), QA signed both (→ APPROVED), "Release (gate-checked)" → "Released together with rev-…; every affected variant is now released (ECO closed)." Counted: 2 verifies, 3 user switches, 4 signatures, 1 release. |
| T5 | Judge mode, `CORRUPT_GTIN` → "RELEASE REFUSED · verdict BLOCKED", "UDI_INVALID: barcode data is not valid GS1 … invalid check digit". `REMOVE_PHRASE` + `RX_STATEMENT` → "TEXT_MISSING_OR_ALTERED (RX_STATEMENT)". Gate reasons start with `SANDBOX_REVISION`. |
| T6 | SIGNATURES lists role, reviewer, time, reason and artifact hash; "Verify chain" → "Chain intact (149 events)" plus the tamper-evident-only limitation. |

**Every task, T1–T6, can be completed in the live app.**

## 2. Personas (SIMULATED)

| Participant | Role | Experience | Prior exposure |
|---|---|---|---|
| P1 | pharmacy student | none | none |
| P2 | QA engineer (medical devices) | professional | none |
| P3 | software developer outside the team | none | none |
| P4 | regulatory affairs MSc student | some | none |
| P5 | mechanical engineering student | none | none |

## 3. Task results (SIMULATED estimates on observed screens)

| Task | Unaided success | Assisted | Wrong / abandoned / timed out | Median time | Median SEQ |
|---|---|---|---|---|---|
| T1 find affected labels | 4 of 5 | 1 of 5 | 0 | 200 s | 5 |
| T2 explain why | 5 of 5 | 0 | 0 | 100 s | 5 |
| T3 draft and compare | 5 of 5 | 0 | 0 | 150 s | 5 |
| T4 approve and release | 4 of 5 | 0 | 1 of 5 (timed out) | 320 s | 4 |
| T5 defect blocked | 5 of 5 | 0 | 0 | 110 s | 5 |
| T6 audit record | 4 of 4 | 0 | 0 | 115 s | 5.5 |

P5 ran out of session time before T6. SUS (SIMULATED): P1 72.5 · P2 80 · P3 80 · P4 75 · P5 52.5 · median 75.

## 4. What worked (observed screens; persona reasons SIMULATED)

- **Impact in one screen:** "6 of 32 affected / 26 unaffected", grouped by market and pack level (O008).
- **Beats where-used where it matters:** for MR Conditional the baseline itself says it "Cannot name new requirements that exist on no label" (O007).
- **Explainability:** rule + EU MDR clause + facts under "Why?" (O009, O010).
- **Guided flow:** draft button appears after commit; one click drafts every pack level (O015); "Verify →" link (O019); the gate lists every missing condition and the release set up front (O018).
- **Redline** with legend (O014); **e-signature** with password and reason per signature (O023).
- **Judge mode** refuses with a plain reason (O024); **audit**: signatures plus "Chain intact" with an honest limitation (O027, O028).

## 5. Problems seen in the live run (SIMULATED severity), most severe first

| ID | Finding (observed) | Severity | Personas | Evidence | Suggested fix |
|---|---|---|---|---|---|
| F3 | T4 is long: 2 verifies, 3 user switches, 4 signatures, 1 release | 4 | 2 of 5 | O020 O021 O022 | Demo role switcher; review the 6-min T4 cap |
| F1 | Wrong-case value (`radiation`) → raw Pydantic error with a docs URL | 3 | 3 of 5 | O002–O005 | Dropdown for facts with allowed values |
| F2 | Required signature **reason** box measured 18 px wide at a 1024 px window | 2 | 2 of 5 | O016 O017 | Put the reason on its own line |
| F4 | "Run Demo A" is the most prominent button in the change form | 2 | 1 of 5 | O006 | Move demo shortcuts to a separate row |
| F5 | Judge mode lists `SANDBOX_REVISION` first; the original's green verdict sits just below | 1 | 1 of 5 | O025 | Fault reasons first; label the green badge |
| F6 | Internal codes (ECO, VALUE_DRIFT, CORRUPT_GTIN) shown unexplained | 1 | 2 of 5 | O011–O013 O026 | Plain-language tooltips |

All OPEN; small UI fixes. None is a wrong result from the product.

## 6. Study materials issue (fix before real sessions)

**M1. T1's radiation scenario can't be carried into T3–T6 with the seeded data.** The product
correctly refuses to draft because no approved phrase exists for `STERILE_INDICATION = RADIATION`,
and the committed change then blocks other changes (`CHANGE_IN_FLIGHT`). Options: (a) rewrite
the T1 card to the MR Unsafe → MR Conditional change, which the live run took all the way to
release; (b) keep radiation for T1–T2 and give a scripted switch to the MR change for T3; (c) seed
an approved radiation phrase. Any change goes in PROTOCOL "Deviations" before the first real session.

**Resolved 6 Dec 2026 with option (a):** the T1 card and facilitator guide now use MR Unsafe → MR
Conditional; recorded in PROTOCOL "Deviations". H1 can't be tested as written and will be reported
as not tested.

## 7. Hypotheses vs the live run

| # | Prediction | What the live run showed |
|---|---|---|
| H1 | Users won't know what to type for "radiation" | **Partly**: the error lists the allowed values, but as raw developer text (F1) |
| H2 | Unsure which panel to trust | **Unlikely**: for radiation both panels agree (missed 0); for MR the baseline states its own limit in red |
| H3 | ECO / commit-then-draft order causes hesitation | **Mostly contradicted**: the draft button appears after commit; only the acronym may puzzle (F6) |
| H4 | RA/QA switching is the slowest T4 step | **Plausible**: switching plus 4 signatures makes T4 the longest task (F3) |
| H5 | Validation first → "No drafts yet" | **Not observed**: by then drafts exist, and "Verify →" leads there |
| H6 | "Show redline" understood without help | **Supported**: green boxes plus legend |
| H7 | Users can name the refusal reason | **Supported**: plain reason directly under "RELEASE REFUSED" |
| H8 | Evidence pack / Verify chain don't answer the auditor | **Mostly contradicted**: SIGNATURES answers "who", "Chain intact" answers "unaltered" |

## 8. Limitations

One AI walkthrough, not people. Personas can't reproduce real confusion or domain knowledge;
times, ratings and quotes are estimates. Run at a 1024 × 768 window. The radiation path was
switched to the MR path at T3 (M1). The demo database was backed up before the run and restored
afterwards.
