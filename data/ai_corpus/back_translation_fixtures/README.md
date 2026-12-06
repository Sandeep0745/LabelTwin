# Back-translation fixtures (FR-65, ADR-035)

HAND-WRITTEN by Claude on 6 Dec 2026 as offline test inputs for the back-translation check. They
are NOT model output and are always labelled FIXTURE when replayed. File name: bt-<KEY>-<lang>.json.

- bt-SINGLE_USE-fr.json: a faithful reading of the French text (no difference expected).
- bt-STERILE_EO-fr.json: a faithful reading of the French text (no difference expected).
- bt-SINGLE_USE-de.json: DELIBERATELY WRONG: it drops the "not" of "Nicht wiederverwenden" to show
  that the check flags a lost negation. The German library text itself is not wrong.
