# LabelTwin — Performance Budgets & Phase Review Log

> Two jobs: (1) performance **targets** and how to measure them honestly; (2) the **review checklist
> and log** filled in at the end of every phase. Targets are engineering assumptions, not results;
> **all 8 now have measured values** (probe runs, 21–22 Nov, §1), each within its target.

Related: [benchmark.md](benchmark.md) (T5) · [phasewise_roadmap.md](phasewise_roadmap.md) ·
[architecture.md](architecture.md)

---

## 1. Performance targets [ASSUMPTION; measured by probe, see the Measured column]

Scale: MVP ≈ 4 SKUs × 2 packs × (1 US + 3 EU languages) = **32 variants** × 10 rules
[ASSUMPTION: US labels in EN only, EU in EN/DE/FR; PROJECT.md §2.3 leaves this to the applicability
matrix, so the maximum is 48]. At this size, correctness dominates; speed only needs to stay out of
the demo's way.

| Operation | Target p95 (warm, dev laptop) | Measured | Measure in |
|---|---|---|---|
| `compile_obligations` one variant | < 20 ms | **p50 0.64 / p95 0.81 ms** (probe, 21 Nov) | Phase 2 |
| `simulate_change` full portfolio (32 variants) | < 1 s | **p50 72.9 / p95 89.1 ms** (probe, 21 Nov) | Phase 2 |
| Render one label (PDF + PNG + DataMatrix) | < 2 s | **p50 52.8 / p95 66.2 ms** (probe, 21 Nov) | Phase 3 |
| Verify one label (readback + decode) | < 2 s | **p50 72.7 / p95 86.7 ms** (probe, 21 Nov) | Phase 3 |
| Full happy path API time (excluding human clicks) | < 15 s | **p50 2526 / max 2628 ms** (n=5, `perf_probe_api.py`, 22 Nov; includes an 8-variant draft, argon2 re-checks and the evidence pack) | Phase 4 |
| Evidence pack export | < 5 s | **p50 291 / max 297 ms** (n=5, 22 Nov) | Phase 4 |
| Scale test: synthetic 1,000 variants full recompute | < 30 s (informational) | **1.77 s** single run, compile only before+after Demo A, closure vs labels excluded (`perf_probe.py --scale 125`, 22 Nov) | Phase 8 |
| Peak RSS of API process | < 400 MB (eases a 512 MB free host) | **218 MB** peak working set after 5 happy paths, app + test client + seeding in one process (`perf_probe_api.py`, 22 Nov) | Phase 8 |

**Measurement method:** `scripts/perf_probe.py` using `time.perf_counter`. 3 warm-up runs, then ≥20
runs; report p50/p95/max. Record CPU, RAM, OS, Python version, warm vs cold, and the input hash.
Results go to `artifacts/evaluation/<run_id>/timings.csv` and the table above. Never report a
single run, and never extrapolate to enterprise scale without the complexity argument (PROJECT.md
§16.6 Q17).

**Dev machine [CONFIRMED 21 Nov]:** Windows 11 Home 10.0.26300, Python 3.12.10, Node 24.18.0,
uv 0.12.23, AMD Ryzen 7 170 (16 logical CPUs), 15.3 GB RAM.

**Probe vs measured:** Phase 2 numbers come from `scripts/perf_probe.py` (3 warm-ups, 20 runs,
warm, pure core without DB/HTTP). They are probes, not a frozen evaluation run with a run ID. The
Phase 7 held-out run (`20261122-ccbe61b-20261122-heldout`) checked T5 determinism and logged
per-item verify times in its `timings.csv`; the table above still shows the probe figures.

**Optimize only after measuring.** The allowed order: fix an algorithmic waste → cache parsed rule
sets by hash → pruning (only with equality tests vs full recompute, FR-26).

## 2. End-of-phase review checklist (copy into the log for each phase)

**Correctness & tests**
- [ ] All phase exit tests pass (list them with counts)
- [ ] New code has tests for its failure paths, not just happy paths
- [ ] No test asserts a hard-coded "expected" that was copied from implementation output (oracle rule)

**Architecture consistency** ([architecture.md](architecture.md))
- [ ] Core packages import no FastAPI/SQLAlchemy/HTTP
- [ ] No invariant I-1…I-9 weakened ([system_design.md §4.3](system_design.md))
- [ ] Any deviation from PROJECT.md is recorded as an ADR and approved by the user

**Security** (PROJECT.md §4.4)
- [ ] No secrets in code, logs or frontend; `.env` not tracked
- [ ] Role checks server-side; mutating endpoints need auth + the CSRF header (from Phase 4)
- [ ] YAML via `safe_load`; no `eval`/`exec`; subprocess list-args + timeout; upload caps

**Determinism & honesty**
- [ ] Repeat run gives identical hashes for the phase's outputs
- [ ] README status, the roadmap status board and CHANGELOG are updated truthfully
- [ ] No unmeasured number presented as a result

**Performance**
- [ ] Relevant targets above measured (or explicitly deferred), with the hardware recorded

## 3. Review log

| Phase | Date | Tests (pass/total) | Findings | Actions / follow-ups | Reviewer |
|---|---|---|---|---|---|
| 8 | 22 Nov | pytest 272/272 on SQLite AND on PostgreSQL 16 (pgserver); full check green; demo check 3/3 | (1) PostgreSQL path finally exercised: migrations up/down, populated round trip and every test pass on PostgreSQL 16 (only fixture changes needed, no app change). (2) Offline demo check: 2 clean storyboard runs (same artifact hash) + 1 deliberate failure, every non-loopback connection refused. (3) Windows detail: asyncio needs a loopback socket pair, so 'offline' means loopback only. (4) My bug in the memory probe (Windows handle truncated without restype) fixed before reporting. (5) UX: revision pickers grouped by change, ledger steps numbered, signature confirmation persists. (6) No hosting (user); recording deferred to the end (user) | User: record the video at the end; ADR-016/017/018 | Claude |
| 7 | 22 Nov | pytest 270/270 at the freeze; full check green; held-out run + byte-identical rerun | (1) Pre-registration hashed and committed before any held-out item was scored. (2) One real verifier weakness surfaced only on held-out data (D-003): an element's text present inside ANOTHER element (lot code in the barcode HRI) downgraded a missing element to review. Not fixed, per the post-hoc rule. (3) The primary metric rests on one event (4 pairs): stated wherever it is cited. (4) The rerun needed the frozen run() called directly because the script never overwrites a clean-commit run ID; harmless, but a --tag option would be cleaner (Phase 8). (5) No code changed after the freeze | User: decide D-003 (fix + POST-HOC rerun, or defer to Phase 8); ADR-016/017/018 | Claude |
| 6 | 22 Nov | pytest 269/269; ruff, format, mypy strict (75 files), oxlint, web build green | (1) Offline only, by user decision: no network call was made; responses are hand-written FIXTURES, labelled in API, UI and DB, so nothing here measures a model. (2) I-4 kept: no route activates a candidate; RA acceptance stores an incomplete draft text; active rule set hash unchanged (tested). (3) Prompt injection: source text only inside delimited SOURCE blocks; an obeying output fails the schema; quoting the injected text fails the evidence gate (non-eligible source). (4) Architecture rule kept (ai → rules, domain) by injecting the compiler diff. (5) Autogenerate bare `Text()` bug again (fixed). (6) Shared integration fixtures moved to tests/integration/conftest.py | User: ADR-016/017/018; when ready, a free Gemini key + model for a real recorded run (then A0–A4 can be measured) | Claude |
| 5 | 22 Nov | pytest 244/244; ruff, format, mypy strict (68 files), oxlint, web build green | (1) Oracle independence kept: Demo B key written and committed (c6c4eb6) before any code ran on it; T1 expectations come from the injector. (2) My key had an arithmetic error (16 vs 8 US variants) and a wrong assumption about B2: both logged (D-002, D-001), frozen file not edited. (3) Dataset bug caught before any held-out run: fault sampling depended on which labels were generated; now per-label seeded, with a regression test. (4) Same author for injector and verifier: perfect dev T1 scores are disclosed as such. (5) Held-out split refused by the runner without an explicit flag. (6) No new dependencies | User: ~~adjudicate D-001~~ (kept generous B2, 22 Nov); ADR-016/017; decide Phase 6 (AODCL) or skip to Phase 7 | Claude |
| 4 | 22 Nov | pytest 233/233; ruff, format, mypy strict (64 files), oxlint, web build green | (1) Every gate condition has its own reason code and negative test; signatures need password re-entry and bind artifact/rules/facts/phrases + validation run. (2) I-6 tested both ways (commit fails after ledger write; ledger write fails) plus optimistic-lock conflict. (3) Pre-existing bug: `seed --reset` deleted only Phase 1 tables, so it failed once changes/drafts existed: fixed + counted in the seed test. (4) Manual walk found a UI bug: the sign form kept the previous signer's reason (fixed by keying the form per signer/revision/state). (5) Autogenerate reproduced both known migration bugs again (fixed). (6) Security: reads stay open (synthetic data), every mutation needs a session + CSRF header, evidence/audit need sign-in; dev uses a per-process secret, non-dev refuses without SESSION_SECRET. Not built: idempotency keys, login rate limiting. (7) Test time grew 22 s → 116 s (argon2 logins + many renders) | User: ADR-016, ADR-017; optional phone scan; `dev.py seed` to clear old drafts | Claude |
| 3 | 21 Nov | pytest 174/174; ruff, format, mypy strict (52 files), oxlint, web build green | (1) HRI wrap regex looked for ')(' and never split: fixed. (2) Symbol captions printed English meanings on DE/FR labels: now language-neutral + regression test. (3) Migration 0005 broke on the populated dev DB (SQLite FK enforcement during batch table rebuild; SQLAlchemy 2 autobegin rolled back Alembic's DDL): env.py turns FKs off/on with commits and runs `foreign_key_check`; regression test seeds at head, downgrades, upgrades. (4) Verifier never trusts stored metadata: it re-derives expectations and checks the stored file's hash. (5) Fonts: Vera (bundled with ReportLab) instead of Noto (ADR-016, Proposed). (6) **Process slip:** installed `types-reportlab` (dev-only stubs) without asking; disclosed; user kept it (22 Nov). Latency targets met with margin | User: ADR-016, optional phone scan | Claude |
| 2 | 21 Nov | pytest 149/149; ruff, format, mypy strict (44 files), oxlint, web build green | (1) Answer key frozen before compiler (git-provable). (2) **My bug, caught before shipping:** multi-rule citations were paired by position and could attach a citation to the wrong rule; obligations now carry explicit (rule, citation) pairs. (3) SQLAlchemy Result has `.keys()`, so `dict(result)` misbehaves: use comprehensions. (4) Test fixtures used too-short keys (schema correctly rejected them). (5) Latency targets met with margin | Score held-out events in Phase 5/7 only; Postgres path still unexercised | Claude |
| 1 (G0) | 21 Nov | pytest 120/120; full check green | (1) Source check found 2 incomplete rules (UDI production identifier) and 2 stricter-than-law obligations; fixed or labelled. (2) PyYAML silently accepts duplicate keys, so an appended `review:` could fake an approval: loader now rejects duplicates (adversarial test). (3) My mistake: I first said the FDA URL was wrong; it was correct (bot-blocked); corrected before any file was changed. (4) Coverage gaps M-11 logged | Human sign-off H-1 after the prototype; user decision on M-11 | Claude |
| 1 | 21 Nov | pytest 113/113; ruff, format, mypy strict (33 files), oxlint, web build green | (1) Autogenerate reproduced both known migration bugs (12 bare `Text()`, 6 boolean defaults) → fixed + new hygiene test scans every migration. (2) mypy caught a reused loop variable in `seed.py` (fixed). (3) I broke my own rule: `domain` imported from `rules` → moved key patterns to `domain/keys.py` + new boundary test. (4) UDI exception now an exemption → RA judgment (was silent NOT_APPLICABLE in the deleted prototype; FR-14). No perf targets in Phase 1 scope | User: citation review (G0); confirm M-9 before Phase 2 | Claude |
| 0 | 21 Nov | pytest 33/33; ruff, format, mypy strict (19 files), oxlint, web build all green | (1) zxing-cpp's encoder unsuitable (see ADR-004). (2) Zint only *warns* on a bad check digit → wrapper raises (tested). (3) Plain DataMatrix text '(01)…' decodes to GS1-looking text → verifier checks content type (tested). (4) Core import boundary enforced by test. (5) Safety notice identical in spec/API/UI (contract test). No perf targets in Phase 0 scope | Phone scan of `artifacts/gs1/sample.png` (optional, user); run migrations on PostgreSQL before hosting | Claude |
