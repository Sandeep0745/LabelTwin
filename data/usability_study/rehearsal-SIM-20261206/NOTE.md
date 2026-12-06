# AI rehearsal: usability study (6 Dec 2026)

**Status: SIMULATED. Not study data. Not human evidence.** Every row has `provenance = SIMULATED`.

- Grounding: an AI (Claude) ran the real app (fresh seed, API + web, built-in browser, local demo
  accounts) through T1–T6. Every screen, message and count in `evidence` was observed in that run.
- Personas P1–P5 are invented: times, SEQ, SUS, `paraphrase` quotes and open answers are AI
  estimates of first-time users on those screens. No quote is verbatim from a person.
- T3–T6 ran on the MR Unsafe → MR Conditional change, because the radiation draft is correctly
  blocked (no approved phrase); see the report, §6 M1.
- Validated with `uv run python scripts/usability_study.py check --data data/usability_study/rehearsal-SIM-20261206`
  → "All sheets valid". The tool ignores this subfolder for the real sheets.
- Must not feed `EVIDENCE-SUMMARY.md`, the deck, or any claim of user testing.

Report: `docs/usability-study/REHEARSAL-SIM-20261206.md`.
