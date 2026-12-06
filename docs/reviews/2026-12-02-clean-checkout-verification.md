# Clean-checkout verification, 2 December 2026

Implementation commit `1e04ae40a3a949d5704971fd3906014113a58f03` passed the complete suite in a fresh local clone on Windows. Git reported a clean checkout before and after verification.

The SQLite database was created in the clone, migrated through revision 0008 and seeded with 2 product families, 6 SKUs and 48 label variants. Frontend dependencies were installed from the committed npm lockfile using the local package cache. The TypeScript and Vite production build passed. Python dependencies, Playwright Core and Chrome were already installed on the host. Python package and API root paths were checked against the clone before execution.

With `LABELTWIN_BROWSER_TEST=1`, pytest reported **388 passed, 0 failed, 0 errors, 0 skipped** in 533.85 seconds. The single warning was a Starlette test-client deprecation. The JUnit report includes `test_two_product_browser_release`. The earlier working-tree total of 390 included two tests for a separate independent-challenge validator change that was excluded from this implementation commit.

| Browser acceptance check | Observed result |
|---|---|
| Enable lot tracking for WR-83-S | 8 of 16 labels affected |
| Request release before approval | All 8 requests returned HTTP 409 with GATE_BLOCKED |
| Approve and release | All 8 revisions released after separate RA and QA decisions. The eighth closed the change. |
| Download and verify evidence | All 8 packs passed integrity checks and contained the change ID, revision audit reference and both approval roles |

The browser test used its own temporary seeded database and artifact store. [Browser assertions](../../scripts/check_browser_release.cjs) and [evidence-pack checks](../../tests/integration/test_browser_release.py).
