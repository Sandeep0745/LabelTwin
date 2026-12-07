# Tester packs: coordinator checklist (for the project owner)

Four outside testers close the deductions that code cannot: independent rule review, an
independent answer key, independent AI test cases, and real study data. **Order matters**: anyone
who sees LabelTwin or its outputs before writing their part is no longer independent.

| Tester | Pack | Job | Time |
|---|---|---|---|
| A (closest to RA/QA/labelling) | [A-rule-reviewer.md](A-rule-reviewer.md) | Review 15 rules, sign off H-13, assess the 23.2(h) correction | 1.5–2 h |
| B (careful, detail-minded) | [B-answer-key.md](B-answer-key.md) | Write answer key v2 (22 events) | 2–3 h |
| C (reads regulations well) | [C-ai-cases.md](C-ai-cases.md) + [C-source-texts.md](C-source-texts.md) | Write 10 blinded AI cases | 1.5–2 h |
| D (never used LabelTwin) | [D-study-participant.md](D-study-participant.md) | Timing study, then usability | 1 h |

## Day 1: independent writing (A, B, C in parallel; D does nothing yet)

- [ ] Give each tester **only their own pack**. Nobody gets the app, a demo, or the deck yet.
- [ ] B and C work on a copy of the repo folder (or the zip) without running the app.
- [ ] Collect: A's form + signed line; B's `change_events_v2.yaml` + signed line; C's
      `blinded_v2.yaml` + signed line.
- [ ] **Before anyone runs anything**, put B's and C's files in the repo and commit them (ask
      Claude to freeze them first: `scripts/freeze_blinded_cases.py blinded_v2.yaml`, and record
      the v2 key's hash). The commit date is the pre-registration.

## Day 2: studies (you facilitate; you may be on the team, state it)

- [ ] **Timing study first**, reviewers C (R1) and D (R2): `docs/timing-study/PROTOCOL.md`,
      `facilitator-script.md`; record on `data/timing_study/timing_sheet.csv`. Not B: B saw the
      answers while writing the key.
- [ ] **Usability second**, participants A, B, D (+ C if time): `docs/usability-study/PROTOCOL.md`,
      `facilitator-guide.md`, `task-cards.md`; fill the CSVs in `data/usability_study/`. Mark C and
      D `prior_exposure: timing_study`.
- [ ] Before each session: `python scripts/dev.py seed`, start the app, browser signed out.
- [ ] Read the consent line at the start; record codes and roles only, never names.
- [ ] Record each participant's prior exposure: A `rule_review`, B `answer_key_author`, C and D
      `timing_study`. Report them separately; nobody in this group is a naive first-time user.
- [ ] The studies need the full project (app, `docs/timing-study/`, `docs/usability-study/`,
      `data/timing_study/`, `data/usability_study/`): run them from the project zip, not the packs.

## Then hand everything back to Claude, which will

1. Score the held-out benchmark once against key v2 and publish every disagreement.
2. Run the live AI test once on `blinded_v2.yaml` (needs your Gemini key; Claude asks first).
3. Record A's review: ✗ answers are listed as given; corrections become new rule versions; H-13
   closes only for the rules A signed off.
4. Analyse both studies, then update benchmark.md, the backlog, the CHANGELOG and the deck numbers.
5. Push (with your OK) so CI runs.

## Do not

- Do not fix a tester's answers, or help them while they work.
- Do not rerun a test to get a better number; a bad result reported honestly scores better than a
  good one that cannot be trusted.
- Do not describe a student peer review as a regulatory review.
