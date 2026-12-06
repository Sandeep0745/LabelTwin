# Representative failures (T1, and T2 baseline misses)

POST-HOC addition (22 Nov). Selection is mechanical, in case-id order: every F miss, wrong-reason block and false alarm; then the first F-detected case of each fault class; then the first case of each class that the B1 artwork diff missed. Each JSON holds the expected outcome, F's verdict and findings, and B1's flag. Screenshots are renders of the artwork under test (`../screenshots/`), not captures of the app's UI.

| Case | Fault class | Why selected |
|---|---|---|
| `MR_CONDITIONAL:CVC-7020-15-3L:shelf:US-en#CONFLICT_FACT` | CONFLICT_FACT | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-15-3L:shelf:US-en#MISSING_OBLIGATION` | MISSING_OBLIGATION | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-15-3L:shelf:US-en#STALE_ARTWORK` | STALE_ARTWORK | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-15-3L:shelf:US-en#WRONG_FILE` | WRONG_FILE | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-15-3L:unit:US-en#MISSING_PI` | MISSING_PI | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-15-3L:unit:US-en#WRONG_MARKET` | WRONG_MARKET | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-1L:shelf:US-en#BAD_CHECK_DIGIT` | BAD_CHECK_DIGIT | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-1L:shelf:US-en#WRONG_SYMBOL` | WRONG_SYMBOL | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-1L:unit:US-en#VISUAL_CORRUPTION` | VISUAL_CORRUPTION | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-3L:shelf:US-en#HRI_MISMATCH` | HRI_MISMATCH | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-3L:shelf:US-en#UNKNOWN_FACT` | UNKNOWN_FACT | F detected (example for this fault class) |
| `MR_CONDITIONAL:CVC-7020-20-3L:unit:US-en#NON_GS1_BARCODE` | NON_GS1_BARCODE | F detected (example for this fault class) |
| `SHELF_LIFE_36:CVC-7020-15-3L:unit:EU-fr#WRONG_LANGUAGE` | WRONG_LANGUAGE | F detected (example for this fault class) |
| `SHELF_LIFE_36:CVC-7020-20-1L:unit:EU-de#WRONG_DI` | WRONG_DI | F detected (example for this fault class) |
| `STEADY:CVC-7020-15-3L:shelf:EU-en#CONFLICT_FACT` | CONFLICT_FACT | B1 artwork diff missed this fault (example) |
| `STEADY:CVC-7020-15-3L:unit:EU-en#UNKNOWN_FACT` | UNKNOWN_FACT | B1 artwork diff missed this fault (example) |

T2: see `t2_baseline_misses.md` (what each method missed, per event).
