# The regulation watch's first online check by its own timer (8 Dec 2026, 12:37 UTC)

The project author's app and database, with `REGULATION_FETCH_ENABLED=true` and
`REGULATION_WATCH_MINUTES=1440`. Claude started the app; nobody signed in, clicked or called the check.
It was due because this database had no earlier check. `result.txt` is read from the database
(`watch_runs`, `source_alerts` and the new ledger events, which have no actor).

| Source | Answer |
|---|---|
| 21 CFR 801 (eCFR) | Same text as our newest saved version, as of 2026-12-04 |
| EU MDR 2017/745 (EU Publications Office) | The saved provisions are the same in the version of 2026-11-09 |
| 21 CFR 801.18, FDA MR guidance | Not asked: no online check exists for these two |

Two alerts, each naming its clause, rules and labels:

- **Real text:** EU MDR Annex I 23.2, 7 rules, 24 labels. The text in force differs from the 2017 text
  our rules cite (a corrected cross-reference). This version was already saved on 6 Dec; the check did
  not discover a new change.
- **SIMULATED demo text, not law:** 21 CFR 801.109, 1 rule, 8 labels.

Not shown yet: the second check 24 hours later (the timing is tested in
`tests/integration/test_source_watch_api.py`). The timer runs only while the app is open.
