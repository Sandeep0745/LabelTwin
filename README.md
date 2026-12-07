# LabelTwin (VariantSafe)

[![CI](https://github.com/Sandeep0745/LabelTwin/actions/workflows/ci.yml/badge.svg)](https://github.com/Sandeep0745/LabelTwin/actions/workflows/ci.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![TypeScript strict](https://img.shields.io/badge/typescript-strict-3178C6)
![Tests](https://img.shields.io/badge/tests-781%20passing-2EA44F)

**A compliance twin for medical-device labels.** When a product fact or a regulation changes,
LabelTwin works out what every label variant *must* now contain, finds every label that no longer
matches, drafts the revision, verifies the rendered artwork, and blocks release until RA and QA
have signed the exact same file.

Tata Elxsi TELIPORT Season 4 · Case Study 4 (HLS): End-to-End Medical Device Labeling Automation ·
Team Zenith (Sandeep Singh, Pranjal Tyagi) · Round 2 prototype

> **Safety notice.** Engineering prototype on synthetic and public data. It checks selected,
> reviewed rules only, is not validated for regulated use, and does not certify medical-device
> compliance.

---

## Why

A single device family is printed as dozens of label variants (SKU × pack level × market ×
language). Today a change is traced by searching old labels for the field that changed
("where-used"). That misses the worst case: a **new requirement that no current label contains
yet**, so there is nothing to search for.

LabelTwin inverts the problem. It **compiles** the obligations each variant must meet from
versioned product facts and clause-cited rules, then compares them with the approved labels in
both directions:

| Finding | Meaning |
|---|---|
| `UNMET` | Required but not on the label |
| `ORPHAN_REVIEW` | On the label but no longer required |
| `VALUE_DRIFT` | Present with the wrong value |
| `JUSTIFICATION_DRIFT` | Right value, but the rule that requires it changed |

Anything the system cannot decide (`UNKNOWN`, `CONFLICT`, an unreadable scan, an unapproved
phrase) is held for a person. It never passes silently.

## How it works

```mermaid
flowchart LR
    A[Product facts<br/>PLM / ERP / RIM] --> C[Obligation compiler]
    R[Clause-cited rules<br/>typed YAML DSL] --> C
    C --> D[Closure vs approved labels<br/>UNMET · ORPHAN · DRIFT]
    D --> E[Controlled draft<br/>approved phrases, GS1 DataMatrix]
    E --> V[Verify rendered artwork<br/>text · OCR · barcode decode · symbols]
    V --> G[RA + QA signatures<br/>bound to artifact hash]
    G --> L[Release gate<br/>+ hash-chained ledger]
    L --> P[Line check + evidence pack]
```

| Stage | What it does | Key modules |
|---|---|---|
| **Connect** | Versioned product facts with provenance; source conflicts become explicit `CONFLICT` obligations | `domain/catalog.py`, `compiler/compile.py` |
| **Detect** | Recompiles every in-scope variant for a proposed change; names each affected label and why | `compiler/simulate.py`, `compiler/closure.py` |
| **Author** | Fills label slots only from approved phrases, facts and symbols; deterministic PDF with a real GS1 DataMatrix | `authoring/slots.py`, `authoring/render.py` |
| **Verify** | Reads the *rendered* file: text layer (or OCR), barcode decode = HRI = product data, symbols, redline | `verification/verify.py`, `verification/upload_check.py` |
| **Govern** | Separate RA and QA signatures bound to artifact, rule, fact and phrase hashes; a gate with one reason code per failed condition; ledger anchored outside the database | `governance/gate.py`, `governance/ledger.py` |
| **Trace** | Every printed element → obligation → rule@version → clause and saved source text → fact → approvals → ECO | `rules/trace.py`, `evidence/pack.py` |

**AI is advisory and off by default.** The AI Obligation Lab can *propose* a rule from a
regulation excerpt, but every proposal must pass a verbatim-quote gate, a DSL gate and RA review
before it becomes a reviewed rule; AI is never in the authoring, verification or release path.

## Results

Held-out benchmark on one synthetic catheter family (32 label variants, 22 change events),
pre-registered before scoring, answer key frozen before the compiler was written. Raw counts with
Wilson intervals in [`context/benchmark.md`](context/benchmark.md) §10.

| Metric | LabelTwin | Where-used baseline |
|---|---|---|
| Affected label variants found (recall) | **262/262** | 226/262 |
| Existing elements needing attention | **352/352** | 276/352 |
| New required elements found (on no current label) | **4/4** | 0/4 |
| Seeded artwork faults blocked | **191/192** (192/192 after the logged D-003 fix) | 157/192 |
| Correct labels wrongly blocked | **0/54** | 30/54 |

- On current code, precision against the original key is 262/310: the engine now also flags
  printed changes (GS1 expiry/lot, header) that key v1 did not count. Explained in §14; a v2 key
  with a printed-label definition is being prepared by an outside preparer.
- Live AI run (Gemini 2.5 Flash, 10 frozen cases, pre-registered): 7/10 correct, **0 unsupported
  proposals passed the gates**; 1/4 supported changes proposed (§12).
- OCR fallback on scanned labels: 102/104 text elements confirmed with English, German and French
  models (64/104 with the English model alone, earlier figure), **0/72 false passes** (§15). These
  are engineering runs on project renders, not held-out data.
- Reviewer timing study: n = 2, no time saving observed yet. Reported as measured.

## Tech stack

| Layer | Choice |
|---|---|
| Core engine | Python 3.12, pure (no web or DB imports), mypy strict |
| API | FastAPI, SQLAlchemy 2, Alembic; SQLite by default, PostgreSQL tested |
| Web | React 19, TypeScript (strict), Vite, Tailwind |
| Artwork | ReportLab (byte-identical PDFs), PyMuPDF, Zint / zxing-cpp (GS1 DataMatrix), Tesseract OCR |
| Security | argon2id passwords, signed session cookie, CSRF guard, role-based access |
| Quality | pytest (781 tests), ruff, mypy, GitHub Actions incl. a Chromium end-to-end release |

## Quickstart

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20+. No Docker or database
server: the default database is a local SQLite file.

```bash
python scripts/dev.py setup        # .env, Python + web dependencies, migrate and seed
python scripts/dev.py users        # demo accounts: engineer, ra, qa, auditor, operator
python scripts/dev.py api          # API  → http://localhost:8000  (OpenAPI at /docs)
python scripts/dev.py web          # UI   → http://localhost:5173
```

| Command | Purpose |
|---|---|
| `python scripts/dev.py check` | Lint, type check, full test suite, web build |
| `python scripts/dev.py demo-check` | Offline rehearsal: two clean storyboard runs and one deliberate failure |
| `python scripts/dev.py eval` | Benchmark harness on the **dev split only** → `artifacts/evaluation/<run_id>/` |
| `uv run python scripts/run_evaluation.py --split heldout --allow-heldout` | Held-out reproduction; run it at commit `ccbe61b` to reproduce the pre-registered run (writes a new run folder; see `context/benchmark.md`) |
| `python scripts/dev.py test-pg` | Full suite on a local PostgreSQL |
| `python scripts/dev.py demo-release` | Release the reference pouch so Line Check has a revision in effect |
| `python scripts/dev.py trace` | Example trace: UDI-DI fact → rule → required output |
| `python scripts/dev.py checklist` | Regenerate [`docs/citation-review.md`](docs/citation-review.md) |

## Repository layout

```
packages/labeltwin/   core engine: domain, rules DSL, compiler, authoring, verification,
                      governance, evidence, manufacturing (line check), AI lab, evaluation
apps/api/             FastAPI service (routes, services, persistence)
apps/web/             React + TypeScript UI
data/                 rules + saved official sources, synthetic product family, templates,
                      phrase library, frozen answer keys, AI corpus, study data
tests/                unit · contracts · integration · adversarial
scripts/              task runner (dev.py), benchmark, studies, demos
artifacts/            committed evidence: benchmark runs, live AI runs, line check, timing study
context/              system design, architecture and ADRs, benchmark protocol and ledger
docs/                 citation review, reviews by outside people, deck, study protocols
```

## Documentation

| Document | Contents |
|---|---|
| [PROJECT.md](PROJECT.md) | Full specification and case-study requirement matrix |
| [requirement.md](requirement.md) | Testable requirements (FR/NFR), known gaps, open questions |
| [context/system_design.md](context/system_design.md) | Algorithms, state machines, data model, API, invariants |
| [context/architecture.md](context/architecture.md) | Layers, dependency rules, ADR log |
| [context/benchmark.md](context/benchmark.md) | Evaluation protocol, oracle independence, results ledger |
| [docs/citation-review.md](docs/citation-review.md) | Every rule with its clause and saved source text |
| [docs/humanisation-backlog.md](docs/humanisation-backlog.md) | What is AI-assisted and still awaits human review |
| [docs/open-evidence-items.md](docs/open-evidence-items.md) | Evidence that needs outside reviewers |
| [CHANGELOG.md](CHANGELOG.md) | Change history |

## Scope and limitations

- **One synthetic device family** (central venous catheter, 4 SKUs, US + EU, EN/DE/FR).
- **Rules:** 10 active, clause-cited rules plus 5 proposed rules that enter only through a governed
  change. Reviewed by the project author and peers, not yet by a regulatory professional.
- **Symbols** are schematic placeholders; ISO 15223-1 reference numbers await verification.
- **Integrations** (PLM, ERP, RIM) are simulated file adapters; the line check is simulated on
  images and is never line clearance. A pack is ACCEPTed only when the artwork comparison is a
  MATCH; an unconfirmed or missing comparison is REVIEW_REQUIRED, and any blocking reason is HOLD.
- **Signatures** demonstrate Part 11-style controls; they are not validated electronic signatures.
- AI-assisted work is labelled `ai_provisional` everywhere and listed in the humanisation backlog;
  it is never recorded as human review.
