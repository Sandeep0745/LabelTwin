# Timing study v2: the whole label-change cycle (pre-registered protocol)

**Status: PROTOCOL, no sessions run.** Written 9 Dec 2026, before any v2 session. Any change after
the first session goes under "Deviations" with its date and reason; nothing is edited silently.

## Why v2

Study v1 (`docs/timing-study/`, 2 reviewers) timed only the first step: finding the affected
labels and deciding HOLD or RELEASE. That step took 12 minutes by hand and 11-13 minutes with the
app, so no saving was shown. The case study asks to "measure and evaluate time reduction, error
reduction, compliance improvement, cost savings" over the labeling cycle. v2 therefore times the
whole cycle for one change, up to a label set ready for RA and QA signature, and counts the
errors left in it. It also replaces the ASSUMPTION values in `data/cost_model/assumptions.yaml`.

## Question and primary measure

For one product change, how long does a reviewer take, by hand and with VariantSafe, to deliver
every affected label **corrected and checked**, and how many errors remain in what they deliver?

- **Primary measure (fixed now):** minutes from handing over the change notice to handing back the
  finished label set, per affected label.
- **Secondary:** errors remaining (missed labels, wrong or missing elements, seeded faults not
  caught), minutes per step (impact, artwork, proofread), and the reviewer's confidence (1-5).
- **Not measured:** RA and QA signing time, assumed equal in both arms (cost model).

## Design: 4 reviewers, 2 tasks, crossover

| Reviewer | Session 1 | Session 2 |
|---|---|---|
| R1 | Task C, by hand | Task D, with VariantSafe |
| R2 | Task C, with VariantSafe | Task D, by hand |
| R3 | Task D, by hand | Task C, with VariantSafe |
| R4 | Task D, with VariantSafe | Task C, by hand |

Each task is done twice per method, each reviewer uses each method once, and both the order of
methods and the order of tasks are balanced.

**Tasks C and D** are two held-out events from `data/oracle_manifests/change_events_v1.yaml`,
chosen because they affect the same number of labels with the same number of element changes and
both complete the full cycle in the app (`artifacts/cycle_time/`). The chosen pair is recorded in
`tasks.md` with the reason.

## People

- **Reviewers (4):** not on the project team; record role and labeling experience. Outside readers
  of the earlier check may take part; say so in the results, because they have seen these labels.
- **Facilitator:** keeps time and does not coach. If on the team, say so in the results.
- **Consent:** spoken agreement that times and answers, not names, may be published.

## What each arm does

| Step | By hand | With VariantSafe |
|---|---|---|
| Impact | Change notice, label register, product facts, rule table | Impact Workspace |
| Artwork | Write the corrected text of every element that changes, label by label, on the redline sheet | Draft labels in the app; check each drawn label; pick a layout if asked |
| Proofread | Check every corrected label against the rule table and the facts | Read the app's findings for every label; look at anything sent to review |
| Hand-back | The redline sheets and a HOLD or RELEASE decision | The drafted label set and the same decision |

Both arms receive the same printed materials. Copying from the app is allowed in the app arm.

**Seeded faults:** in both arms, the facilitator's master copy of the affected labels carries 2
faults from the outside-reader fault list (one wrong value, one missing element). A reviewer who
hands back a label with a seeded fault still present scores it as an error remaining.

## Timing and scoring

- Clock times HH:MM:SS for the start and end of each step. Pauses recorded with a reason.
- **Cap: 60 minutes.** A capped session is reported, never dropped.
- Scored once, against the frozen answer key, by `scripts/timing_study.py` rules: labels missed,
  labels flagged by mistake, element errors, seeded faults remaining.

## Analysis (fixed now)

- Raw minutes per session and per affected label, by method; no percentages from fewer than 4
  sessions per arm; medians, not means.
- The difference "by hand minus VariantSafe" per reviewer (each reviewer is their own control).
- Errors remaining by method, as counts.
- The measured minutes per label replace `artwork.manual_min_per_label`,
  `artwork.tool_person_min_per_label` and `proofread.tool_person_min_per_label` in the cost model,
  with `basis: MEASURED` and the session file as source.
- If the app arm is **not** faster, or leaves more errors, that is the result and it is reported.

## Deviations

- **10 Dec 2026, before any session:** the "seeded faults" paragraph (2 faults planted in a master copy of
  the affected labels) is **not run** in this round. The kit has no master label copies with planted
  faults, and building them by hand would need its own check. Errors remaining are counted from what the
  protocol's other measures can score against the frozen key: labels missed, labels flagged by mistake,
  wrong or missing element changes, and (Task D) the new notified body number missing from a label's
  corrected wording (`scripts/timing_study.py`, `wording_errors`). A reviewer's own errors are therefore
  counted, but a fault someone else introduced is not.
- **10 Dec 2026, after the sessions (not a change to the key):** an outside regulatory-affairs review
  (`docs/reviews/2026-12-10-raghav-sharma-ra-review.md`) states that for Task C (CE-09, sterile to non-sterile) a new UDI-DI may
  also be required under MDR Annex VI Part C, which the frozen key does not cover (section 3.9, read on EUR-Lex on 10 Dec 2026,
  lists "packaged sterile" among the elements whose change requires a new UDI-DI). The key was **not** altered and the sessions were
  scored against it as it was. A corrected workflow needs a separately versioned study.
