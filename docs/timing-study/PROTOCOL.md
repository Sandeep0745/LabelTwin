# Reviewer timing study: protocol (review fix 6)

**Question:** for a label change, how long does a reviewer take to produce the affected-label list
and a release decision, by hand and with LabelTwin, and does the faster way keep the answer right?
This is a small, transparent observation (2 reviewers, 4 sessions), not a statistical trial.
Written before any session; changes after the first session must be logged in "Deviations".

## Design: 2 × 2 crossover

| Reviewer | Session 1 | Session 2 |
|---|---|---|
| R1 | Task A, **by hand** | Task B, **with LabelTwin** |
| R2 | Task A, **with LabelTwin** | Task B, **by hand** |

Each task is done once per method; each reviewer uses each method once; the method order is
reversed for R2. **Task A** = ECO-2026-041 (the family stops being a prescription device).
**Task B** = ECO-2026-042 (the manufacturer's address changes). Both change one fact for every SKU,
both affect the same number of labels with one element each, and in both the EU labels are not
affected, so the tasks are comparable in size and in their trap (over-flagging EU labels).

## People

- **Reviewers (2):** not on the project team, have not used LabelTwin, similar background (for
  example two engineering students, or two people with labelling experience). Record role and
  labelling experience on the timing sheet. They are named R1/R2 in anything published.
- **Facilitator:** runs the sessions with `facilitator-script.md`, keeps time, does not coach. The
  facilitator may be on the team (state it in the results).
- **Consent:** each reviewer agrees verbally that their times and answers (not their names) may
  be published in the project report.

## Materials (identical for both methods)

Given as files or printouts; reviewers do NOT get the repository (it contains the answer key):

1. The change notice for the task (`task-A-change-notice.md` or `task-B-change-notice.md`).
2. `materials/label_register.csv`: every one of the 32 labels and what it prints today.
3. `materials/product_facts.csv`: each SKU's product facts.
4. `docs/citation-review.md` (each rule next to its official clause) and
   `data/independent_challenge/GLOSSARY.md` (rule/element table).
5. `submission-form.md`: where the answer is written.

The LabelTwin session additionally has the app open (fresh demo data: `python scripts/dev.py seed`
before each LabelTwin session, signed in as the engineer, Impact view). The reviewer must still fill
in the same submission form; copying from the app is allowed.

## Orientation (untimed, the same for both reviewers)

Before session 1, 10 minutes per method on the training example **Demo A** (whole family becomes
MR Conditional): the facilitator shows where facts, labels and rules are in the materials, and how
to enter a fact change in the app's Impact view and read the result. Demo A is not a test task.

## Timing rules

- **Start:** the moment the facilitator hands over the change notice.
- **Stop:** the moment the reviewer hands back a submission form with the affected-label list and a
  release decision (HOLD or RELEASE).
- Record clock times as HH:MM:SS. No breaks; if something interrupts (fire alarm, app crash),
  pause, record the paused minutes and the reason.
- **Time cap: 45 minutes.** At the cap, the reviewer hands in what they have; record
  `completed: no`. Capped sessions are reported, never dropped.
- No help on content. The facilitator may only answer "how do I use the materials/app" questions
  with the scripted answers.

## What is recorded

Per session, on `data/timing_study/timing_sheet.csv`: reviewer, role, experience, order, task,
method, start, end, paused minutes, completed, notes. The submission form is typed up verbatim
into `data/timing_study/submissions/<R1|R2>-<A|B>.yaml` (template provided), without corrections.

## Scoring (automatic, `python scripts/timing_study.py score`)

Against the frozen, hand-written answer key (`ANSWER-KEY-facilitator-only.md`, generated from
`data/oracle_manifests/change_events_v1.yaml`, never from LabelTwin output):

- **Minutes** = end − start − paused.
- **Labels found** = correctly listed affected labels / affected labels in the key.
- **Missed** = affected labels not listed. **Flagged by mistake** = listed labels the key says are
  unaffected.
- **Corrections required** = every element change a second reviewer would have to fix: all changes
  on missed labels, wrong or missing changes on found labels, and changes on mistaken labels.
- **Release decision** correct or wrong (both tasks: HOLD).

## Reporting

`artifacts/timing_study/<run>/results.md`: all four sessions, one row each, with the reviewer's
role, plus each method's two times. No averages are claimed beyond n = 2 per method; no session is
excluded. Slide 9 shows the **observed** minutes and accuracy exactly as measured; any extrapolated
saving (per year, per change, in money) stays labelled **ASSUMPTION**.

## Known limitations (state them with the results)

n = 2; the tasks are small (8 labels each); reviewers new to both the materials and the app; the
answer key was written by the system's author (H-2); the facilitator may be on the team; learning
between sessions (crossover reduces but does not remove it); the app's timing includes entering the
change, which a trained user would do faster.

## Deviations

| Date | What changed and why |
|---|---|
| | |
