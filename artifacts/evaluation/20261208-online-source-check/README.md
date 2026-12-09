# One real online check by the regulation watch (8 Dec 2026, 11:54 UTC)

Run once with the project author's OK. It called the function the timer calls (`source_watch.tick`)
with the online check on, against the real official sites, using a copy of `data/` and a practice
database. It was started by hand for this test, with 8 read-only requests. `run.py.txt` is the script.

| Source | Asked | Answer |
|---|---|---|
| 21 CFR 801 | eCFR, text as of 2026-12-04 (5 sections) | Same text as the newest saved version: no new file |
| EU MDR 2017/745 | EU Publications Office: newest version in its list is CELEX 02017R0745-20261109 | The three saved provisions are the same as in the saved version of 2026-01-01: no new file |
| 21 CFR 801.18, FDA MR guidance | Not asked | No fetcher exists for these two |

Alerts after the check:

- EU MDR Annex I 23.2 (official text): differs from the original 2017 text our rules cite ("Annex VII"
  is now "Annex VI" in a cross-reference). 24 labels use the rules that cite it.
- 21 CFR 801.109: SIMULATED demo text, not law. 8 labels.

That the timer starts checks by itself, without a request, is shown by picture 5 in
`../20261208-practice-run-P3-P4/` (online check off) and by
`tests/integration/test_source_watch_api.py` (fake network).
