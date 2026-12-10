# New UDI-DI check on the 22 frozen change events

Run 2026-12-09T23:55:16+00:00. Compared with the expectation written by hand from MDR Annex VI Part C 3.9 before the check existed (`data/udi_di/expected_v1.yaml`): **22 of 22 events match**.

| Event | Pairs flagged | Status | Expected | Match |
|---|---|---|---|---|
| CE-01 | 0 | - | none | yes |
| CE-02 | 0 | - | none | yes |
| CE-03 | 0 | - | none | yes |
| CE-04 | 0 | - | none | yes |
| CE-05 | 0 | - | none | yes |
| CE-06 | 0 | - | none | yes |
| CE-07 | 0 | - | none | yes |
| CE-08 | 8 | REVIEW_REQUIRED | REVIEW_REQUIRED | yes |
| CE-09 | 8 | NEW_UDI_DI_REQUIRED | NEW_UDI_DI_REQUIRED | yes |
| CE-10 | 8 | NEW_UDI_DI_REQUIRED | NEW_UDI_DI_REQUIRED | yes |
| CE-11 | 0 | - | none | yes |
| CE-12 | 0 | - | none | yes |
| CE-13 | 0 | - | none | yes |
| CE-14 | 0 | - | none | yes |
| CE-15 | 0 | - | none | yes |
| CE-16 | 0 | - | none | yes |
| CE-17 | 0 | - | none | yes |
| CE-18 | 0 | - | none | yes |
| CE-19 | 8 | UNKNOWN | UNKNOWN | yes |
| CE-20 | 0 | - | none | yes |
| CE-21 | 0 | - | none | yes |
| CE-22 | 0 | - | none | yes |

Pairs = (SKU, pack level); the family has 4 SKUs x 2 pack levels = 8. The key was written by the AI assistant that also wrote the check, so a match shows the check does what the key says, not that the key is right. Not reviewed by a regulatory professional.
