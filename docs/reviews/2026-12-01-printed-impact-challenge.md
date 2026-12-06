# Printed change-impact evaluation, 1 December 2026

Across 64 variant decisions, the working engine identified all 12 changed labels and correctly cleared the remaining 52. The pre-fix engine identified 10 of 12 and correctly cleared the same 52.

| Change | Changed PDFs / decisions | Pre-fix engine | Working engine | Artwork evidence |
|---|---:|---:|---:|---|
| Enable lot tracking on WR-83-S | 8/16 | 6/8 | 8/8 | Two US barcodes gained batch/lot field (10). Six EU labels gained the same barcode field plus a visible LOT symbol and adjacent batch text. Both packaging levels were affected. All eight long-ruler PDFs remained identical. |
| Replace the shelf GTIN on CVC-7020-20-3L | 4/32 | 4/4 | 4/4 | Four shelf labels changed barcode field (01) from 10614141702043 to 10614141987426. All other barcode fields matched. Unit pouches and other SKUs retained identical PDFs. |
| Extend WR-83-L shelf life from 18 to 30 months with expiry printing disabled | 0/16 | 0 flagged | 0 flagged | All 16 PDFs remained byte-identical, including the eight long-ruler variants whose source fact changed. |

**Explanation scoring.** For all 12 detections, the working engine returned exactly the frozen set of changed printed fields and their old and new values. The older engine reported creation of the LOT requirement for the six EU labels and a changed UDI value for the four catheter labels. Its output lacked the field-by-field printed deltas. The two US lot labels were the only detection misses.

**Method.** The exact SKU selections, input values, expected variant IDs and field differences were saved before executing either version. Each version simulated the same three changes against the same revision C fixtures and effective date. The runner rendered every variant before and after each change, compared PDF bytes, decoded the actual DataMatrix from the image, checked it against the human-readable barcode text from the PDF, and read symbol patterns from rendered pixels. It checked printed field differences independently of the simulation response. The two engine versions produced identical corresponding PDF hashes for every case.

The pre-fix code came from commit `747aaa9f28b2c5eed427b50def1eed9ccd7a4a02`; the fixed code came from the working tree. The results include both source fingerprints and hashes of the shared input files. The [frozen cases](../../tests/fixtures/printed_impact_challenge/cases.json) have SHA-256 `819a7f16f176800b837f5310632efbc14d6528a8ecebf427d6f7cec320b9ab26`. The [per-variant results](2026-12-01-printed-impact-challenge.json) contain the detected labels, artwork hashes, decoded field changes and reported reasons.

These developer-authored cases use the existing synthetic catheter and reconstructed ruler families. The 64 decisions arise from three changes across related variants. The results measure these scenarios only and are separate from the earlier held-out benchmark.

## Replay

From the repository root in PowerShell:

```powershell
.\.venv\Scripts\python.exe scripts/check_printed_impact.py
```

Use `--output <new-file.json>` to retain another detailed comparison. The runner loads the historical source in a temporary directory and preserves existing result files.
