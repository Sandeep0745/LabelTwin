# Machine time for the whole label-change cycle

Run 20261209-142311 on Windows-11-10.0.26300-SP0 | 12 logical CPUs | Python 3.12.15. Fresh seeded SQLite database per event, real FastAPI app in-process, AI off. Human steps are not timed here (see the cost model).

| Event | Split | Labels affected | Element changes | Where-used missed | Drafted | Blocked | Verified | Impact ms | Draft ms | Verify ms | Machine total s | Stopped at |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| CE-01 | demo | 8 | 24 | 0 | 8 | 0 | 8 | 633.5 | 1433.9 | 4576.0 | 7.21 |  |
| CE-02 | dev | 2 | 6 | 0 | 2 | 0 | 2 | 662.5 | 456.5 | 1298.3 | 2.98 |  |
| CE-03 | heldout | 8 | 8 | 0 | 8 | 0 | 8 | 616.3 | 1152.3 | 4463.9 | 6.84 |  |
| CE-04 | heldout | 8 | 8 | 0 | 8 | 0 | 8 | 750.1 | 908.1 | 1778.9 | 3.94 |  |
| CE-05 | heldout | 8 | 8 | 0 | 8 | 8 | 8 | 186.0 | 489.4 | 1845.7 | 2.69 |  |
| CE-06 | heldout | 8 | 0 | 8 | 8 | 0 | 8 | 183.4 | 446.6 | 1975.6 | 2.77 |  |
| CE-07 | heldout | 24 | 72 | 0 | 24 | 0 | 24 | 352.9 | 1660.2 | 8323.8 | 10.53 |  |
| CE-08 | heldout | 24 | 24 | 0 |  |  |  | 810.6 |  |  | 0.0 | commit: WORDING_MISSING |
| CE-09 | heldout | 24 | 24 | 0 | 24 | 0 | 24 | 576.8 | 3738.4 | 12681.6 | 17.47 |  |
| CE-10 | heldout | 24 | 48 | 0 | 24 | 0 | 24 | 165.6 | 1222.7 | 9635.4 | 11.15 |  |
| CE-11 | heldout | 32 | 24 | 20 | 32 | 0 | 32 | 544.5 | 4650.9 | 20568.8 | 26.25 |  |
| CE-12 | heldout | 8 | 8 | 0 | 8 | 0 | 8 | 622.8 | 1366.0 | 4743.5 | 7.29 |  |
| CE-13 | heldout | 24 | 24 | 0 | 24 | 0 | 24 | 779.9 | 3887.3 | 16701.0 | 22.2 |  |
| CE-14 | heldout | 8 | 16 | 8 | 8 | 0 | 8 | 496.5 | 1183.8 | 4670.6 | 6.85 |  |
| CE-15 | heldout | 4 | 4 | 0 | 4 | 0 | 4 | 615.3 | 683.3 | 2509.2 | 4.34 |  |
| CE-16 | heldout | 2 | 8 | 0 | 2 | 0 | 2 | 572.7 | 362.5 | 971.9 | 2.34 |  |
| CE-17 | heldout | 8 | 0 | 8 | 8 | 0 | 8 | 598.7 | 1311.4 | 5420.0 | 7.87 |  |
| CE-18 | heldout | 8 | 0 | 8 | 8 | 8 | 0 | 784.2 | 326.6 | 0.0 | 1.69 |  |
| CE-19 | heldout | 24 | 24 | 0 | 24 | 24 | 24 | 641.3 | 3682.8 | 15140.1 | 20.08 |  |
| CE-20 | heldout | 8 | 8 | 0 | 8 | 0 | 8 | 621.2 | 1291.5 | 4654.6 | 7.1 |  |
| CE-21 | heldout | 24 | 48 | 0 | 24 | 0 | 24 | 540.9 | 3845.0 | 15502.6 | 20.48 |  |
| CE-22 | heldout | 32 | 0 | 32 | 32 | 0 | 32 | 602.2 | 4939.3 | 15493.0 | 21.53 |  |

**Totals:** 320 affected labels, 296 drawn, 288 read back and checked, in 213.6 s of machine time (0.72 s per drafted label).

Every refused step is listed in 'Stopped at'; nothing is left out. 'Blocked' counts drafts the app refused to release as drawn (for example a PLM/ERP conflict): that is the check working, not a failure of the run.
