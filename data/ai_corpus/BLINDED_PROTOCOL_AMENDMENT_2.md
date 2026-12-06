# Blinded AODCL cases v1: amendment 2 (POST-HOC, after the first live run)

**Date:** 23 Nov 2026 · **Decided by:** the user ("Commit, then post-hoc") · **Written by:** Claude

## Status: POST-HOC

This change was made **after** seeing the outputs of the pre-registered run
`20261122-190517-c171902-live-gemini-2.5-flash-blinded_v1` (7/10, benchmark.md §12). Every run with
this prompt is labelled POST-HOC and reported beside that run. It never replaces it.

## What changed: aodcl-prompt-2 to aodcl-prompt-3

1. **DSL examples.** Three valid and two invalid applicability examples, plus the rule that "fact"
   and "context" take a name, never a nested object. Reason: BL-02 and BL-04 wrote
   `{"context": {"market": "EU"}}` and were rejected by the DSL gate.
2. **Product-scope note.** Every product in the system is a medical device in the market named by
   the context, so an obligation for every device's label in a market needs only the market
   condition. Reason: BL-01 abstained because there was no "is medical device" fact.

Both are general instructions. Neither names a case, a clause or an expected answer.

## What did not change

- `blinded_v1.yaml` (cases, expected outcomes, scoring) is byte-for-byte unchanged; the runner
  checks its frozen hash.
- The gates and their order are unchanged.
- The model (`gemini-2.5-flash`) and temperature 0 are unchanged.
- **All 10 cases are rerun once**, not only the three misses, so the "no proposal" cases are
  re-tested under the new prompt too. No case is rerun to pick a better output.

## Known risk, stated before the run

The scope note could make the model more willing to propose. If it causes an unsupported proposal
to pass in an insufficient or irrelevant case, that is reported as the most serious error.
