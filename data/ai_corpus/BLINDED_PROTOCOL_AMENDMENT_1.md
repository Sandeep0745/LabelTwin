# Blinded AODCL cases v1: protocol amendment 1 (before any live model call)

**Date:** 23 Nov 2026 · **Decided by:** the user (chose "Option A: fix prompt") · **Written by:** Claude

## What changed

The run protocol in `blinded_v1.yaml` says "prompt aodcl-prompt-1 unchanged". The live run will use
**aodcl-prompt-2** instead.

## Why

While building the runner, an offline check of the exact BL-01 prompt showed that prompt-1:

- named the answer schema (`aodcl-candidate-1`) but never gave its fields (`candidate_id`,
  `retrieved_spans`, `quoted_text`, `fixture_proposals`, `source_snapshot_sha256`, ...);
- never listed the product's fact keys, although the facts gate rejects any key not in the list.

prompt-1 had only ever been exercised by hand-written fixtures, never by a model. A live model
could not have produced a valid candidate. Every case would most likely have been rejected at the
schema gate, so the 6 "no proposal" cases would have scored correct for the wrong reason.

## What prompt-2 adds

- The JSON schema of the answer, generated from `CandidateObligation` so it cannot drift.
- The product's fact keys with their value types only (no product values).
- How to fill `source_snapshot_sha256` and span offsets, and an instruction to abstain when the
  obligation needs a fact that is not listed.

## What did not change

- `blinded_v1.yaml` is byte-for-byte unchanged. It still matches the hash in `BLINDED_FROZEN.json`,
  which the runner checks before every run.
- The cases, the expected outcomes and the scoring rules are unchanged.
- The pipeline gates and their order are unchanged.

## Timing

No live call had been made on any case, and no model output had been seen, when this amendment
was written and committed. The first live run is therefore still pre-registered, not POST-HOC.
Any later change to the prompt, the gates or the cases after outputs have been seen makes the
runs that follow POST-HOC.
