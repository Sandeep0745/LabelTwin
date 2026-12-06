# Step 2.3 evaluation freeze

Run from the repository root with the project Python. Freeze commands create new JSON files and print a SHA-256 pin. Record the pin separately before distributing forms or collecting outcomes. Keep provenance, raw inputs and the exact exported study database with the pin. A hash detects changes against the saved pin; it does not certify independence or the date of collection.

## Held-out comparisons

Run `python -m scripts.evaluation_freeze baseline study.json spec.json frozen.json` on an export before responses. The spec contains `sizes`, keyed by held-out family ID and then SKU, with numeric physical sizes in a consistent unit per family. Neighbours are consecutive **distinct ranked sizes**. Both directions and all artwork arms are frozen. The existing analysis also measures deterministic full-image similarity on rendered artwork.

Optionally include `dreamsim` with model_version, weights_hash, preprocessing, producer and a scores array of target_hash, alternative_hash and similarity. Supply a score for every required pair. Larger similarity means more alike. Optionally supply matched_pairs containing target_hash, alternative_hash, match_id and boolean flagged. Each match requires flagged and control pairs. Keep independently designed arm PDFs and designer provenance with the study freeze. The included synthetic run has adjacency scores only. A DreamSim claim requires external scores, and a matched P1 claim requires the actual preregistered pair set.

Run the existing evaluate command with `--baselines frozen.json --baseline-pin SHA256_PIN`. A pinned envelope must match the protocol in the export. New human capture protocols require the pin. Results describe eligible observations; the existing ranking comparison reports the model on the same rows as each external comparator.

## Requirement mapping

The supplied requirements-v1.json and its neighbouring PDFs cover the 14 obligation entries in the ten current curated rule files. Each positive fixture passed the project's verifier; removing the relevant content or dropping barcode production identifiers produced a blocking result. These are synthetic unit-label examples. An external reviewer still needs to judge the cited interpretation, exceptions and appropriate checks. This kit does not establish full coverage of every standard proposed in the v3 plan.

To prepare another kit, create records with id, authority, source_version, section, scope, text, test_id, constraint_options, positive and negative PDF paths. Preserve the source and effective date, exception, interpretation and basis metadata. Store relative PDF paths and keep the frozen file alongside the records. Use separate files for each reviewer.

```text
python -m scripts.evaluation_freeze mapping records.json frozen.json
python -m scripts.evaluation_freeze form frozen.json PIN R1 one.json
python -m scripts.evaluation_freeze form frozen.json PIN R2 two.json
python -m scripts.evaluation_freeze compare frozen.json PIN one.json two.json comparison.json
python -m scripts.evaluation_freeze compare frozen.json PIN one.json two.json final.json --decisions third.json
```

Give both raters the same source records and frozen artwork, and only their respective blank forms. They independently choose one constraint category per obligation and give a rationale. Kappa measures category agreement, not legal correctness. The third file contains reviewer, ratings_hash from the comparison and resolutions with id, constraint and rationale for each disagreement. Form creation and comparison verify the supplied PDF bytes. Undefined kappa is reported as null.

## Recall and MAUDE

Import a JSON array with event_id, source (recall or MAUDE), stratum and narrative. Use the recall event key or MAUDE report key. Supply an optional exclude_reason. Preserve the raw download and query provenance. Identical duplicate records collapse; conflicting narratives for a repeated key require reconciliation before freeze. The plan supplies queries, seed, recall_quotas by stratum and practice_count. The intended human protocol uses recall quotas totalling 200 and 20 practice items. All eligible MAUDE items are included. Practice items come from the remaining recall frame. No sampling with replacement occurs.

```text
python -m scripts.evaluation_freeze sample frame.json plan.json frozen.json
python -m scripts.evaluation_freeze extract frozen.json PIN practice practice.json
python -m scripts.evaluation_freeze extract frozen.json PIN cases cases.json
python -m scripts.recall_review form cases.json R1 --out one.json
```

Retain the counts, exclusions, duplicate keys and frame hash. Recall review proportions describe the selected sample; disproportionate quotas require weighting for a population estimate. The supplied synthetic recall freeze is a pipeline rehearsal.

## Rendered family benchmark

```text
python -m scripts.rendered_family_benchmark freeze release.zip plan.json --runs 20
python -m scripts.rendered_family_benchmark run release.zip plan.json --pin PIN --out results.json
```

The plan pins the release ZIP, selected six-SKU layout and run count. Each run remeasures rendered proofs as needed and executes the production geometry optimizer. Timing begins after loading the archive, with one warm-up and fresh measurement caches for each timed run. Compare the minimum reopened existing revisions with revising all five existing labels. Machine, CPU, raw durations, p50 and p95 are recorded. These timings exclude model inference, approvals, printing, network and reviewer time. The fixture tests one actual rendered family size; larger-shelf scaling requires additional benchmark inputs.
