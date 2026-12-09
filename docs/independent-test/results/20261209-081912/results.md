# Outside reader check: results

**This is not an independent test of the app.** An AI assistant that helped to build the app chose the 12 labels and their mistakes. Independent are only the readers marked 'outside' and the mistakes they made up. Small numbers: raw counts, no percentages.

Locked 2026-12-08T05:50:40+00:00, scored 2026-12-09T08:19:12+00:00. App changed since the lock: **YES: say so when you quote this**.

| Who | Mistakes found | Right item named | Correct labels called wrong | Sent to review | No answer |
|---|---|---|---|---|---|
| App | 7/8 | 7/8 | 0/4 | 1 | 0 |
| Reader 1 (outside; BTech CSE student; 26 min) | 7/8 | 7/8 | 0/4 | 0 | 0 |
| Reader 2 (outside; Pharmacy / medical store; 35 min) | 7/8 | 7/8 | 0/4 | 0 | 0 |
| Reader 3 (outside; Small business; 24 min) | 4/8 | 4/8 | 0/4 | 0 | 0 |
| Reader 4 (outside; Retired school teacher; 22 min) | 5/8 | 5/8 | 0/4 | 0 | 0 |

## Label by label

| Label | Truth | App | Reader 1 | Reader 2 | Reader 3 | Reader 4 |
|---|---|---|---|---|---|---|
| L01 | Wrong lot beside the LOT symbol | WRONG (SYMBOL_MISSING LOT_NUMBER) | WRONG LOT_NUMBER | WRONG LOT_NUMBER | WRONG LOT_NUMBER | OK |
| L02 | Correct label | OK | OK | OK | OK | OK |
| L03 | Says 'Re-use' instead of 'Do not re-use' | WRONG (TEXT_MISSING SINGLE_USE_STATEMENT) | WRONG SINGLE_USE_STATEMENT | WRONG SINGLE_USE_STATEMENT | WRONG SINGLE_USE_STATEMENT | WRONG SINGLE_USE_STATEMENT |
| L04 | MR Conditional picture on an MR Unsafe device | WRONG (SYMBOL_MISSING MR_UNSAFE_SYMBOL, UNEXPECTED_CONTENT MR_CONDITIONAL) | WRONG MR_UNSAFE_SYMBOL | WRONG MR_UNSAFE_SYMBOL | OK | OK |
| L05 | Correct label | OK | OK | OK | OK | OK |
| L06 | Use-by date one year too late | WRONG (SYMBOL_MISSING USE_BY_DATE) | WRONG USE_BY_DATE | WRONG USE_BY_DATE | WRONG USE_BY_DATE | WRONG USE_BY_DATE |
| L07 | Wrong catheter length in the header | REVIEW (TEXT_ALTERED DEVICE_IDENTIFICATION) | WRONG DEVICE_IDENTIFICATION | OK | OK | WRONG DEVICE_IDENTIFICATION |
| L08 | Correct label | OK | OK | OK | OK | OK |
| L09 | Product number of the 1-lumen box | WRONG (UDI_DI_MISMATCH UDI_DI) | OK | WRONG UDI_DI | WRONG UDI_DI | WRONG UDI_DI |
| L10 | German text on a French label | WRONG (TEXT_MISSING STERILE_INDICATION, SYMBOL_MISSING STERILE_INDICATION) | WRONG STERILE_INDICATION | WRONG STERILE_INDICATION | OK | OK |
| L11 | Correct label | OK | OK | OK | OK | OK |
| L12 | Prescription statement missing | WRONG (TEXT_MISSING RX_STATEMENT) | WRONG RX_STATEMENT | WRONG RX_STATEMENT | OK | WRONG RX_STATEMENT |

## Mistakes made up by the readers

| Reader | Label | Item | Printed instead | App |
|---|---|---|---|---|
| 1 | L02 | ? | PRINT: DEMO-LOT-999 | not usable: needs exactly one item number from that label |
| 1 | L08 | USE_BY_DATE | REMOVE | WRONG |
| 2 | L05 | USE_BY_DATE | PRINT: 2025-01-01 | WRONG |
| 2 | L11 | SINGLE_USE_STATEMENT | REMOVE | WRONG |
| 3 | L02 | DEVICE_IDENTIFICATION | PRINT: CentraLine Demo CVC 9 Fr | REVIEW |
| 3 | L05 | STERILE_INDICATION | REMOVE | WRONG |
| 4 | L08 | LOT_NUMBER | PRINT: DEMO-LOT-088 | WRONG |
| 4 | L11 | USE_BY_DATE | PRINT: 2031-12-31 | WRONG |
