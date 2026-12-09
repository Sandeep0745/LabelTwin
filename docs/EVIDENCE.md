# Evidence index: every headline number, where it comes from, how independent it is

For a strict reader: this page lists each number the README and the deck use, the committed file it comes from,
the command that produced it, and who wrote the answer it is scored against. One command re-checks all of them
against their files, offline, in seconds:

```powershell
uv run python scripts/verify_claims.py
```

It prints one line per claim and exits with an error if any published number differs from its file
(`tests/unit/test_verify_claims.py` runs it on every test run). It reads results; it does not re-run the experiments.
The commands that re-run them are in the table.

## How independent each kind of evidence is

| Class | Meaning | What a strict judge can count |
|---|---|---|
| **Same-author key** | The answer key, the fault injector and the checker were written by the same people (the project author with the AI assistant). The key was frozen before scoring and the run files are hash-locked, but nobody else wrote what "right" means | That the code does what the key says, on held-out events, without tuning after the freeze. **Not** that the key is right |
| **Outside people, our material** | Real people outside the team did the work (read labels, ran timed sessions, reviewed rules), on material the team prepared | Their results, with the limits stated in each record |
| **Simulated / synthetic** | Generated pictures, cloned products, invented data | How the software behaves under those conditions only |
| **Assumption** | A number the team chose | Nothing, until measured |

## The numbers

| Claim | Value | Class | Source file | Re-run with |
|---|---|---|---|---|
| Affected labels found (20 held-out events) | 262/262 (where-used search 226/262) | Same-author key | `artifacts/evaluation/20261122-ccbe61b-20261122-heldout/ci_summary.json` (T2) | `uv run python scripts/run_evaluation.py --split heldout --allow-heldout` |
| New required elements named | 4/4 (where-used 0/4, one event) | Same-author key | same file | same |
| Seeded label defects blocked / clean labels wrongly blocked | 191/192 / 0/54 | Same-author fault injector | same file (T1) | same |
| Faults found by 4 outside readers vs the app on the same set | 23/32 vs 7 found + 1 sent to review / 8 | Outside people, our faults | `docs/independent-test/results/20261209-081912/results.json` | `docs/independent-test/README.md` |
| Timing Study v2, median minutes per label | 1.6 by hand vs 0.6 with the app (n = 4 per method) | Outside testers; files compiled by the author; facilitator not named | `docs/timing-study-v2/RESULTS-REPORT.md`, `data/timing_study_v2/completed/` | `uv run python scripts/timing_v2_report.py` |
| Outside RA review of 18 rules | 5 accept / 13 change / 0 reject | Outside reviewer; independence not stated in the report | `docs/reviews/2026-12-10-raghav-sharma-ra-review.md` | (a person) |
| New UDI-DI check vs hand-written key | 22/22 events | Same-author key | `artifacts/udi_di_impact/*/results.json` | `uv run python scripts/udi_di_impact.py` |
| IFU twin vs hand-written key | 22/22 events | Same-author key | `artifacts/ifu_impact/*/results.json` | `uv run python scripts/ifu_impact.py` |
| Symbol finder | clean 26/26; turned 3 degrees 17/26 | Simulated damage | `artifacts/symbol_detection/*/results.json` | `uv run python scripts/symbol_detection_study.py` |
| Change impact at scale | 1,000 SKUs in at most 13.3 s, counts exact | Synthetic clones | `artifacts/scale/*/results.json` | `uv run python scripts/scale_benchmark.py` |
| AI layout wishes (D2, prompt v4, live Gemini) | 5 of the 7 answered so far; 3 not yet answered | Wishes written by an outside student, read by the developer first | `artifacts/evaluation/20261209-221819-everyday-layouts-REPLAY/result.json` | `uv run python scripts/everyday_layouts.py` (replays saved answers) |
| Time and cost saving on the whole job | 62% / 76% / 86% (low / base / high) | **Assumption-driven**: the by-hand redraw and approval minutes are assumed | `artifacts/cost_model/*/results.md` | `uv run python scripts/cost_model.py` |

## The weakness a strict judge will find, stated first

**Most accuracy numbers are scored against keys the team wrote.** The held-out benchmark, the UDI-DI check and the
IFU twin each have a key written by the same author as the code (the project author with the AI assistant). Freezing
the key before scoring and hash-locking the run show the results were not tuned afterwards; they do not show the key
is right. The outside regulatory review found one place where it is not: Timing Study Task C's key does not cover the
new UDI-DI that MDR Annex VI Part C 3.9 requires when packaged sterile status changes.

What exists from outside people today: 4 readers' fault counts, 4 timed testers, and one regulatory review. What does
not exist yet: **an answer key written by someone outside**. The second-family challenge in
`data/independent_challenge/piv-4200/` does not qualify: its preparer had reviewed the project before, and the two
independence statements in its `preparer.yaml` are missing (its own `VERIFICATION.json` says so).

**What closes this (scorecard check V1):** one person who did not build the rules, did not review the code and did
not run the app writes, by hand, the expected impact of at least 10 change events, using the kit in
`data/independent_challenge/` (about 3 to 5 hours). Their key is frozen first; then the app runs; agreement and every
disagreement are published. The outside RA reviewer would be a good choice.

## The team's own score

`docs/scorecard.md` computes it by fixed, pre-registered checks: **57.5 / 70 = 82%**, unchanged since 8 Dec because
check D2 has not passed. An informal "about 89" estimate was withdrawn on 10 Dec, because the scorecard cannot produce
it. Checks registered on 10 Dec (V1 to V3) can add up to 2 points, and D2 one more, so the sheet's ceiling today is 86%.
