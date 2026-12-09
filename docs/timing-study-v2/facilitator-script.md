# Timing study v2: facilitator script

Read the quoted lines as written. Do not explain rules, hint at answers or comment on progress.
You keep time. You do not coach. If you are on the project team, say so in the results.

## Before the day

- [ ] Four reviewers booked (not on the team; record role and labeling experience); two sessions each,
      at least a few hours apart (a rest and a meal is ideal); about 90 minutes in total each.
- [ ] Crossover table (PROTOCOL.md) printed for you only. `data/timing_study_v2/timing_sheet.csv`
      already holds the planned task, method and order per reviewer.
- [ ] Printed or on-screen for **both** methods: the change notice, `label_register.csv`,
      `product_facts.csv`, `rule_table.csv`, the submission form. NOT visible: `ANSWER-KEY-facilitator-only.md`,
      the repository, `data/oracle_manifests/`.
- [ ] App sessions: app running on a clean copy (`python scripts/dev.py seed` just before), signed in as
      the engineer, Impact view open. Close other tabs. Reviewers have not used the app before.
- [ ] A clock showing seconds. Timing sheet open.

## Welcome

> "Thanks for helping. This is a test of a prototype, not of you. You'll do two label-change jobs, one
> using only these documents and one also using the app. For each, you find the labels that must
> change, write the corrections, check them, and decide RELEASE or HOLD. Your times and answers may
> appear in our report without your name. Is that OK?"

Record spoken consent, role and labeling experience on the timing sheet.

## Orientation (untimed, 10 minutes, once per method per reviewer)

> "Here is a worked example that is not part of the test: the whole family becomes MR Conditional."

1. **By hand:** show the register, the facts, the rule table and the form; show how the example affects the
   US labels' MR symbol and how it would be written on the form. 5 minutes.
2. **App:** enter the example as a fact change, run it, show the affected list and the "why", then draft
   and check one label. 5 minutes.

## Each session

> "Here is the change notice. Time starts now. When you hand me the completed form, time stops.
> You have up to 60 minutes."

Write the start time. Ask the reviewer to say aloud when they finish each step so you can note it:
**impact** (they know which labels), **artwork** (corrections written), **proofread** (checking done).
Write each as a clock time; the minutes per step are the differences.

Allowed answers to questions:
- About content: "Please use your judgment and the materials."
- About the app: "Use the Impact view and the draft step as in the example."
- About the form: "Label IDs as in the register; one line per change."

When the form is handed back, write the end time and ask for the confidence rating (1 to 5, section 4).
At 60 minutes: "Please hand me what you have now." Record `completed: no`. A capped session is reported,
never dropped.

## After both sessions

> "Thank you. Anything that slowed you down or confused you?" (record in notes; do not discuss answers.)

Type each form into `data/timing_study_v2/submissions/<R1..R4>-<C|D>.yaml` exactly as written (copy
`TEMPLATE.yaml`; put the corrected wording in `requested_edit`). Fill the timing sheet, then run:

```powershell
uv run python scripts/timing_study.py status --study v2
uv run python scripts/timing_study.py score --study v2
```
