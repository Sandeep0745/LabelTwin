# Usability study: protocol

**Question:** can people who have never seen LabelTwin take a label change from "what is affected?"
to a released, traceable revision, where do they get stuck, and why?

This is a small formative usability test (3–5 participants, about 30 minutes each), not a
statistical trial. It complements the reviewer timing study (`docs/timing-study/`), which measures
time and accuracy; this study records **what people do, where they hesitate, and what they say**.
Written before any session. Changes after the first real session go in "Deviations".

## 1. Design at a glance

| Item | Plan |
|---|---|
| Participants | 3 minimum, 5 if possible. Not on the team, have not used LabelTwin. Codes P1…P5. |
| Session length | 30 min: 3 intro · 20 tasks · 2 questionnaire · 5 interview |
| Method | Think-aloud, one participant at a time, facilitator does not help on content |
| Tasks | T1–T5 (`task-cards.md`), T6 optional if time remains |
| Measures | Outcome per task, time on task, Single Ease Question (SEQ, 1–7) per task, SUS at the end, coded observations, interview answers |
| Pilot | 1 session with a teammate first (`provenance: PILOT`); used only to fix the materials, never reported as a result |
| Data | `data/usability_study/` (CSV sheets, column rules in `schema.json`) |

**Order with the timing study.** Do not run a usability session with a timing-study reviewer
*before* their timing sessions: it would train them on the app. Afterwards is fine, but record
`prior_exposure: timing_study` and report those participants separately.

## 2. Participants

- Ideal: people near the target users (QA, regulatory, labelling, manufacturing). Realistic
  substitutes: engineering or pharmacy students, developers outside the team. State who they were.
- Record only: role, labelling/regulatory experience (`none` / `some` / `professional`), prior
  exposure to LabelTwin. **No names** in any file in the repository.
- Consent (verbal, recorded on the sheet): "Your actions, ratings and comments, without your name,
  may appear in our hackathon report. You can stop at any time."

## 3. Setup (per session)

1. `uv run python scripts/dev.py seed` (fresh demo data), start the API and web app.
2. Browser at the app's home page, **signed out**, window maximised.
3. Facilitator has: `facilitator-guide.md`, a stopwatch, the observation sheet (printed or the CSV).
4. Participant has: the task cards (one at a time) and a credentials card with the demo user
   names and password from the local `demo-users.txt` (never copy the password into the repo).
5. Optional: screen recording, only with the participant's consent; store it outside the repo.

## 4. Tasks (summary; participant wording is in `task-cards.md`)

| Task | Goal (facilitator only) | Views involved | Time cap |
|---|---|---|---|
| T1 | Enter a fact change for one SKU and say which labels are affected | Impact Workspace | 5 min |
| T2 | Explain why one affected label must change, using the app | Impact Workspace / Review & Evidence trace | 3 min |
| T3 | Produce a draft for an affected label and point out what changed | Impact → Label Studio (redline) | 4 min |
| T4 | Get the revision approved and released (two separate approvals) | Validation, Review & Evidence, role switch | 6 min |
| T5 | In the sandbox, introduce a defect and find out whether the system lets it through, and why | Validation & Judge Mode | 3 min |
| T6 (optional) | Find the record proving who approved the release, and check it is intact | Review & Evidence (evidence pack, Verify chain) | 3 min |

**Task success is about the interface, not the compiler.** A task succeeds when the participant
reaches the right screen and correctly reports *what the app shows*. Whether the app's answer is
correct is measured by the benchmark and timing study, not here, so this study never uses compiler
output as an answer key for anything.

The AI Obligation Lab is excluded (P1 research demo, off by default).

## 5. What is recorded

| Sheet | One row per | Key fields |
|---|---|---|
| `participants.csv` | participant | role, experience, prior exposure, consent, provenance |
| `task_results.csv` | participant × task | outcome, seconds, assists, SEQ, error count |
| `observations.csv` | thing observed | task, screen/control, type, severity, evidence (quote or action), quote kind |
| `questionnaire.csv` | participant | SUS items 1–10, computed SUS, three open answers |

Outcome codes (exactly one per task):

| Code | Meaning |
|---|---|
| `SUCCESS` | Finished without help and reported what the screen shows |
| `SUCCESS_ASSISTED` | Finished after at least one assist (any assist, however small) |
| `WRONG_RESULT` | Said they were done, but what they reported differs from the screen |
| `ABANDONED` | Gave up |
| `TIMED_OUT` | Hit the cap |
| `NOT_ATTEMPTED` | Skipped (time ran out, earlier task blocked it); give the reason |

Observation types (one per row; several rows per task are normal):

| Type | Record when |
|---|---|
| `LABEL_UNCLEAR` | Participant misreads or asks about a word, button or heading |
| `EXPECTATION_MISMATCH` | Participant expected an action to do something else ("I thought this would…") |
| `NAVIGATION_LOST` | Participant cannot find where to go next, or goes to the wrong view |
| `HESITATION` | No productive action for 15 s or more (note what was on screen) |
| `ERROR_RECOVERED` | Wrong action, noticed and fixed by the participant |
| `ERROR_UNRECOVERED` | Wrong action not noticed, or needed help to fix |
| `ASSIST_GIVEN` | Facilitator gave any help beyond the scripted answers; quote what was said |
| `STEP_SKIPPED` | Participant left out a step or found a quicker way than expected |
| `MISSING_FEATURE` | Participant looked for or asked for something the app does not have |
| `POSITIVE_SPECIFIC` | Participant liked something **and said why** (no reason given → not recorded as positive) |
| `BUG` | The app misbehaved (error message, wrong display, crash); note the steps |

Severity (for problems): `1` cosmetic · `2` slowed the participant · `3` needed help or caused an
error · `4` blocked the task or produced a wrong result. Positive and neutral rows use `0`.

## 6. Evidence rules (what makes this credible)

1. **Observe, don't interpret, in the evidence field.** Write the action or words
   ("clicked Simulate twice, then said 'did it do anything?'"), not the conclusion ("confusing UI").
   Interpretation goes in the `interpretation` column.
2. **Quotes are verbatim or marked.** `quote_kind = verbatim` only if written down during the
   session or taken from the recording; otherwise `paraphrase`.
3. **Every participant, every task, every row stays.** No session or observation is dropped for
   being unflattering. A session that went wrong (crash, interruption) is reported with the reason.
4. **Frequencies, not adjectives.** Report "3 of 5 participants" rather than "most users".
   With n ≤ 5 no percentages, no averages of SEQ beyond the median, no significance claims.
5. **Facilitator neutrality.** Use only the scripted prompts in `facilitator-guide.md`. Any other
   help is an assist and is logged.
6. **Typed up within 24 hours**, from notes and (if any) the recording, without "tidying" wording.
7. **Provenance is data, not decoration.** Every row carries `provenance`:
   `GENUINE` (a real session with a real participant), `PILOT` (dry run, excluded from results),
   `SIMULATED` (invented to test the sheets or the summary). SIMULATED rows are **never** stored in
   `data/usability_study/`; they go under `artifacts/rehearsals/` like the timing-study rehearsal,
   and nothing that feeds the deck or the evidence summary reads that folder. The app itself and the
   report layout carry no provenance banners; the label lives in the data.
8. **Changes made because of findings** are listed separately with the commit, and are never
   presented as having been re-tested unless they were.

## 7. Analysis (about 30 minutes after the last session)

1. Check sheets: `uv run python scripts/usability_study.py status` (what is still empty) and
   `... check` (every rule in `schema.json` plus cross-sheet rules: assists vs outcome, SUS sum,
   finding counts and severity vs their observations, no SIMULATED rows). Fix the sheets by hand
   from the notes; the tool never repairs them.
2. SUS per participant: odd items (score − 1), even items (5 − score), sum × 2.5. Report each
   participant's score and the median. SUS from 3–5 people is indicative only.
   `uv run python scripts/usability_study.py score` computes this and the task table into
   `artifacts/usability_study/<run>/results.md` and `results.json` (GENUINE rows only).
3. Group observations into findings: same screen + same underlying cause = one finding. Record
   which participants and which observation IDs support it.
4. Rank findings by highest severity, then by how many participants hit it.
5. Compare with the pre-registered hypotheses in `EVIDENCE-SUMMARY.md` §7: confirmed / not
   observed / contradicted. Contradicted predictions are reported, not removed.
6. Fill `EVIDENCE-SUMMARY.md`. Everything not supported by a GENUINE row stays marked PENDING.

## 8. Known limitations (state them with the results)

Small n; participants are probably not working regulatory professionals; the facilitator is on the
team; one synthetic device family with fictional data; think-aloud slows people down, so times are
not comparable with the timing study; first-use only (no learning curve measured); the demo
accounts share one password, which real deployments would not.

## Deviations

| Date | What changed and why |
|---|---|
| 2026-12-06 | **T1 scenario changed** from "radiation instead of ethylene oxide" to "MR Unsafe → MR Conditional" for CVC-7020-20-3L (task card and facilitator guide). Why: the AI rehearsal (`REHEARSAL-SIM-20261206.md` §6 M1) showed the radiation drafts are correctly blocked (no approved phrase for `STERILE_INDICATION = RADIATION`), so T3–T6 could not be completed; the MR change was run through to release. Made before any real session. Effects: hypothesis H1 (typing "radiation") can no longer be tested as written and will be reported as *not tested*, not changed; the Impact form already defaults to `mri_safety` = `MR Conditional`, so T1 mainly tests choosing the SKU (watch for the all-SKU "Run Demo A" button). |
