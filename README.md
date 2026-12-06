# LabelTwin

**Obligation-closure compliance twin for medical-device labels.** Tata Elxsi TELIPORT Season 4,
Case Study 4 (HLS), team Zenith1007, Round 2 prototype.

> Engineering prototype using synthetic/public test data. Checks selected, reviewed rules only.
> Not validated for regulated use and does not certify medical-device compliance.

## What it will do

After a product or regulation change, LabelTwin **compiles** the obligations each label variant
must satisfy from versioned product facts and approved, versioned rules. It then **diffs** them
against the existing approved labels (unmet, orphan, value drift, justification drift), drafts a
controlled revision, **verifies** the rendered artwork including a real GS1 DataMatrix decode, and
**blocks release** until RA and QA approve the same artifact hash. Every element comes with an
evidence trail. A benchmark compares it with a fair where-used baseline.

## Status (23 Nov 2026)

**Phases 0–7 are verified (G0 closed provisionally under ADR-015; G1–G3 passed); Phase 8 is done except the demo video; Phase 9
(deck + submission) is in progress.** The full P0 slice runs offline with AI off: a change is simulated and committed, affected labels are drafted as real PDFs with a GS1 DataMatrix, verified from the rendered file, signed by separate RA and QA demo users (Part 11-style demonstration controls, not validated e-signatures), released through a gate that re-checks every hash, and exported as an evidence pack with a hash manifest and a tamper-evident audit chain. Rule citations were checked by the AI assistant and **signed off by the project author** (not an independent RA); phrase wording, the answer key, symbol reference numbers and the AI test cases still await human review ([docs/humanisation-backlog.md](docs/humanisation-backlog.md)). Held-out benchmark results (one synthetic family, pre-registered, run `20261122-ccbe61b-20261122-heldout`) are in [context/benchmark.md §10](context/benchmark.md).

| Phase | Status |
|---|---|
| 0 Foundation + GS1 spike | **DONE (verified 21 Nov)**: API `/health`, migrations, React shell, real GS1 DataMatrix encode → decode → parse |
| 1 Data, rules, seed | **DONE 21 Nov (G0 provisional)**: rule DSL + 10 rules ACTIVE (AI-provisional review), official-text snapshots, synthetic CVC-7020 data, public GUDID sample, baseline labels, seed, read-only API, G0 trace |
| 2 Compiler + change impact | **DONE 21 Nov**: answer key frozen pre-compiler; compiler, 7-class closure, full-recompute simulation, where-used baseline, change API, Impact Workspace |
| 3 Authoring + verification | **DONE 21 Nov**: slot resolution, deterministic PDF + PNG, GS1 DataMatrix with lot/expiry, min-font blocking, redline, verifier, fault injector, Label Studio + Validation views |
| 4 Governance, evidence, P0 UI | **DONE 22 Nov (G1 passed, AI-provisional phrases)**: sign-in + roles, RA/QA signatures bound to hashes, release gate, hash-chained audit ledger, evidence pack, Why-am-I-here trace, judge sandbox, Review & Evidence view |
| 5 Evaluation harness + 2nd scenario | **DONE 22 Nov (G2 passed on dev)**: 328-artifact defect set (14 fault classes), artwork-diff and where-used baselines, run manifests with CIs, Demo B scenario. Held-out split unscored until Phase 7 |
| 6 AI Obligation Lab (P1) | **DONE 22 Nov, RESEARCH DEMO ONLY, offline**: evidence-gated candidate obligations from a curated MDR excerpt, counterexample lab, RA review that never activates; responses are hand-written fixtures (no live model yet) |
| 7 Freeze + measured run | **DONE 22 Nov (G3 passed)**: plan frozen before scoring (ccbe61b); held-out results in [context/benchmark.md §10](context/benchmark.md), run `20261122-ccbe61b-20261122-heldout`, reproduced byte-for-byte; one verifier miss (D-003) fixed afterwards and shown in a separate POST-HOC run |
| 8 Hardening + demo | **DONE 22 Nov except the video** (recorded at the end): PostgreSQL path tested, offline demo check, memory/scale measured, UX fixes. No hosting (decision) |
| 9 Deck + submission | **IN PROGRESS**: 10-slide deck updated 23 Nov with the review fixes ([docs/deck/](docs/deck/README.md)); team names, video link, portal checks and upload remain |

**Review fixes (23 Nov, after a judge's 80/100):** a change now starts from the released labels in
effect (ADR-021); the verifier reads symbol pictures (ADR-022); a live model run on 10 frozen cases
(7/10 pre-registered, 10/10 post-hoc, labelled) and one AI proposal taken through review, a
reviewed rule and a governed change to released artwork (ADR-023); human sign-off of all rule
citations by the project author; kits for an independent second-family challenge (ADR-024) and a
reviewer timing study, both waiting for people; and a SIMULATED line-side check (ADR-025, never
line clearance). What still needs you: [docs/your-pending-tasks.md](docs/your-pending-tasks.md).

## Documents

| File | Contents |
|---|---|
| [PROJECT.md](PROJECT.md) | Full build specification (the authority) |
| [requirement.md](requirement.md) | Testable requirements, gaps, open questions |
| [context/system_design.md](context/system_design.md) | Algorithms, data model, API, invariants |
| [context/architecture.md](context/architecture.md) | Modules, stack, cross-cutting concerns, decision log |
| [context/phasewise_roadmap.md](context/phasewise_roadmap.md) | Phases, exit tests, status board |
| [context/benchmark.md](context/benchmark.md) | Evaluation protocol and results ledger |
| [context/performance_review.md](context/performance_review.md) | Performance targets and phase reviews |
| [context/deployment.md](context/deployment.md) | Run modes and hosting plan |

## Quickstart

Needs Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20+. No Docker or PostgreSQL: the
default database is a local SQLite file.

```
python scripts/dev.py setup      # .env, Python + web dependencies, migrate + seed the DB
python scripts/dev.py api        # API on http://localhost:8000 (docs at /docs)
python scripts/dev.py web        # UI on  http://localhost:5173
python scripts/dev.py check      # lint + type check + tests + web build
python scripts/dev.py seed       # validate data/ and reload the demo dataset
python scripts/dev.py demo-release # after seed, on purpose: release the 7 Fr pouch so Line Check works (scripted demo sign-offs)
python scripts/dev.py demo-check # offline rehearsal: 2 clean storyboard runs + 1 deliberate failure
python scripts/dev.py test-pg    # full test suite on a local PostgreSQL (pip pgserver, dev-only)
python scripts/dev.py eval       # benchmark harness, dev split -> artifacts/evaluation/<run_id>/
python scripts/dev.py users      # demo accounts (engineer, ra, qa, auditor, operator); passwords -> artifacts/demo-users.txt
python scripts/dev.py trace      # G0 example: UDI_DI fact -> rule -> required output
python scripts/dev.py checklist  # regenerate docs/citation-review.md
python scripts/dev.py gs1-sample # writes artifacts/gs1/sample.png to scan with a phone
```
