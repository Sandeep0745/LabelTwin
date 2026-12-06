# Phase 4 · Pouch-selection study

## Question and conditions

Can participants select a requested 7 Fr or 9 Fr × 20 cm single-lumen catheter faster or with fewer wrong first picks when two printed pouches share a shelf? The original layout, the VariantSafe **new-pouch-only** redesign, and an outside designer's pair are the three conditions. The software design is fixed before external results. In the default proof it enlarges the 9 Fr header from 10 pt to 13 pt. The 7 Fr proof stays original. The easy orientation/control trial asks for a 15 cm, three-lumen pouch beside a 20 cm, single-lumen pouch. It is reported separately. The study measures a paper selection task with synthetic artwork.

## Before collecting data

Give the independent designer only the designer ZIP. The organizer keeps the system proofs, schedules and analysis. Receive the designer's PDFs and declaration. Inspect the required content and barcode clear space against the originals. Record the review in return.json. Identical artwork in two conditions is a valid tie. Use the same printer, paper, lighting and viewing distance throughout. Print landscape A4, actual size / 100%. Check that the horizontal calibration bar on a sample page measures 50 mm. Retain a dated copy of the frozen manifest and record any departures from protocol.

The rehearsal packet has two conditions and is solely for testing materials and timing. Run the three-condition pilot after the designer returns both files. Use the pilot to detect instructions that confuse users, uniformly easy trials, unreadable print or an unsuitable deadline. Freeze revised materials in a new directory before collecting confirmation data. Use new participants for confirmation and record prior exposure. Allocate consecutive participant codes in enrollment order. Plan enrollment and a stopping rule before confirmation. Six order slots supply counterbalancing, not a sample-size justification.

## One session

1. Obtain agreement to record anonymous first picks, timings, experience and any incomplete trials. Enter the participant's code, role, experience, prior exposure and consent in participants.csv. Use only codes. Keep any identity mapping outside the packet. A person who declines does not start.
2. Use the booklet matching the participant code. Keep subsequent pages covered. Use the organizer prompts for that code. Do not show the answer key, condition names, or previous results. Ask participants to point once to the first pouch they would pick. Start each trial with the participant's hand in the same place.
3. Read the printed prompt aloud before revealing the page. Reveal both pouches together and start the stopwatch. At the first point, stop timing and record LEFT or RIGHT from the participant's perspective and elapsed seconds. Allow 15 seconds. Record TIMEOUT at the deadline. Record INTERRUPTED and the reason for an interruption. Do not repeat the trial or coach the participant. Do not provide correctness feedback. Use the control trial first; keep even an incorrect control response.
4. Each main condition has four trials covering both target gauges and both correct sides. Block order cycles through all six permutations in the full study. Within-block order is seeded per participant. Offer the same short break between blocks. If the participant withdraws, record remaining trials as NOT_ATTEMPTED with a reason. Record session status COMPLETE or STOPPED. Retain the original recording sheets and frozen files.

## Recording-sheet values

Leave unused participant slots and their trials blank. For an enrolled participant use COMPLETE or STOPPED, consent YES, a role such as engineering student, experience none / some / professional, and prior_exposure YES or NO. Prior exposure means earlier participation or seeing the test proofs before this session. Confirmation requires NO. In first-picks.csv use LEFT or RIGHT with seconds to the first pick, TIMEOUT with 15 seconds, or INTERRUPTED / NOT_ATTEMPTED with a reason and blank seconds. Keep the printed trial number, run identifier and participant code as supplied. Keep the assessor's answer key in freeze.json away from participants.

## Analysis agreed before collection

Report the sample and experience, planned slots, attempts, incomplete trials with reasons, wrong first picks / completed picks, and median seconds across completed picks for each condition. Include errors when reporting decision time. Report each participant's accuracy and median decision time. Report control performance separately. For the primary contrast subtract designer error rate from VariantSafe error rate; a negative difference favours VariantSafe. Also compare against the original. Use pooled counts for descriptive rates and participant-level paired differences for comparisons. Restrict the paired comparison to people with all four picks in each compared condition. Report its denominator. Give the 2,000-resample descriptive participant bootstrap interval for mean paired error-rate difference when at least two participants qualify. Resample people with all their trials together. A small or zero-width interval, a floor effect, a tie, or faster incorrect responses do not establish superiority. Report timeouts explicitly since excluding them can change the interpretation.

Pilot and rehearsal results stay separate from confirmation. Student results describe these participants and task settings. No clinical-use, recall-prevention or general performance estimate follows from this exercise.

## Commands from the repository root

Use the project's Python environment. The prepared materials directory contains the original PDFs, system and control proofs, and the designer ZIP.

```powershell
.\.venv\Scripts\python.exe scripts/selection_study.py prepare --legacy-demo --out artifacts/selection_study/materials
.\.venv\Scripts\python.exe scripts/selection_study.py freeze --materials artifacts/selection_study/materials --mode rehearsal --out artifacts/selection_study/rehearsal
.\.venv\Scripts\python.exe scripts/selection_study.py freeze --materials artifacts/selection_study/materials --designer PATH_TO_RETURNED_FOLDER --mode pilot --out artifacts/selection_study/pilot
.\.venv\Scripts\python.exe scripts/selection_study.py freeze --materials artifacts/selection_study/materials --designer PATH_TO_RETURNED_FOLDER --mode confirmation --participants 12 --out artifacts/selection_study/confirmation
.\.venv\Scripts\python.exe artifacts/selection_study/confirmation/selection_study.py score --run artifacts/selection_study/confirmation
```

The 12 slots above illustrate allocation and can be changed before freezing. Each run writes to a new directory. The scorer checks frozen file hashes and recording sheets before writing results.json. Incomplete sessions may be included, with their missing observations disclosed.
