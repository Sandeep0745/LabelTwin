# Timing study v2 data

- `timing_sheet.csv`: one row per session, planned task, method and order already filled in (crossover in
  `docs/timing-study-v2/PROTOCOL.md`). Fill role, experience, start/end (HH:MM:SS), paused minutes, completed
  (yes/no), minutes per step, confidence 1-5.
- `submissions/<R1..R4>-<C|D>.yaml`: each submission form typed in verbatim (copy `TEMPLATE.yaml`).
- Status: `uv run python scripts/timing_study.py status --study v2`.
- Score: `uv run python scripts/timing_study.py score --study v2` -> `artifacts/timing_study_v2/<run>/results.md`.

Regenerate the printed materials and the facilitator answer key (never show the key to reviewers):
`uv run python scripts/timing_study.py materials --study v2` and `... answers --study v2`.
