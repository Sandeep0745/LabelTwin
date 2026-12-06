# Evidence record: openFDA re-check of the VariantSafe v3 research numbers (6 Dec 2026)

**Data label:** PUBLIC (FDA openFDA device recall and MAUDE endpoints). **Run by:** Claude, with the
user's approval of the network calls (6 Dec 2026). **Retrieved:** 2026-12-06 08:58 UTC; recall data
`meta.last_updated` 2026-12-03. Read-only GET requests, no API key, no personal data sent.

**Raw files:** `artifacts/evidence/openfda-recheck-20261206/` (git-ignored): every response page,
`summary.json` with each request URL and the SHA-256 of its response. Script:
`openfda_recheck.py` (session scratchpad; queries copied from Annex A of
`VariantSafe_v3_Upgrade_and_Validation_Plan`, 21 Nov 2026).

## Results vs the research file (21 Nov)

| Query | 21 Nov (research file) | 6 Dec (re-run) | Reproduced? |
|---|---|---|---|
| Recall records, root cause in {Error in labeling, Labeling design, Labeling Change Control, Labeling mix-ups, Labeling False and Misleading} | 3,339 | 3,343 | Yes (+4 since; data updated 3 Dec) |
| Unique recall events (`res_event_number`) in those records | 1,546 | 1,550 | Yes (+4) |
| Recall narratives with look-alike phrases (11-phrase query) | 2 | 2 | Yes |
| Recall narratives with "wrong size" OR "incorrect size" | 112 | 112 | Yes |
| MAUDE "look alike packaging" | 9 | 9 | Yes |
| MAUDE "packaging look identical" | 4 | 4 | Yes |
| MAUDE "similar packaging" | 68 | 68 | Yes |
| MAUDE "packaging looks similar" | 2 | 2 | Yes |
| MAUDE "wrong size was" / "incorrect size was" | 91 / 37 | 91 / 37 | Yes |
| MAUDE "labels look similar" | 0 | 0 | Yes |
| "Mix-up / size / model" keyword pool | 542 events | 407 events (rebuilt regex) | **No.** The research file lists the terms, not the exact regex. The rebuilt word-boundary regex gives 407. |

## Consequences for the deck

- The database-wide counts above can be shown as MEASURED (dated 6 Dec, data of 3 Dec).
- The 50-case class coding (20/50 contents ≠ label, 7/50 pouch ≠ carton, 0/50 look-alike cause) came
  from the 542-event pool. That pool cannot be rebuilt exactly, and the 50 event IDs are not stored in
  the repository. It stays labelled PRELIMINARY (one AI-assisted rater, sample not reproducible) until
  the two-rater coding (E6 / item #6) replaces it.
- MAUDE counts show that the look-alike packaging hazard exists at the point of care. They are
  voluntary reports retrieved by phrase: existence, not prevalence.
