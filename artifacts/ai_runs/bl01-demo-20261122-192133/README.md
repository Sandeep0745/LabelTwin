# BL-01: what did AI actually do? (review fix 3, ADR-023)

Written offline by `scripts/demo_bl01.py` on a temporary database. The model response is a
**RECORDED LIVE OUTPUT** from the POST-HOC run `20261122-190941-2126766+dirty-live-gemini-2.5-flash-blinded_v1-POSTHOC` (sha256 aafb023e44b4c7c1ec063c2ffd7886bb192779d3aa8830e47c4c63c1a69243d6); it was
replayed, not requested again. The RA and QA steps were **scripted demo users**, not a person.

| Step | File | What it shows |
|---|---|---|
| Source | `1_source_passage.txt` | MDR Annex I 23.2(c), exact characters the model quoted |
| Model | `2_model_response.txt` | Gemini's JSON: ADD manufacturer name and address for EU labels |
| Gates | `3_gates.json` | schema, evidence, DSL, scope, facts and counterexample checks: NEEDS_REVIEW |
| Reviewer | `4_reviewer_decision.json` | RA accepted; still only an incomplete draft, nothing active |
| Rule review | `5_reviewed_rule.yaml` | edits with reasons; content sha256:3c8e28de13acd4585434beacdec0ee22368d83a812e06dbd3acb837ce2f0f7f8; ai_provisional (H-7) |
| Impact | `6_impact.json` | rule_add change: 24 EU labels gain MANUFACTURER_NAME and MANUFACTURER_ADDRESS |
| Artwork | `7_redline.json`, `7_redline.png`, `8_artwork_after.png` | CVC-7020-15-3L:unit:EU-de: added MANUFACTURER_ADDRESS, MANUFACTURER_NAME |
| Release | `9_release_and_trace.json` | verified, RA + QA signed, released; trace back to the source |

Limits: one case; the cases were written by the system's author (H-6); the rule review is AI
provisional (H-7); the run that produced the response was POST-HOC (prompt changed after seeing
the pre-registered run's outputs, benchmark.md §12.1).
