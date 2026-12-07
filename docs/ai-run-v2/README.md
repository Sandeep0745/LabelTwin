# Second pre-registered AI run (AODCL blinded v2): kit for an outside preparer

**Status: PREPARED, NOT RUN.** Added 7 Dec 2026 (fix 5). No v2 case exists yet.

## Why

The first pre-registered run (`blinded_v1.yaml`, benchmark.md §12) scored 7/10, but its 10 cases
were written by Claude, the same AI that built LabelTwin (backlog H-6). A second run is only
worth reporting if someone **independent** writes the cases and expected outcomes. Claude
prepared only the empty form and the tooling below.

## Steps

| # | Who | What |
|---|---|---|
| 1 | Outside preparer (RA/QA background, did not build LabelTwin) | Copy `data/ai_corpus/blinded_v2_TEMPLATE.yaml` to `blinded_v2.yaml`; write 10 cases (4 supported, 3 insufficient, 3 irrelevant), using only the saved texts in `data/ai_corpus/corpus.yaml`. Do not run LabelTwin or look at earlier AI outputs. |
| 2 | Owner | `uv run python scripts/freeze_blinded_cases.py blinded_v2.yaml`: refuses placeholders, unknown sources, or re-freezing; records the hashes and the preparer. |
| 3 | Owner | Commit `blinded_v2.yaml` + `BLINDED_FROZEN.json` **before** any live call (the commit date is the pre-registration). |
| 4 | Owner (needs a Gemini key, `AI_REQUESTS_ENABLED=true`, cap >= 10) | `uv run python scripts/run_blinded_ai.py --live --cases blinded_v2.yaml`: one call per case, temperature 0, prompt unchanged, raw outputs saved verbatim to `artifacts/ai_runs/`. |
| 5 | Owner | Report raw x/n beside v1 in benchmark.md. No reruns to pick a better output; any prompt change afterwards makes later runs POST-HOC. |

A dry run without network is `--offline --cases blinded_v2.yaml` (the null provider abstains on
every case, so it only proves the plumbing).

## Real changes the preparer may use

- The MDR corrigendum that changed Annex I 23.2(h) from "Part C of Annex VII" to "Annex VI".
  The saved `MDR-ANNEX-I-23.2` excerpt still has the old wording, so such a case is
  evidence-limited ("insufficient" or "irrelevant").
- ISO 15223-1:2021/Amd 1:2025 (the authorised-representative symbol is no longer region-specific).
  The ISO text is licensed and is not in the corpus, so a case built on it can be only an
  "insufficient" or "irrelevant" case unless a lawful public excerpt is added first.

## Guards in code

- `load_cases()` refuses a case file that was never frozen, or that changed since freezing.
- `freeze_blinded_cases.py` refuses `TO_FILL_BY_PREPARER`, unknown corpus ids, and re-freezing.
- Tests: `tests/unit/test_blinded_v2_kit.py`.
