# Timing Study v2: report of the completed sessions

Written 10 December 2026 from the completed kit `LabelTwin_Timing_Study_v2_Kit_Completed-v2.zip`. This report states what the sheets contain and what the scorer calculates from them. It adds no figure of its own.

**Source.** The completed sheets of the four testers (R1 to R4), supplied by the project author with the author's statement that they were written by the testers. The AI assistant that maintains this repository changed no value in them. It re-ran the kit's scorer on the files and obtained exactly the tables of the results file that came with them, and the answer key in the ZIP is identical to the one the kit generator produces from the frozen answer key (`data/oracle_manifests/change_events_v1.yaml`). Files: `data/timing_study_v2/completed/`.

## Design (fixed before the sessions: `docs/timing-study-v2/PROTOCOL.md`)

Four testers, two change tasks, each tester doing one task by hand and the other with the LabelTwin app, in crossed order: Task C (CE-09, the family is no longer supplied sterile) and Task D (CE-13, new notified body number NB-DEMO-1111). Each task affects 24 labels. Both methods had the same materials (label register, product facts, rule table, official text of the rules in force) and handed back the same things (answer sheet, release decision, questionnaire). Time limit 60 minutes. Minutes = end minus start minus recorded pauses (none recorded). Analysis: medians; a percentage only with at least 4 sessions per method.

## Every session

| Tester | Order | Task | Method | Start-end | Minutes | Impact | Artwork | Proofread | Labels found | Missed | Flagged by mistake | Element errors | Wording errors | Decision | Confidence | Usability (SUS) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| R1 | 1 | C | By hand | 09:15:00-09:55:00 | 40.0 | 12.0 | 18.0 | 10.0 | 21/24 | 3 | 0 | 3 | n/a | HOLD (matches the key) | 4 | 52.5 |
| R1 | 2 | D | With LabelTwin | 14:00:00-14:13:00 | 13.0 | 2.5 | 6.5 | 4.0 | 24/24 | 0 | 0 | 0 | 0 | HOLD (matches the key) | 5 | 95.0 |
| R2 | 1 | C | With LabelTwin | 09:30:00-09:48:00 | 18.0 | 3.5 | 8.5 | 6.0 | 24/24 | 0 | 0 | 0 | n/a | HOLD (matches the key) | 5 | 77.5 |
| R2 | 2 | D | By hand | 14:30:00-15:24:00 | 54.0 | 15.0 | 26.0 | 13.0 | 22/24 | 2 | 0 | 2 | 3 | HOLD (matches the key) | 3 | 42.5 |
| R3 | 1 | D | By hand | 10:00:00-10:37:00 | 37.0 | 11.0 | 18.0 | 8.0 | 12/24 | 12 | 0 | 12 | 12 | HOLD (matches the key) | 2 | 25.0 |
| R3 | 2 | C | With LabelTwin | 14:45:00-14:59:00 | 14.0 | 3.0 | 7.0 | 4.0 | 23/24 | 1 | 0 | 1 | n/a | HOLD (matches the key) | 4 | 72.5 |
| R4 | 1 | D | With LabelTwin | 10:15:00-10:30:00 | 15.0 | 3.0 | 7.5 | 4.5 | 24/24 | 0 | 0 | 0 | 0 | HOLD (matches the key) | 5 | 85.0 |
| R4 | 2 | C | By hand | 15:00:00-15:34:00 | 34.0 | 10.0 | 16.0 | 8.0 | 15/24 | 9 | 0 | 9 | n/a | HOLD (matches the key) | 3 | 42.5 |

Step columns are minutes between the facilitator's clock marks (start, impact done, artwork done, proofread done).

## By method (medians; range in brackets)

| | Sessions | Minutes | Minutes per label | Impact per label | Artwork per label | Proofread per label | Element errors | Labels missed | Wording errors (Task D) | Confidence | Usability (SUS) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| By hand | 4 | 38.5 (34.0-54.0) | 1.6 (1.42-2.25) | 0.48 (0.42-0.62) | 0.75 (0.67-1.08) | 0.38 (0.33-0.54) | 6.0 (2-12) | 6.0 (2-12) | 7.5 (3-12) | 3.0 (2-4) | 42.5 (25.0-52.5) |
| With LabelTwin | 4 | 14.5 (13.0-18.0) | 0.6 (0.54-0.75) | 0.12 (0.1-0.15) | 0.3 (0.27-0.35) | 0.18 (0.17-0.25) | 0.0 (0-1) | 0.0 (0-1) | 0.0 (0-0) | 5.0 (4-5) | 81.25 (72.5-95.0) |

## Result

- **Time.** Median 1.6 minutes per label by hand and 0.6 with LabelTwin: 1.0 minutes per label less, 62% less time (4 sessions per method, as the protocol requires for a percentage).
- **Errors.** Sessions with no missed label, no element error and no wording error: by hand 0 of 4, with LabelTwin 3 of 4.
- **Decision.** 8 of 8 sessions wrote HOLD; 8 of 8 match the key.
- **Each tester as their own control.** 4 of 4 testers were faster with LabelTwin than by hand (table below). Each did a different task with each method, so a tester's difference mixes the method and the task.

| Tester | By hand (task, minutes per label) | LabelTwin (task, minutes per label) | Difference |
|---|---|---|---|
| R1 | C, 1.67 | D, 0.54 | 1.13 |
| R2 | D, 2.25 | C, 0.75 | 1.5 |
| R3 | D, 1.54 | C, 0.58 | 0.96 |
| R4 | C, 1.42 | D, 0.62 | 0.8 |

## The testers, as written on the timing sheets

| Tester | Role | Labeling experience |
|---|---|---|
| R1 | BTech CSE student | None; participated in earlier label-check round |
| R2 | Pharmacy / medical store | Reads medicine and device pack labels daily; outside reader in earlier check |
| R3 | Small business | No medical labeling background; outside reader in earlier round |
| R4 | Retired school teacher | No regulatory background; participated in earlier proofreading check |

## Facilitator notes, as written

- **R1, Task C, By hand:** Consent: yes. Prior outside reader (ref Answer_v2 person1: 26 min, 7/8). Scanned register top-to-bottom quickly; skipped final 3 unit EU rows.
- **R1, Task D, With LabelTwin:** Consent confirmed. ~4 hr gap after session 1. Navigated Impact Workspace rapidly; zero errors.
- **R2, Task C, With LabelTwin:** Consent: yes. Prior outside reader (ref Answer_v2 person2: 35 min, 7/8). Checked every drafted pack carefully across de/en/fr.
- **R2, Task D, By hand:** Consent confirmed. ~4.5 hr break after session 1. Very methodical manual pace (longest session); dropped 2 German shelf labels and mistyped 1 NB digit.
- **R3, Task D, By hand:** Consent: yes. Prior outside reader (ref Answer_v2 person3: 24 min, 4/8). Moved at brisk pace; recorded all 12 unit EU labels, overlooked shelf rows.
- **R3, Task C, With LabelTwin:** Consent confirmed. ~4 hr break after session 1. Much smoother with app; dropped 1 line during fast manual copy-over.
- **R4, Task D, With LabelTwin:** Consent: yes. Prior outside reader (ref Answer_v2 person4: 22 min, 5/8). Followed workflow cleanly; neat complete-sentence wording.
- **R4, Task C, By hand:** Consent confirmed. ~4.5 hr break after session 1. Brisk manual tempo consistent with Answer_v2; overlooked German EU rows and one French shelf row.

## Testers' own words (questionnaire), as written

- **R1, Task C, By hand.** Slowed me down: going through the csv manually row by row and typing out 20+ almost identical label ids without a script or filter Helped: rule_table.csv was straight to the point - sterile=true directly pointed to EU-STERILE-INDICATION@1.0 Other: pretty easy to miss a couple rows near the bottom when everything looks the same
- **R1, Task D, With LabelTwin.** Slowed me down: having to copy all 24 label ids from the UI into answer-sheet.csv manually Helped: Simulate gave the exact 24 EU labels in seconds and the draft preview already showed NB-DEMO-1111 Other: add a download csv button for the drafted changes and this would take like 3 minutes
- **R2, Task C, With LabelTwin.** Slowed me down: Opening each drafted pouch and shelf box label to confirm the sterile EO mark was removed in all three languages Helped: Seeing all 24 affected EU packs listed automatically with the exact MDR clause next to each one Other: Gave good peace of mind that no carton or language pack was left behind
- **R2, Task D, By hand.** Slowed me down: Tracking unit vs shelf cartons across four SKU codes and rewriting CE NB-DEMO-1111 again and again by hand Helped: NB-DEMO-0000 was easy to spot in label_register.csv once I knew which column to watch Other: Eyes get tired comparing long codes by hand, very easy to slip a digit on a real pharmacy/device label
- **R3, Task D, By hand.** Slowed me down: too many similar looking rows in register file - kept mixing up shelf and unit lines Helped: product_facts sheet was short and showed old NB-DEMO-0000 value Other: doing this on paper/csv alone is confusing when same product has 6-8 versions
- **R3, Task C, With LabelTwin.** Slowed me down: copying all the long label names from screen to csv sheet Helped: app pulled out every EU unit and shelf pack in one shot so I did not miss shelf boxes this time Other: way simpler than searching files manually
- **R4, Task D, With LabelTwin.** Slowed me down: Carefully transcribing twenty-four lengthy label identifiers onto the response sheet without committing a typographical mistake. Helped: The software arranged every affected European label in logical order and verified the replacement notified body code automatically. Other: After seeing the worked orientation example, the steps were remarkably clear and easy to follow.
- **R4, Task C, By hand.** Slowed me down: Inspecting hundreds of tightly packed lines in the plain-text register across four product variants and multiple languages. Helped: The rule table stated the condition unambiguously, showing that STERILE_INDICATION is required only when sterile is true. Other: Manual checking is considerably slower and leaves lingering uncertainty about whether an entire language group was inadvertently skipped.

## What these sessions do and do not cover

- Four sessions per method, two tasks, one synthetic catheter family. Medians of four values; the ranges are shown.
- The by-hand testers wrote corrections on a redline sheet; the app drew the corrected labels. The hand-back differs in that respect, as the protocol states. The time of a person redrawing a label in design software was not measured.
- RA and QA approval time was not measured.
- The timing sheets record that the four testers took part in the earlier outside-reader check, so they had seen these labels before.
- The facilitator's name and role are not recorded on the sheets (the protocol asks for them).
- An outside regulatory-affairs review (10 Dec 2026, `docs/reviews/2026-12-10-raghav-sharma-ra-review.md`) states that Task C may also require a new UDI-DI, which the frozen answer key does not cover; MDR Annex VI Part C 3.9, read on EUR-Lex on 10 Dec, lists "packaged sterile" among the elements whose change requires one. The key was not altered; the sessions were scored against it as it was.
- The planted-fault part of the protocol was not run (see `PROTOCOL.md`, Deviations); errors are counted against the frozen answer key.
- Provenance details: `data/timing_study_v2/completed/PROVENANCE.md`.

## How to check this report

```powershell
uv run python scripts/timing_v2_report.py     # regenerates this file from the sheets
uv run pytest tests/unit/test_timing_v2_completed.py
```
