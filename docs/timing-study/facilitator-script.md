# Timing study: facilitator script

Read the quoted lines as written. Do not explain rules, hint at answers or comment on progress.

## Before the day

- [ ] Two reviewers booked (not on the team, never used LabelTwin); 60–75 minutes each.
- [ ] Materials ready for each reviewer (PROTOCOL.md "Materials"); the repository and
      `ANSWER-KEY-facilitator-only.md` are NOT on their screen or desk.
- [ ] For LabelTwin sessions: app running, `python scripts/dev.py seed` done just before, signed in
      as the engineer, Impact view open.
- [ ] A clock showing seconds; the timing sheet open.

## Welcome (both reviewers)

> "Thanks for helping. This is a test of a prototype, not of you. You'll do two short label-change
> reviews: one using only these documents, and one also using the LabelTwin app. For each, tell me
> which labels must change, what must change on each, and whether the change can be released with
> today's labels. Your times and answers may appear in our report, without your name. Is that OK?"

Record consent, role and labelling experience on the timing sheet.

## Orientation (untimed, 10 minutes per method, same for both reviewers)

> "Here is a worked example that is not part of the test: the whole family becomes MR Conditional."

1. Materials: show `label_register.csv` (one row per printed element, label IDs in the first
   column), `product_facts.csv`, the rule table in `GLOSSARY.md` and one rule in
   `citation-review.md`. Show how the example affects the US labels' MR symbol. 5 minutes.
2. App: enter the example as a fact change (SKU all, fact `mri_safety`, value `MR Conditional`),
   run it, show the affected list and the "why". 5 minutes.
3. Show the submission form and how the example would be written on it.

## Each session

> "Here is the change notice. Time starts now. When you hand me the completed form, time stops.
> You have up to 45 minutes."

Write the start time (HH:MM:SS). Allowed answers to questions:

- About content: "Please use your judgement and the materials."
- About the app: "Use the Impact view as in the example."
- About the form: "Label IDs as in the register; one line per change."

When the form is handed back, write the end time. At 45 minutes: "Please hand me what you have
now." and record `completed: no`.

## After both sessions

> "Thank you. Anything that slowed you down or confused you?" (record in notes; do not discuss
> the answers.)

Type each form into `data/timing_study/submissions/<R1|R2>-<A|B>.yaml` exactly as written, then run
`uv run python scripts/timing_study.py score`.
