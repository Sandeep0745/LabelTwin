# Printed artwork and change-impact baseline

On 1 December 2026, four regression cases ran against the local LabelTwin working tree based on
commit `747aaa9`. Each case started with a freshly seeded test database at product revision C.
The tests submit a fact change through `POST /api/v1/changes/simulate` as a demo engineer, with
an effective date of 25 November 2026. Separately, they use the label drafting service to render
every variant before and after the submitted change, including variants omitted by simulation.

| Input change | Variants tested | Expected affected | PDFs changed | API flagged | Result |
|---|---:|---:|---:|---:|---|
| CVC, all SKUs, expiry true → false | 32 | 32 | 32 | 0 | Missed all 32 |
| CVC, all SKUs, expiry true → true | 32 | 0 | 0 | 0 | Passed |
| WR-83, long ruler only, change printed name | 16 | 8 | 8 | 0 | Missed all 8 long-ruler variants |
| WR-83, long ruler only, resubmit existing name | 16 | 0 | 0 | 0 | Passed |

## Which labels changed

Expected IDs were specified before this run from the case inputs. An ID consists of
`SKU:pack:market-language`. Each affected SKU below includes both `unit` and `shelf` and
each of `US-en`, `EU-en`, `EU-de` and `EU-fr`.

- **Expiry removal (D-005).** All eight combinations for each of `CVC-7020-15-1L`,
  `CVC-7020-15-3L`, `CVC-7020-20-1L` and `CVC-7020-20-3L`. All 32 printed barcodes
  lost GS1 field (17) with value 281130. The tests decoded each barcode from the rendered image,
  checked that all other barcode fields matched, and read the accompanying text from the PDF.
- **Ruler rename (D-004).** All eight combinations for `WR-83-L`. The PDF header changed from
  “FieldScale Long Ruler” to “FieldScale Long Measure” and retained catalogue number `WR83L`.
  All eight `WR-83-S` PDFs remained byte-identical. The reconstructed fixture follows the
  [CN03 review record](2026-11-28-wr83-second-family-reviewer-variation.md) for SKU IDs, variant
  coverage and the kind of change. Product names, catalogue numbers, GTINs, other facts and
  baseline label contents are synthetic. Original WR-83 inputs were unavailable.
- **No-change controls.** Both expected ID sets were empty. Every before-and-after PDF pair was
  byte-identical. The API returned an empty affected list in all four cases and classified every
  tested variant as unaffected.

## Reproduce

From the repository root in PowerShell, run

```powershell
.\.venv\Scripts\python.exe -m pytest -v --tb=short tests/integration/test_printed_change_impact.py
```

The baseline result is **two failed, two passed**. Each failure occurs at the affected-ID
assertion after the artwork checks pass. These are ordinary failing tests so a subsequent fix
can turn them green without editing the expectations. This is a developer regression baseline
for previously identified misses. It is separate from the historical held-out benchmark.
