# Usability study data

Protocol, task cards, facilitator guide and questionnaire: `docs/usability-study/`.
Column rules and allowed values: `schema.json`.

| File | One row per | Filled |
|---|---|---|
| `participants.csv` | participant (P1…P5) | at the start of each session |
| `task_results.csv` | participant × task (planned rows already listed) | during the session |
| `observations.csv` | observation (O001, O002, …) | during the session, typed up within 24 h |
| `questionnaire.csv` | participant (SUS + three open answers) | after the session |
| `findings.csv` | finding (F1, F2, …) grouped from observations | during analysis |

Tool (`scripts/usability_study.py`):

- `uv run python scripts/usability_study.py status`: planned rows and fields still empty.
- `uv run python scripts/usability_study.py check`: validates every sheet; exit 1 on any problem.
- `uv run python scripts/usability_study.py score`: checks, then writes
  `artifacts/usability_study/<run>/results.md` + `results.json` (counts and medians, GENUINE only;
  a new folder per run, never overwritten). A folder of SIMULATED sheets given with `--data` is
  scored into `artifacts/rehearsals/` instead.

Rules (PROTOCOL.md §6):

- No names, employers or contact details anywhere in this folder.
- `provenance` is `GENUINE` or `PILOT` here. Simulated or invented rows are never stored in this
  folder; they belong under `artifacts/rehearsals/`.
- Unused planned rows (for example P5 if only four people took part) are deleted at analysis time,
  and the summary states the final n.
- Nothing is deleted for being unflattering; `PILOT` rows stay but are excluded from results.
- The usability study can be linked to a timing-study session by noting `timing_study R1/R2` in
  `participants.csv` `notes` (prior_exposure `timing_study`).
