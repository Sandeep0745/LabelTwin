# Hackathon prototype readiness, 1 December 2026

**Engineering assessment: 88/100.** The case study names seven judging criteria without weights. The weights below are my assessment of a prototype entry. Team-name placeholders and video are excluded.

| Case-study criterion | Score | Evidence and limit |
|---|---:|---|
| Understanding of the labeling problem | 9/10 | The process map and failure-mode analysis connect manual work to specific labeling errors. The team assigned the risk scores. |
| Regulatory and compliance awareness | 12/15 | Rules link to source clauses, unresolved checks go to review, and two roles sign each release. Rule coverage is selective and several symbol references still await verification. |
| Innovation in AI-assisted label design | 12/15 | A recorded AI-proposed rule can be reviewed and carried into artwork. Independent evidence for generating safe content across new device families is limited. |
| AI and automation platform | 13/15 | The platform compiles facts, renders packaging variants, verifies artwork and routes approvals. The browser release test exercised deterministic automation. Evidence for the AI component comes from separate runs. |
| End-to-end coverage | 14/15 | The browser run went from a product change through eight releases and evidence downloads. Line-side verification has separate simulated evidence. Production deployment and ERP/PLM integration remain open. |
| Accuracy and validation | 15/16 | The fresh impact challenge got 64/64 variant decisions across three related scenarios. The historical held-out artwork benchmark records a missed defect. In the small timing study the manual and assisted means were both 12 minutes. |
| Traceability and auditability | 13/14 | Each downloaded pack passed integrity checks and contained the originating change, revision audit excerpt and RA and QA approvals. Signatures were exercised with demo accounts. |


## What a judge can reproduce

In Impact Workspace select WR-83, SKU WR-83-S, and the lot-tracking fact. Set it to true, simulate, commit and draft. Starting from revision C gives eight affected variants out of sixteen. On US labels the barcode gains batch field (10). EU labels also gain a LOT symbol and printed batch text. Open a generated Studio link, inspect the artwork, verify the revision, then open Review & Evidence. A verified pending revision shows a blocked gate. After RA and QA approval, release the revision and download its evidence pack. Completing the eighth release closes the change. Use a fresh demo for a replay because the app retains committed changes.

| Evidence level | What was checked |
|---|---|
| Browser, live local API and isolated database | Switched WR-83 → CVC-7020 → WR-83. Confirmed SKU options, posted product ID and returned variants on each switch. Opened eight rendered artworks, verified eight revisions, signed as separate users, released all eight and downloaded their evidence packs. |
| Artifact and API checks | Verified the downloaded ZIPs, change IDs, revision audit references and both approval roles. The earlier independent artwork check decoded barcode pixels and checked LOT artwork. The separate release API test checked retention of earlier PDFs and unchanged variants. |
| Separate project evidence | The deck links the process map, AI run, frozen benchmark and simulated manufacturing check. Each has a different evaluation scope. |
| Open outcome | Demonstrated reduction in reviewer time and cost. The two assisted sessions took 11 and 13 minutes. Both manual sessions took 12 minutes. |

## Regression replay

Build the frontend with `npm --prefix apps/web run build`. Run `python -m pytest tests/integration/test_browser_release.py` with `LABELTWIN_BROWSER_TEST=1`. The test uses Node, Playwright Core and Chromium. Set `PLAYWRIGHT_CORE_PATH` to the installed package location if it is outside Node's module search path and `CHROME_EXECUTABLE` to the browser executable if using system Chrome. The test creates a temporary database, artifact store and loopback server. Fresh CLI seeds include both products. Existing catheter-only demos can add WR-83 with `python scripts/seed_demo.py --add-ruler`.

[Browser regression](../../tests/integration/test_browser_release.py) · [Release API regression](../../tests/integration/test_wr83_release.py) · [Fresh artwork challenge](2026-12-01-printed-impact-challenge.md) · [Timing results](../../artifacts/timing_study/20261201-103831/results.md) · [Deck evidence map](../deck/README.md)

## Verification completed 2 December 2026

The full test suite passed all 390 tests with the browser regression enabled. The single warning concerned a deprecated FastAPI test-client dependency. A separate Chromium replay on the final frontend build also passed. The test confirmed that Label Studio showed the selected ruler variant and that all eight premature release requests returned HTTP 409 with GATE_BLOCKED. The frontend production build, frontend lint, changed Python file lint and backend type checks passed.
