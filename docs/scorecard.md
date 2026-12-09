# Fixed scorecard (locked 8 Dec 2026)

Why this file exists: the project was scored several times from scratch, each time with a different
yardstick, so scores moved even where the project had not changed. From now on the score is
**baseline + points for checks that pass**. Nobody re-judges from zero.

This is a self-estimate. The case study gives no weights and the judges may score differently.

## Rules

1. The baseline below is locked. A criterion goes down only if something that worked is now broken,
   and the broken thing must be named.
2. A check is PASS or NOT YET. Its points are fixed here before the work starts. No part points.
3. A new weakness found later goes under "Found later" at the bottom. It does not lower the score.
4. Test sentences and wishes are written and saved before the feature is tested on them, and are not
   edited afterwards. Misses are reported.
5. A re-score only runs the checks and fills in the Status and Evidence columns.

## Baseline

| # | Criterion | Baseline | Target |
|---|---|---|---|
| 1 | Understanding of labeling problem | 9 | 9 |
| 2 | Regulatory/compliance awareness | 7 | 7 |
| 3 | Innovation in label design using AI | 6 | 8.5 |
| 4 | AI/automation platform | 7 | 8.5 |
| 5 | End-to-end process coverage | 8 | 8 |
| 6 | Accuracy and validation approach | 8 | 8 |
| 7 | Traceability and auditability | 9.5 | 9.5 |
| | **Total** | **54.5 / 70 = 78%** | **58.5 / 70 = 84%** |

**Now (10 Dec; by this sheet's rules): 57.5 / 70 = 82%.** Unchanged since 8 Dec, because the one open check (D2)
has not passed yet and the rules let only pre-registered checks add points.

**Correction (10 Dec):** for a few hours this line read "about 89 / 100". That was an informal estimate of how a
generous judge might score the project, made with the AI assistant; it was not produced by this sheet and is
withdrawn here. An outside strict review put the project at 75; the same review called 85-89 defensible only on a
generous reading. The team's own figure is the one this sheet computes.

**D2 re-run (10 Dec, prompt label-layout-4):** 7 of the 10 wishes answered by live gemini-2.5-flash before the
approved call budget ran out: 5 followed (C2, C4, C5, C6, C7), 2 not (C1, C3); C8, C9, C10 not yet answered. D2 needs
8 of 10, so it can pass only if all three remaining wishes are followed
(`artifacts/evaluation/20261209-221819-everyday-layouts-REPLAY`).

Criteria 1, 4, 5, 6 and 7 keep their earlier scores, because nothing in them got worse. Criteria 2
and 3 rose by 0.5 each for the EU label and layout work of 7-8 Dec.

## Criterion 3: innovation in label design using AI (6 -> 8.5)

| ID | Check (all of it must be true) | Points | Status | Evidence |
|---|---|---|---|---|
| D1 | A plain sentence that describes a product change ("The catheter is now MR Conditional, update the US labels") gives a proposed change with before/after values. After a person confirms, every affected label is drafted. On 10 saved sentences: at least 8 correct, and 0 changes committed without a person | +1.0 | **PASS** (8 Dec) | The feature did not exist before. AI off: **10/10** (`artifacts/evaluation/20261208-084018-everyday-changes-AI_OFF`). Live `gemini-2.5-flash`: **10/10** (`20261208-084903-everyday-changes-LIVE`). 0 wrong without a warning in both. Nothing committed without a person, and every affected label drafted after the confirmation: `tests/integration/test_change_prompts_api.py`. Set: part B of `data/ai_corpus/everyday_v1.txt`, by an outside student; the developer had read it before coding |
| D2 | AI design loop: the AI proposes a layout, gets the fixed checks' refusal reasons back, and tries again (at most 3 rounds). On 10 saved wishes: at least 8 followed, every accepted layout passes the safety checks, and the result is shown beside the non-AI search | +1.0 | NOT YET | Built and measured 8 Dec: **7 of 10** with live `gemini-2.5-flash` (needs 8). Missed: C3 and C9 (wrong height on the label) and C6 (one word larger, not possible in this app). Standard layout 4/10, fixed search 2/10. 2/10 after the first try, 7/10 after the loop. All 10 accepted AI layouts pass the checks (`artifacts/evaluation/20261208-120212-everyday-layouts-REPLAY`, saved live answers). The prompt was improved once after seeing answers to some of these wishes, so this is not a blind test |
| D3 | Sterilisation changed to RADIATION works end to end: AI drafts the missing phrase, an RA approves it, and the EU label is drafted with the right symbol and verified | +0.5 | **PASS** (8 Dec) | Before (8 Dec): the draft stopped with "no approved phrase/symbol for STERILE_INDICATION = 'RADIATION'". Now, in the app: Gemini's saved EN/DE/FR wording was adopted as engineer (clicks by Claude) and approved as RA by the project author (demo account; not a regulatory professional or translator). 24 EU labels were drafted. `CVC-7020-20-3L:unit:EU-de` shows STERILE R and verified with 0 blocking findings; its 4 review findings are the four EU rules that are added by a separate change (H-13). Screenshots in `artifacts/evaluation/20261208-hand-run-P2-D3/`; all 24 labels are verified in `tests/integration/test_change_prompts_api.py` |

## Criterion 4: AI/automation platform (7 -> 8.5)

| ID | Check (all of it must be true) | Points | Status | Evidence |
|---|---|---|---|---|
| P1 | Everyday requests pick the right label. On 20 saved sentences: at least 18 correct with live AI, at least 15 with AI off, and 0 cases where a wrong label is chosen without a warning | +0.5 | **PASS** (8 Dec) | AI off: 4/20 before, **20/20** after, 0 wrong without a warning (`artifacts/evaluation/20261208-070840-everyday-AI_OFF` and `20261208-071505-everyday-AI_OFF`). Live `gemini-2.5-flash`: **20/20**, 0 wrong without a warning (`20261208-074046-everyday-LIVE`). Set: `data/ai_corpus/everyday_v1.txt`, by an outside student; the developer had read it before coding |
| P2 | Live Gemini is on for the demo, every answer shows LIVE or RECORDED, and the demo path still works with the internet switched off | +0.25 | **PASS** (8 Dec) | Run from this folder, 8 Dec, screenshots in `artifacts/evaluation/20261208-hand-run-P2-D3/`: the shelf life sentence shows LIVE (`gemini-2.5-flash`); with no internet the radiation sentence shows RECORDED and the 24 affected labels are listed (done by the project author). The wording, approval, drafting and verification steps then ran with live AI off and saved answers only, but with the internet on |
| P3 | One "agent run" screen: one request goes through impact, writer, designer, checker and audit steps, each showing its input, output and result. It stops for RA and QA; no agent can sign or release | +0.5 | **PASS** (8 Dec) | The Agent Run screen (FR-76, ADR-045). One request through every step, the stops for people, and no signing or release: `tests/integration/test_agent_runs_api.py`. Screenshots of a practice run by Claude: `artifacts/evaluation/20261208-practice-run-P3-P4/`. On them the designer's AI layouts come from a stand-in written for the screen test; real Gemini layouts were measured separately (D2). The program fixes the order of the steps; the AI does not plan them |
| P4 | Regulation watch: official sources are checked on a schedule without a click, and a changed clause raises an alert naming the rules and labels it affects | +0.25 | **PASS** (8 Dec) | FR-77, ADR-046. In the project author's app the timer made its first online check by itself, without a click: the eCFR and the EU Publications Office both answered (`artifacts/evaluation/20261208-timer-online-check-P4/`). It raised two alerts naming clauses, rules and labels: one for real EU text (Annex I 23.2, 24 labels; a version already saved on 6 Dec), one for SIMULATED demo text. Repeat timing and a newly changed text: `tests/integration/test_source_watch_api.py` (fake network). It runs only while the app is open; 21 CFR 801.18 and the FDA MR guidance have no online check |

## Found later (does not change the score)

- Fixed 8 Dec: slides 4 and 6 showed old placeholder symbols. The new deck uses current labels; only the
  signature screenshot on slide 4 (6 Dec) still has the MRI placeholder, and its notes say so.
- Fixed 8 Dec: the README's two test counts disagreed; both now say 933.
- Fixed 8 Dec: the Impact Workspace said "Human review: not required" for the radiation change, although
  an RA must approve the wording and the labels.

## Checks registered on 10 Dec 2026 (points fixed now, before the work)

These come from the outside regulatory review and the outside strict judging of 9-10 Dec. Each is PASS or NOT YET,
as above. They can add at most 2.0 points (to 59.5 / 70 = 85%) on top of D2.

| ID | Check (all of it must be true) | Criterion | Points | Status |
|---|---|---|---|---|
| V1 | An outside person who did not build the rules, did not review the code and did not run the app first writes the expected impact of at least 10 change events by hand; the frozen key and that person agree on at least 90% of affected labels, and every disagreement is published | 6 | +1.0 | NOT YET (the second-family challenge's preparer had reviewed the project before, so it does not qualify) |
| V2 | The outside RA reviewer reads `docs/reviews/2026-12-10-raghav-sharma-ra-review-response.md` and confirms or corrects each change in writing, with a date | 2 | +0.5 | NOT YET |
| V3 | Timing Study v2 evidence completed: facilitator named with role, and the original session sheets (paper or typed originals) added | 6 | +0.5 | NOT YET |
