# Change impact at portfolio scale

Run 2026-12-09T16:13:26+00:00, Python 3.12.15, one process on the developer's laptop. The 4-SKU family cloned N times; every clone is the same product, so the affected labels must be exactly N times the 1-copy count: **all exact**.

| Copies | SKUs | Labels | Event | Affected | Exact | Impact (s) | ms/label | Peak MB |
|---|---|---|---|---|---|---|---|---|
| 1 | 4 | 32 | CE-01 | 8 | yes | 0.04 | 1.25 | 0.6 |
| 1 | 4 | 32 | CE-08 | 24 | yes | 0.041 | 1.27 | 0.5 |
| 1 | 4 | 32 | CE-12 | 8 | yes | 0.038 | 1.17 | 0.5 |
| 1 | 4 | 32 | CE-21 | 24 | yes | 0.036 | 1.13 | 0.5 |
| 10 | 40 | 320 | CE-01 | 80 | yes | 0.389 | 1.22 | 5.7 |
| 10 | 40 | 320 | CE-08 | 240 | yes | 0.886 | 2.77 | 5.5 |
| 10 | 40 | 320 | CE-12 | 80 | yes | 0.814 | 2.54 | 5.6 |
| 10 | 40 | 320 | CE-21 | 240 | yes | 1.02 | 3.19 | 5.1 |
| 50 | 200 | 1600 | CE-01 | 400 | yes | 4.609 | 2.88 | 28.4 |
| 50 | 200 | 1600 | CE-08 | 1200 | yes | 4.668 | 2.92 | 28.5 |
| 50 | 200 | 1600 | CE-12 | 400 | yes | 5.089 | 3.18 | 27.9 |
| 50 | 200 | 1600 | CE-21 | 1200 | yes | 3.859 | 2.41 | 26.2 |
| 100 | 400 | 3200 | CE-01 | 800 | yes | 9.544 | 2.98 | 57.2 |
| 100 | 400 | 3200 | CE-08 | 2400 | yes | 4.273 | 1.34 | 56.9 |
| 100 | 400 | 3200 | CE-12 | 800 | yes | 4.833 | 1.51 | 55.8 |
| 100 | 400 | 3200 | CE-21 | 2400 | yes | 5.917 | 1.85 | 52.3 |
| 250 | 1000 | 8000 | CE-01 | 2000 | yes | 12.27 | 1.53 | 142.9 |
| 250 | 1000 | 8000 | CE-08 | 6000 | yes | 12.847 | 1.61 | 142.1 |
| 250 | 1000 | 8000 | CE-12 | 2000 | yes | 12.91 | 1.61 | 139.4 |
| 250 | 1000 | 8000 | CE-21 | 6000 | yes | 13.294 | 1.66 | 130.6 |

Drafting, drawing and checking take 0.72 s per label through the API (cycle-time run 20261209-142311). At that rate the largest change above (CE-08, 6000 labels) takes about 1.2 h of machine time in one process; it is not parallelised here.

Not shown: a real portfolio's variety (different facts per SKU), the database and the browser at this size, and parallel drafting.
