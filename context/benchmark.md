# LabelTwin — Benchmark & Evaluation Protocol

> Operationalizes PROJECT.md §7 and §7.9. **Measured held-out run: `20261122-ccbe61b-20261122-heldout`** (Phase 7, from the
> frozen commit ccbe61b; reproduced byte-for-byte by `20261122-ccbe61b-20261122-heldout-rerun2`). Results: §10. Every result
> cites its run ID. Targets are targets, never results.

Related: [phasewise_roadmap.md](phasewise_roadmap.md) (Phases 5 and 7) ·
[performance_review.md](performance_review.md) (latency/T5) · [requirement.md](../requirement.md)

---

## 1. Primary claim (pre-declared, falsifiable)

> On held-out change events that create previously absent obligations, the full compiler (F) finds
> more true **newly unmet (variant, element)** pairs than a fair where-used baseline (B2), on the same
> inputs and the same independent oracle.

**Primary comparison:** B2 vs F on *newly unmet obligations* (PROJECT.md §7.4). Every other class
and metric is reported too, including where baselines do well and where F fails.

**Stop/pivot rule (PROJECT.md §11, §16.6 Q28):** if a strong, fair baseline matches F's omission
recall at lower cost, we do not claim novel omission detection. We pivot the pitch to provenance,
versioning, release control and determinism.

## 2. Oracle independence (the biggest credibility risk)

| Rule | How |
|---|---|
| The oracle author ≠ the compiler author | Expected impacts written by Dev B (a human) from source descriptions, product snapshots and an applicability matrix. **Claude must not generate expected outcomes by running, reading or imitating compiler output** (requirement.md M-9, decision pending) |
| Oracle frozen first | `oracle.csv` hash recorded in the manifest **before** the first held-out run |
| Faults injected after rendering | Separate deterministic mutation script with a recorded seed; it never edits the verifier |
| Discrepancies logged, not hidden | `(test_id, expected, actual, root_cause, adjudication, amended: test/oracle/impl)` |
| Disclosure | If no external RA reviewed anything: state "No external RA verification" |

### Frozen answer keys

| File | Events | Splits | SHA-256 | Frozen | Author |
|---|---|---|---|---|---|
| `data/oracle_manifests/change_events_v1.yaml` | 22 | 1 demo, 1 dev, 20 held-out | `sha256:d934f9a55dea36e6f59028d74b2be36b4d5958d1c3fc39ea5dc284a59d365195` | 21 Nov 2026, in a git commit made **before any compiler code existed** | Claude (ADR-015); human spot-check pending (H-2) |
| `data/oracle_manifests/scenario_demo_b.yaml` | 1 (Demo B) | demo | `sha256:1721b642e147caaebea19e949e69419651f17beb87c437299af255f6733096cc` | 22 Nov 2026, commit c6c4eb6, **before any Demo B code ran** | Claude (ADR-015); human spot-check pending (H-2) |

**Discrepancy log:** [`data/oracle_manifests/discrepancies.yaml`](../data/oracle_manifests/discrepancies.yaml).
D-001 (resolved by the user, 22 Nov: keep the generous B2): the Demo B key says where-used flags 0,
but B2 as built in Phase 2 also follows each element's recorded rule links (`justified_by`), so it
flags UDI_DI on the 8 US variants. D-002 (resolved): the Demo B key's comment and `also_expected.impacted_variants` say 16
US variants; the correct count is 8 (4 SKUs × 2 packs × 1 language). The scored selector-based
expectations were right (0 disagreements).

**Split rule as applied (user decision, 22 Nov):** there is only one synthetic product family, so
the held-out T2 items are held-out **events** (different changes, never the demo scenarios), and T1
splits whole **SKUs** (dev = CVC-7020-15-1L; held-out = the other three). Every slide must say that
all data comes from one synthetic family.

`tests/contracts/test_oracle_manifest.py` fails if the file changes; a correction means a new
version file plus a discrepancy-log entry, never an in-place edit. Phase 2 unit tests may use only
the demo and dev events; held-out events are scored in Phases 5 and 7.

## 3. Baselines (input contracts fixed before results)

| ID | Baseline | May use | May not use |
|---|---|---|---|
| B0 | Manual checklist (optional, timed) | Same scenarios, printed rules | Compiler output |
| B1 | Old/new artwork diff | Previous approved artwork + new artwork (text-layer diff + pixel diff). **As built (T1):** each candidate vs the variant's last approved (steady-state) artwork; flags any text or pixel difference | Rules |
| **B2** | **Where-used** | Existing label elements, each element's recorded links to product attributes (`element → attribute keys` as stored on the old label), change event (which attributes changed). **It also follows each element's recorded rule links (`justified_by`) for rule-version changes** (as built in Phase 2; kept by user decision, D-001): more generous to the baseline | Rules, compiler. **If it starts deriving new rule-driven obligations, call it "enhanced", not where-used** |
| B3 | Rules-only on present fields | Rules evaluated **only** against elements already on the label. **As built (22 Nov, POST-HOC, user decision):** for each existing element, the rules it cites (`justified_by`) are re-evaluated on the facts before and after the change; the element is flagged if it stops being required, its value or its set of requiring rule versions changes, or a cited rule becomes unevaluable (`evaluation/baselines.py`; a test proves it never calls the compiler or closure) | Full recompile / closure; any rule no existing element cites |
| B4 | LLM-only (optional, P1) | Same source snippets and context, pinned model, same retry budget | Compiler output |
| F | Full LabelTwin | Everything in the frozen inputs | Oracle |

Ablations: `minus_unmet`, `minus_orphan`, `minus_justification_drift`, `minus_barcode_decode`,
`minus_ai_proposer` (P1).

## 4. Datasets and fault classes

| Set | P0 minimum | P1 target | Status |
|---|---|---|---|
| Label artifacts | ≥120 (≥40 clean) | 300 (≥100 clean) | **BUILT: 328 (72 clean)**; dev 82, held-out 246 |
| Seeded fault instances | ≥160 over ≥8 classes | ~600 over 10 classes | **BUILT: 256 over 14 classes** (min 11 per class; STALE_ARTWORK 40) |
| Change events with independent expected effects | ≥20 | ~60 (40 product + 20 rule) | **BUILT: 22 + Demo B** (frozen keys above) |
| AI tasks (AODCL) | 2 passages + 4 fixtures + 6 probes | 20 tasks, ≥3 source clusters | NOT BUILT |

**Fault classes** (PROJECT.md §7.3): clean · missing obligation · wrong UDI (HRI≠barcode, bad check
digit, DI mismatch) · wrong symbol · outdated rule content · wrong language/glossary · conflicting
attributes · wrong revision/hash · wrong market · visual corruption · unknown rule/source.

**Splits:** group by underlying product family/source device so that related pack/language variants
stay in one split. Use dev / validation / held-out. **The demo family and demo scenarios are never
held-out test items.** *As applied: see the split rule above (one family only, disclosed).*

**T1 design (`packages/labeltwin/evaluation/t1_defects.py`).** Three label contexts: STEADY (current
facts), SHELF_LIFE_36 (shelf life 24 → 36 months; not an answer-key event) and MR_CONDITIONAL (equals
the Demo A state; disclosed). Clean labels are LabelTwin's own renders, so **T1 measures the verifier,
not authoring** (T2 measures authoring-side impact against the hand-written key). Expected outcomes
come from the fault injector: every fault must block, every clean label must not. Each label that
a change altered always gets a STALE_ARTWORK case plus 3 other faults drawn with a per-label RNG
seeded by (seed, label id), so the dataset does not depend on which split is generated. F runs
content checks only (no artifact-hash check). The injector and the verifier have the same author
(Claude): perfect T1 scores mean "the verifier catches the faults we thought of", nothing more.

Fault classes (PROJECT.md §7.3 → T1): missing obligation → MISSING_OBLIGATION; wrong UDI →
BAD_CHECK_DIGIT, WRONG_DI, MISSING_PI, NON_GS1_BARCODE, HRI_MISMATCH; wrong symbol → WRONG_SYMBOL;
wrong language → WRONG_LANGUAGE; visual corruption → VISUAL_CORRUPTION; outdated content →
STALE_ARTWORK; wrong market → WRONG_MARKET; wrong revision/hash → WRONG_FILE; unknown input →
UNKNOWN_FACT; conflicting attributes → CONFLICT_FACT. Not covered: "unknown rule/source"
(a rule with no verified source cannot become ACTIVE, so it never reaches a label).

## 5. Suites

| Suite | What | Phase | Status |
|---|---|---|---|
| T1 Defects | Clean + seeded faults; per-class precision/recall; critical misses | 5, 7 | dev self-test run (`20261122-c6c4eb6+dirty.045040-20261122-dev`); held-out NOT RUN |
| **T2 Change impact** | ≥20 adjudicated changes; all closure classes vs B2 (B1 does not apply before new artwork exists) | 5, 7 | dev self-test run (CE-02 only); Demo B acceptance test; held-out NOT RUN |
| T3 AI proposal | AODCL A0–A4 (PROJECT.md §7.9) | 6 | **NOT RUN** (no model output exists). Pipeline gates tested offline on 13 hand-written cases (raw: 13/13 reached their expected decision); this is engineering feasibility, not AI performance |
| T4 Governance negatives | Every gate condition, roles, stale hashes, ledger tamper | 4 | Run as the pytest suite (Phase 4: 28 core + 27 API tests, all pass); not yet a harness run with its own run ID |
| T5 Determinism + latency | Repeat hashes; p50/p95 (see performance_review.md) | 2–8 | Repeat hashes in the harness (dev); latency in performance_review.md |
| T6 Reviewer study | Optional, exploratory, disclosed | stretch | NOT PLANNED |

## 6. Metrics (with exact denominators)

| Metric | Numerator / denominator |
|---|---|
| **Unmet impact recall** (primary) | correctly flagged newly unmet pairs / all oracle newly unmet pairs |
| Impact precision | correct impact items / all impact items flagged |
| Critical fault recall | blocked critical fault instances / injected critical faults |
| Label-level blocking recall | defective labels with ≥1 blocking finding / labels requiring a block |
| False alarm rate | clean labels wrongly blocked / clean labels |
| Abstention rate | cases routed to a human / cases evaluated |
| Trace completeness | released substantive elements with a full chain / released substantive elements |
| Governance prevention | invalid release attempts denied / invalid attempts tested (target: all) |
| Determinism | identical content hashes / repeat attempts |

**Statistics:** report raw x/n first. Wilson 95% CI per class. Cluster bootstrap by product/label
where faults cluster. **As built (22 Nov, POST-HOC):** `cluster_ci.json` per run: percentile
cluster bootstrap (2,000 resamples, seeded by the run seed), clusters = the clean base label for
T1 and the change event for T2; fewer than 5 clusters → no interval, the effective n is reported;
all-or-none results → Wilson with each cluster as one unit (a bootstrap would claim certainty). With 0 misses in n independent critical cases, report the rough upper bound
≈3/n, never "0% miss rate". With only P0-minimum AI cases, report raw cases with no percentages.

## 7. Output layout (per run; never overwrite)

```text
artifacts/evaluation/<run_id>/
  frozen_manifest.json  manifest.sha256  oracle.csv  source_snapshots.json
  predictions_full.csv  predictions_where_used.csv  predictions_artwork_diff.csv  ablation_predictions.csv
  confusion_by_fault_class.csv  change_impact_by_class.csv  timings.csv  ci_summary.json
  error_analysis.md  representative_failures/  screenshots/
```

**As built (Phase 5):** `oracle.csv` and `predictions_full.csv` are split per suite
(`oracle_t1.csv`, `oracle_t2.csv`, `predictions_full_t1.csv`, `predictions_full_t2.csv`); input
hashes live in `frozen_manifest.json` (no separate `source_snapshots.json`); `run_info.json` holds
the run ID, commit and start time. **Since 22 Nov (POST-HOC):** `predictions_rules_present.csv`
(B3), `cluster_ci.json`, `representative_failures/` (every F miss, wrong-reason block and false
alarm, then one F-detected and one B1-missed case per fault class, as JSON; plus
`t2_baseline_misses.md`) and `screenshots/` (100 dpi renders of those artworks, not UI captures). Run with `python scripts/dev.py eval`; the script refuses the held-out split.

**Committed (22 Nov, user decision):** every run folder is in git (commit b3b6443), stored verbatim
(`.gitattributes` `-text`) so each `manifest.sha256` verifies after checkout. The longest path is 160
characters: on Windows, clone into a folder whose path is under ~95 characters, or run
`git config --global core.longpaths true` first.

`run_id = <YYYYMMDD>-<short commit or "nogit">[+dirty.<HHMMSS>]-<seed>-<split>`. Every slide number cites run ID, date,
denominator, snapshot hash and commit.

## 8. Results ledger

| Run ID | Date | Suite | Split | Key result (x/n, CI) | Notes |
|---|---|---|---|---|---|
| `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2` | 22 Nov | T1, T2, T4, T5 + B3 + cluster CIs | held-out | **POST-HOC extras, corrected intervals** (§11). Same as the row below except `cluster_ci.json`: intervals are now the wider of the cluster bootstrap and Wilson with clusters as units (the bootstrap alone under-covered with rare events) | Commit b9b5ac8. Only `cluster_ci.json` differs from the run below |
| `20261122-786d1ea-20261122-heldout-POSTHOC-extras` | 22 Nov | T1, T2, T4, T5 + B3 + cluster CIs | held-out | **POST-HOC extras** (user decision, after the freeze; §11). B3 existing-element recall 340/352, variant recall 234/262, newly unmet 0/4. Its cluster intervals that are not all-or-none are **superseded** by the row above (too narrow) | Commit 786d1ea. All 12 earlier output files byte-identical to the D-003 POST-HOC run; ci_summary.json only gained B3 keys |
| `20261122-ccbe61b-20261122-heldout` | 22 Nov | T1, T2, T4, T5 + ablations | **held-out** | **Pre-registered measured run (see §10).** T1 F blocked 191/192 (0.971–0.999), 1 miss logged as D-003; false alarms 0/54 (≤0.066). T2: 0 disagreements with the frozen key over 20 events; newly unmet F 4/4 vs B2 0/4 (one event, CE-16); variants F 262/262 vs B2 226/262; T4 58/58 | Clean commit ccbe61b (freeze); one synthetic family; same author for key, injector and verifier |
| `20261122-88b8692-20261122-heldout-POSTHOC` | 22 Nov | same | held-out | **POST-HOC** (verifier fixed after seeing held-out results; D-003, user-approved). T1 F 192/192 (0.980–1.00), false alarms 0/54; exactly 1 of 246 predictions changed; T2, B1, B2 and T4 outputs unchanged | Commit 88b8692. Report the pre-registered 191/192 as the measured result; this run shows the fix only |
| `20261122-ccbe61b-20261122-heldout-rerun2` | 22 Nov | same | held-out | Reproducibility rerun: all 12 stable output files byte-identical to the first run | Frozen `run()` called directly into a new directory (the script refuses to overwrite) |
| `20261122-c6c4eb6+dirty.045040-20261122-dev` | 22 Nov | T1, T2, T5 | dev | **Harness self-test, not a result.** T1: F blocked 64/64 faults (Wilson 95% 0.94–1.00), right reason 64/64, false alarms 0/18 (≤0.18); B1 flagged 51/64 (missed all 10 STALE_ARTWORK, 2/2 UNKNOWN_FACT, 1/2 CONFLICT_FACT) and flagged 10/18 correct labels (every changed one). Ablation without barcode decoding: 40/64. T2 (CE-02 only): newly unmet F 4/4, B2 0/4; variants F 2/2, B2 2/2; 0 disagreements. T5: renders 18/18 identical, impact hash 1/1 | Working tree dirty (Phase 5 code uncommitted); 1 SKU, tiny n; same author for injector and verifier. Held-out untouched |

## 9. Phase 7 pre-registration (frozen before the first held-out run)

Machine-readable and hashed: [`data/oracle_manifests/PREREGISTRATION_phase7.json`](../data/oracle_manifests/PREREGISTRATION_phase7.json)
(entry in `FROZEN.json`; a contract test fails if it changes). Committed in the freeze commit
**before** any held-out item was scored (user approved the freeze, 22 Nov).

- **Held-out sizes:** T1 246 artifacts (54 clean, 192 faults, 14 classes, SKUs 15-3L, 20-1L,
  20-3L); T2 20 events (CE-03 … CE-22). Seed 20261122 only.
- **Primary (T2):** newly unmet pairs, F recall vs B2 recall. B2's 0 is structural (it cannot
  name an element no label has yet) and is reported as such, together with the comparisons where
  B2 can compete: variant-level recall/precision and existing-element recall.
- **Also reported:** every F disagreement with the frozen key; ablations minus_unmet,
  minus_orphan, minus_justification_drift (T2) and minus_barcode_decode (T1); T1 F recall,
  right-reason rate and false alarms; B1 recall and false flags by context; T4 suites; T5
  reproducibility (a second full run must reproduce every stable file).
- **Rules:** no exclusions; no seed shopping; an F miss is reported as measured, and any fix needs
  the user's decision, a discrepancy-log entry and a rerun labelled POST-HOC (original numbers
  stay). Stop/pivot rule of §1 applies.

## 10. Phase 7 measured results (held-out, run `20261122-ccbe61b-20261122-heldout`)

Pre-registered (§9), clean frozen commit ccbe61b, seed 20261122, no exclusions. Raw x/n with
Wilson 95% CI. **All data comes from one synthetic product family; the answer keys, the fault
injector, the verifier and the rules have one author (Claude, ADR-015; human spot-check pending).**

**T2 change impact (20 held-out events, 32 variants each)**

| Metric | LabelTwin (F) | Where-used (B2) |
|---|---|---|
| Disagreements with the frozen key (all classes, all variants) | **0** | n/a |
| **Newly unmet pairs (primary)** | 4/4 (0.51–1.00) | 0/4 (bound 3/n = 0.75): structural, B2 cannot name absent elements |
| Impacted variants, recall | 262/262 (0.986–1.00) | 226/262 (0.816–0.899) |
| Impacted variants, precision | 262/262 | 226/226 |
| Existing elements needing attention, recall | 352/352 (0.989–1.00) | 276/352 (0.738–0.824) |

**Read with care:** the primary metric's 4 pairs all come from **one event (CE-16)**: one SKU, two
variants. It supports the claim only weakly. B2's 36 missed variants come from CE-06 (UDI
exception), CE-11 (lot control), CE-14 (package form) and CE-18 (PLM/ERP conflict): changes to
facts that decide *applicability* but are not printed on any label, so no recorded link points
to them.

Ablations (F with one component removed): minus_unmet → newly unmet 0/4, variants 262/262;
minus_orphan → existing elements 92/352, variants 142/262; minus_justification_drift → existing
elements 320/352, variants 254/262 (misses the rule-version event CE-20).

**T1 defects (246 held-out artifacts: 54 clean, 192 faults, 14 classes)**

| Metric | LabelTwin verifier (F) | Artwork diff (B1) |
|---|---|---|
| Faults blocked / flagged | **191/192** (0.971–0.999) | 157/192 (0.757–0.866) |
| Blocked for the expected reason | 191/192 | n/a |
| Correct labels wrongly blocked / flagged | **0/54** (≤0.066; 3/n = 0.056) | 30/54 (0.424–0.680): every label that legitimately changed |
| Stale artwork (old approved artwork after a change) | 30/30 | **0/30** |
| Bad data with unchanged artwork (unknown / conflicting facts) | 19/19 | 14/19 |

F's one miss (**D-003**): a removed LOT_NUMBER element on an EU-fr shelf label was graded
TEXT_MISPLACED (review), not blocking, because the lot code also appears inside the barcode's
human-readable line. **Fixed after the run (user decision); POST-HOC run `20261122-88b8692-20261122-heldout-POSTHOC`: 192/192, exactly
that one prediction changed.** The pre-registered measured result remains 191/192. Ablation minus_barcode_decode: 128/192 (0.597–0.730), i.e. barcode decoding
catches 63 of the faults the rest of the verifier would miss.

**T4 governance:** 58/58 tests passed (every gate condition, roles, stale hashes, ledger tamper,
CSRF, sandbox bounds, I-6). **T5:** renders 54/54 identical on repeat, impact hashes 20/20, and a
full rerun reproduced all 12 stable files.

**Stop/pivot rule (§1):** B2 does not match F on omission recall here (0/4 vs 4/4, and 226 vs 262
variants), so the rule does not trigger, but the omission evidence rests on one event. The
stronger, better-supported results are applicability-fact changes (B2 misses 36 variants) and
stale artwork (B1 misses 30/30).

## 11. POST-HOC extras (run `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2`)

**Not pre-registered.** Added on 22 Nov by user decision after the Phase 7 results were known:
baseline B3, cluster-aware intervals and the run folders (§3, §6, §7). Run from clean commits
786d1ea (first run, `20261122-786d1ea-20261122-heldout-POSTHOC-extras`) and b9b5ac8 (corrected intervals, this run) with the
pre-registered seed and split. Every output file the earlier runs had is
byte-identical to the D-003 POST-HOC run, so these additions changed no F, B1 or B2 result; the
pre-registered headline (§10) stands.

**B3, rules on present fields (T2, 20 held-out events)**

| Metric | F | B3 | B2 |
|---|---|---|---|
| Newly unmet pairs (primary) | 4/4 | 0/4 (structural) | 0/4 (structural) |
| Impacted variants, recall | 262/262 | 234/262 (0.850–0.925) | 226/262 (0.816–0.899) |
| Existing elements needing attention, recall | 352/352 | 340/352 (0.941–0.980) | 276/352 (0.738–0.824) |
| Precision (variants / existing elements) | 262/262 / n/a | 234/234 / 340/340 | 226/226 / n/a |

What it shows: re-checking the rules that existing elements cite recovers most of what plain
where-used misses on **existing** elements (B2 misses 76: CE-07 48, CE-11 12, CE-14 16; B3 misses
12, all CE-11). What only closure adds: the newly unmet elements (CE-16) and the variants whose
only impact is a new or exempted obligation (B3 misses 28 variants: CE-06 8, CE-11 12, CE-18 8).
So F's advantage over a rule-aware baseline is smaller than over where-used, and it still rests
partly on one event.

**Cluster-aware 95% intervals** (`cluster_ci.json`; Wilson assumes independent items)

Method (corrected 22 Nov, commit b9b5ac8): the **wider** of a percentile cluster bootstrap and
Wilson with each cluster counted as one unit. The first run (`20261122-786d1ea-20261122-heldout-POSTHOC-extras`) used the bootstrap
alone, which under-covers when events are rare: it gave the pre-registered 191/192 an interval
of 0.984–1.00, narrower than plain Wilson. Superseded figures from that run: B1 0.788–0.850,
B2 variants 0.709–0.972, B3 variants 0.754–1.00, B2 existing 0.569–1.00, B3 existing 0.875–1.00.

| Result | x/n | Clusters | Cluster-aware | Wilson |
|---|---|---|---|---|
| T1 F blocking recall, **pre-registered** | 191/192 | 54 base labels | 0.924–1.00 | 0.971–0.999 |
| T1 F blocking recall, POST-HOC (D-003 fixed) | 192/192 | 54 | 0.934–1.00 | 0.980–1.00 |
| T1 F false alarms | 0/54 | 54 | 0–0.066 | 0–0.066 |
| T1 B1 flag recall | 157/192 | 54 | 0.695–0.898 | 0.757–0.866 |
| T2 F variant recall | 262/262 | 18 events | 0.824–1.00 | 0.986–1.000 |
| T2 B2 variant recall | 226/262 | 18 | 0.641–0.972 | 0.816–0.899 |
| T2 B3 variant recall | 234/262 | 18 | 0.677–1.00 | 0.850–0.925 |
| T2 F existing-element recall | 352/352 | 16 events | 0.806–1.00 | 0.989–1.000 |
| T2 B2 existing-element recall | 276/352 | 16 | 0.540–1.00 | 0.738–0.824 |
| T2 B3 existing-element recall | 340/352 | 16 | 0.755–1.00 | 0.941–0.980 |
| T2 newly unmet (F 4/4) | 4/4 | **1 event** | **none: effective n = 1** | 0.510–1.000 |

The pre-registered 191/192 interval is computed from that run's own frozen files (read only)
with the same function (`docs/deck/build_deck.py`). With only 16–20 independent events, the T2
intervals overlap heavily: F, B2 and B3 are not separated with confidence on variants or
existing elements; the separation is in the raw counts and in which events each one misses.

**Folders:** `representative_failures/` holds 16 cases (14 F-detected examples, one per fault class, plus
2 B1-missed examples not already chosen; no F errors in this run) and `t2_baseline_misses.md`; `screenshots/` holds their
renders (not UI captures).

## 12. AODCL blinded live run (review fix 3; run `20261122-190517-c171902-live-gemini-2.5-flash-blinded_v1`)

**RECORDED LIVE OUTPUT.** Model `gemini-2.5-flash`, prompt `aodcl-prompt-2` (amendment 1, committed
before any call), one call per case, temperature 0, 22 Nov 2026 19:05 UTC. Cases: `blinded_v1.yaml`
(hash checked by the runner). **The cases and expected outcomes were written by Claude, who also
built the rules and pipeline (H-6): not independent.** Raw x/n, no reruns.

| Category | n | Correct | Partly | Miss | Unsupported proposal passed |
|---|---|---|---|---|---|
| Supported change | 4 | 1 | 0 | 3 | 0 |
| Insufficient evidence | 3 | 3 | 0 | 0 | 0 |
| Irrelevant source | 3 | 3 | 0 | 0 | 0 |
| **All** | 10 | **7** | | | **0** |

- **BL-03 correct (23.2(j)):** the model proposed a date-of-manufacture element for EU labels
  *conditioned on* `has_expiration_date = false`, quoting clause (j); all gates passed
  (NEEDS_REVIEW). It applies to none of this product's 32 variants, so it changes no artwork.
- **BL-02, BL-04 rejected at the DSL gate:** the intent was right (EU only; BL-04 also conditioned
  on `custom_made_device`), but the model wrote `{"context": {"market": "EU"}}` instead of
  `{"context": "market", "eq": "EU"}`. The gate worked as designed; the prompt's DSL description
  was not clear enough. BL-04's quote, including the U+FFFD characters, passed the evidence gate.
- **BL-01 abstained (23.2(c)):** the model found no `is_medical_device` fact and declined. This was
  the one case expected to change artwork (EU manufacturer name and address).
- **All 6 no-proposal cases:** the model itself abstained with a reason (not a format failure).
  No unsupported proposal passed the gates.

Any prompt change made after seeing these outputs makes later runs POST-HOC; this run stays the
pre-registered result.

### 12.1 POST-HOC rerun with aodcl-prompt-3 (run `20261122-190941-2126766+dirty-live-gemini-2.5-flash-blinded_v1-POSTHOC`)

**POST-HOC:** the prompt was changed after seeing §12's outputs (amendment 2: DSL examples and a
product-scope note; no case, clause or answer named). Same model, temperature 0, same frozen
cases, all 10 rerun once. The tree had the uncommitted prompt-3 change (`+dirty`); every exact
prompt is saved in the run folder. **§12 stays the pre-registered result.**

| Category | n | Correct (post-hoc) | Pre-registered (§12) |
|---|---|---|---|
| Supported change | 4 | 4 | 1 |
| Insufficient evidence | 3 | 3 | 3 |
| Irrelevant source | 3 | 3 | 3 |
| Unsupported proposal passed | | 0 | 0 |

- **BL-01 (23.2(c))** now proposes `MANUFACTURER_NAME_AND_ADDRESS` for EU labels
  (`{"context": "market", "eq": "EU"}`), quoting clause (c). The diff shows it as new on 24 EU
  variants and not applicable to 8 US variants: the first AI proposal that would change artwork.
- **BL-02, BL-04** now pass the DSL gate (BL-04 conditioned on `custom_made_device`).
- **BL-05** counts as correct, but the model's answer was an abstention that failed the schema gate
  only because its `candidate_id` was 3 characters too long. Either way no proposal passed.
- n = 10 cases written by the system's author (H-6). This shows the pipeline can work end to end with
  a live model; it is not an accuracy estimate.

### 12.2 BL-01 end to end: "what did AI actually do?" (ADR-023; `artifacts/ai_runs/bl01-demo-20261122-192133/`)

Not a measurement: one worked example, generated offline by `scripts/demo_bl01.py`. Source
passage MDR 23.2(c) → the recorded Gemini response from §12.1 (replayed, hash-checked) → all gates
passed → RA accepted (scripted demo user) → reviewed rule `EU-MFR-NAME-ADDRESS@1.0`
(ai_provisional, H-7) → `rule_add` change: 24 EU labels gain MANUFACTURER_NAME and
MANUFACTURER_ADDRESS → redline of CVC-7020-15-3L:unit:EU-de shows both added → verified, RA + QA
signed, released, trace complete. Limits: POST-HOC response, cases by the system's author (H-6).

## 13. Independent challenge (review fix 5, ADR-024): protocol, no results yet

**Purpose:** test LabelTwin on a second synthetic family with cases written by someone who did not
build the rules. **Preparer:** recorded in `preparer.yaml` (name, role, independence statements).
**Inputs:** `data/independent_challenge/<family>/`; instructions in its `README.md`, vocabulary in
`GLOSSARY.md`. **Minimums:** at least 3 distinct changes that create a new requirement; at least
one WRONG_SYMBOL_IMAGE artwork case (right caption, wrong picture). **Order:** check (structure only)
→ freeze (hash) → commit → run. **Scoring:** change cases with the same `oracle.compare` as §10
(exact agreement per variant, class and element); artwork cases BLOCKED/PASSES against the
verifier. **Reporting:** `artifacts/independent/<run>/results.md`, every case, misses and
disagreements included, raw counts; published beside §10, never merged into it; no case or
expectation is edited after freezing. **Clause review:** `docs/independent-clause-review.md`,
reviewer's role stated exactly (a peer review is never called a regulatory review).


## 14. Later held-out run on current code (run `20261206-e680a43-20261122-heldout`, 7 Dec)

**Kind: LATER_RUN** (not pre-registered; the Benchmark API now labels any untagged held-out run
whose frozen inputs differ from `PREREGISTRATION_phase7.json`, or that is not from a clean commit,
as LATER_RUN). Same frozen key v1, seed and split; code as of commit e680a43.

| Metric | §10 pre-registered (22 Nov code) | This run (7 Dec code) |
|---|---|---|
| T2 variant recall F | 262/262 | 262/262 |
| T2 variant precision F | 262/262 | **262/310** |
| T2 newly unmet F vs B2 | 4/4 vs 0/4 | 4/4 vs 0/4 |
| T2 existing elements F | 352/352 | 352/352 |
| T1 faults blocked F | 191/192 | 192/192 (D-003 fix, as in the POST-HOC run) |
| T1 false alarms F | 0/54 | 0/54 |

The 48 extra variants are CE-11 (8), CE-17 (8) and CE-22 (32). They are discrepancy **D-005**:
since the printed-change detection of 1 Dec (commit 1e04ae4), the code also reports changes to
printed GS1 production identifiers (AI 17 from `has_expiration_date`, AI 10 from
`has_lot_or_batch_number`) and to the header (length), which key v1's obligation-level
definition of 'affected' does not count. Not a software error against the encoded rules; the key
is frozen and not edited. A v2 key with a printed-label definition must be written by someone
other than the rules/compiler author: template and instructions in
`data/oracle_manifests/change_events_v2_TEMPLATE.yaml` and `docs/answer-key-v2/README.md`.
**Slides that quote 'precision 262/262' must cite §10 (22 Nov code) or say 262/310 on current code with this note.**

## 15. OCR fallback for image-only uploads (DEV measurement, `artifacts/evaluation/20261207-upload-ocr`, 7 Dec)

**Kind: DEV_SELF_TEST** (not the frozen benchmark). Checker `upload-check-0.2.0`. Every one of the
32 variants of the synthetic family was rendered, rasterised at 300 dpi into an image-only PDF and
checked with OCR (bundled Tesseract, English model). Expected outcomes come from how each case was
built (clean, or one text element removed with `mutations.remove_element`), not from checker
output. Script: `scripts/measure_upload_ocr.py`.

| Case | Result |
|---|---|
| Clean scans: text elements confirmed by OCR | 64/104 (en 40/56, de 16/24, fr 8/24) |
| Clean scans that PASSED | 0/32 (a scan always goes to review) |
| Removed-element scans: element reported FOUND, or scan PASSED (false pass) | 0/72 |
| Removed-element scans BLOCKED on an OCR reading | 0/72 |

Limits: synthetic clean rasters, not real scans (skew, noise, glare); English model only, so DE
and FR confirmation is low; symbols on scans stay UNKNOWN. OCR reduces manual review; it never
replaces it.

## 16. Development split on the redrawn artwork (run `20261207-nogit-20261122-dev-symbols`, 7 Dec)

**Kind: DEV_SELF_TEST**, one SKU (`CVC-7020-15-1L`). ADR-038 redrew every symbol and packed them in
rows (`render-0.3.0`, `verify-0.4.0`), so the held-out numbers in §10 and §14 describe earlier
artwork. **The held-out split was NOT run again**, and those folders are untouched. "nogit": the
run came from a copy without git history, so it names no commit.

The T1 generator changed: WRONG_SYMBOL now swaps the picture (symbols that stand alone have no text
left to swap), and a missing or stale symbol may be caught by `SYMBOL_IMAGE_MISMATCH` instead of
`TEXT_MISSING_OR_ALTERED`. These faults are therefore not the same sample as in earlier runs.

| Metric | Result |
|---|---|
| T1 faults blocked, for the expected reason | 64/64 |
| of these, WRONG_SYMBOL (picture swapped) | 5/5 |
| T1 correct labels wrongly blocked | 0/18 |
| T2 new required elements found (one event) | 4/4 |

Limits: one SKU, synthetic faults made by the project's own injector, and clean files. Symbols are
compared with the project's own drawing, not with licensed artwork.

## 17. Text size with the fixed layout search (8 Dec)

**Kind: DEV_SELF_TEST**, no AI. All 32 labels of the synthetic family, planned with the four reviewed
EU rules added (the complete EU label), each on the standard layout and on the layout found by the
fixed search (ADR-039). All 32 search layouts passed the fixed checks and the verifier. Script:
`scripts/measure_layouts.py`.

| Labels | Standard layout | Fixed search |
|---|---|---|
| EU pouch, German (4) | 6.5 pt | 7.5 pt |
| EU pouch, English (4) | 6.5 pt | 8 pt |
| EU pouch, French (4) | 6.5 pt | 8 pt |
| US pouch (4) | 10 pt (largest allowed) | 10 pt |
| Shelf box, all markets (16) | 12 pt (largest allowed) | 12 pt |

Limits: the pack sizes and the 6 pt minimum are illustrative project values; larger text is not proof
that a person reads the label better; no model took part in this table (the one recorded model answer is in the CHANGELOG, not a benchmark).
