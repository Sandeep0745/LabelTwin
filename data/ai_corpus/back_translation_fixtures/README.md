# Back-translation fixtures (FR-65, ADR-035)

HAND-WRITTEN by Claude on 6 Dec 2026 as offline test inputs for the back-translation check. They
are NOT model output and are always labelled FIXTURE when replayed. File name: bt-<KEY>-<lang>.json.

- bt-SINGLE_USE-de.json: a faithful reading of the German text. Used only if the recorded Gemini
  answer in `artifacts/ai_runs/` cannot be replayed (ADR-040).
- bt-STERILE_EO-fr.json: a faithful reading of the French text (no difference expected).
- bt-SINGLE_USE-fr.json: DELIBERATELY WRONG: it drops the "not" of "Ne pas réutiliser" to show that
  the check flags a lost negation. The French library text itself is not wrong. (Until 8 Dec the
  German fixture was the wrong one.)
