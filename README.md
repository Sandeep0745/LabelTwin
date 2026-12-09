<div align="center">

# VariantSafe

### Say what changed. Every affected label is found, redrawn and checked.<br>People decide and sign.

**A compliance twin for medical-device labels** · Tata Elxsi TELIPORT Season 4 · Case Study 4: End-to-End Medical Device Labeling Automation

**Team Zenith** · Sandeep Singh ([@Sandeep0745](https://github.com/Sandeep0745)) · Pranjal Tyagi ([@Pranjaltyagi76](https://github.com/Pranjaltyagi76))

[![CI](https://github.com/Sandeep0745/LabelTwin/actions/workflows/ci.yml/badge.svg)](https://github.com/Sandeep0745/LabelTwin/actions/workflows/ci.yml)
![Tests](https://img.shields.io/badge/tests-1%2C001%20passing-2EA44F)
![Python 3.12](https://img.shields.io/badge/python-3.12-3776AB)
![TypeScript strict](https://img.shields.io/badge/typescript-strict-3178C6)
![AI](https://img.shields.io/badge/AI-proposes%2C%20rules%20decide-7C3AED)
![Data](https://img.shields.io/badge/data-synthetic%20%2B%20public-F59E0B)

[**Deck (PDF)**](docs/deck/VariantSafe_Round2.pdf) · [**Quickstart**](#-run-it-in-four-commands) · [**Results**](#-measured-not-claimed) · [**Limits**](#-what-it-is-not-yet)

<img src="docs/images/mission-control.jpg" alt="Mission Control: one box for a product change, a live map of all 48 label variants, open regulation alerts and two measured results" width="100%">

<sub>Mission Control: type one product change, see every label variant by state, open regulation alerts, and measured results. Every number on the screen comes from the API.</sub>

</div>

> [!IMPORTANT]
> Engineering prototype using synthetic/public test data. Checks selected, reviewed rules only. Not validated for
> regulated use and does not certify medical-device compliance.

<sub>The repository and its Python packages keep the prototype's first name, LabelTwin.</sub>

---

## ✨ At a glance

<table>
<tr>
<td align="center" width="25%"><h2>262 / 262</h2><b>affected labels found</b><br><sub>where-used search: 226 / 262</sub></td>
<td align="center" width="25%"><h2>4 / 4</h2><b>new required elements named</b><br><sub>where-used search: 0 / 4</sub></td>
<td align="center" width="25%"><h2>191 / 192</h2><b>seeded label faults blocked</b><br><sub>0 of 54 correct labels wrongly blocked</sub></td>
<td align="center" width="25%"><h2>0</h2><b>unsupported AI rule proposals got through</b><br><sub>10 frozen cases, live Gemini 2.5 Flash</sub></td>
</tr>
</table>

<sub>Pre-registered, held-out benchmark on one synthetic catheter family: 20 change events, 246 label files. Details and
the one miss in <a href="#-measured-not-claimed">Measured, not claimed</a>.</sub>

**For reviewers:** [docs/EVIDENCE.md](docs/EVIDENCE.md) lists every number with its file, who wrote the answer it is
scored against, and the one weakness to know first. `uv run python scripts/verify_claims.py` re-checks them all offline.

## 🎯 The problem: you cannot search for what is not there

One device family is printed as dozens of label variants: SKU × pack level × market × language. When a product fact
or a regulation changes, teams today search the old labels for the field that changed ("where-used"). That finds old
text to correct. It **cannot** find a new warning or symbol that no label carries yet, because there is nothing to
search for. FDA's open data lists a labeling cause for 1,550 device recall events (openFDA, data to 3 Dec 2026;
[record](docs/reviews/2026-12-06-openfda-recheck.md)).

**VariantSafe turns the question around.** It works out what every label **must** carry, from versioned product facts
and clause-cited rules, and compares that with the approved labels in both directions:

| Finding | Meaning |
|---|---|
| `UNMET` | Required, but not on the label |
| `ORPHAN_REVIEW` | On the label, but no longer required |
| `VALUE_DRIFT` | Present, with the wrong value |
| `JUSTIFICATION_DRIFT` | Right value, but the rule that requires it changed |

Anything it cannot decide (`UNKNOWN`, `CONFLICT`, an unreadable scan, an unapproved phrase) is held for a person.
Nothing passes silently.

## 🎬 From one sentence to a released label

<img src="docs/images/agent-run.jpg" alt="Agent Run: the request 'All catheters are now sterilised by radiation instead of ethylene oxide', five agent stations, 24 of 32 labels marked, and the run waiting for RA approval of new wording" width="100%">

| # | Step | Who does it |
|:-:|---|---|
| 1 | **Say it.** Type or speak *“All catheters are now sterilised by radiation instead of ethylene oxide.”* | Engineer |
| 2 | **Impact.** The request is read, and every label that must change is marked: here 24 of 32. The engineer confirms the old and new values. | AI + fixed reader, then a person |
| 3 | **Writer.** Wording that does not exist yet is drafted, translated and read back. The run waits until an RA approves it. | AI + fixed checks, then RA |
| 4 | **Designer.** A layout is proposed for the user's wish. If the checks refuse it, the AI gets the reasons and repairs it. | AI + fixed checks, then a person picks |
| 5 | **Checker.** Every finished label is read back: text, symbols, and the GS1 barcode decoded and compared with the product data. | Fixed rules, no AI |
| 6 | **Audit, sign, release.** RA and QA sign the same file; the gate releases pouch and shelf box together; every step is in a hash-chained ledger. | People; fixed code |
| 7 | **Check the print.** Live Scanner holds a printed label up to the camera and marks every part that differs. | Fixed rules, no AI |

The program fixes the order of the steps; no model plans its own way. **No agent can approve wording, confirm a
change, sign or release a label.** With AI or the internet off, every fixed part still works.

## 🤖 AI proposes. Rules decide. People sign.

```mermaid
flowchart LR
    U([Request or wish]) --> AI[AI drafts<br/>wording · layout · rule]
    AI --> C{Fixed checks<br/>same every time}
    C -- refused: reasons go back<br/>at most 3 tries --> AI
    C -- passed --> P([A person decides])
    P --> G[Release gate<br/>RA + QA on the same file]
```

<table>
<tr>
<td width="55%"><img src="docs/images/ai-layouts.jpg" alt="Three layouts side by side: standard, fixed search without AI, and the AI suggestion with the barcode on the right"></td>
<td width="45%"><img src="docs/images/ai-repair.jpg" alt="The AI repaired its layout: try 1 refused because text would be 9 pt, try 2 accepted"><br><br>
<sub><b>A live Gemini run, 9 Dec (test copy).</b> Wish: <i>“Larger text, with the barcode on the right.”</i> The first AI
layout would have printed 9 pt text, so the checks refused it (<code>SMALLER_TEXT</code>). The AI repaired it on its
second try. Note the AI's own description: it claims “larger text”, but the measured size is 10 pt, the same as
the standard layout. <b>That is why the checks measure the label instead of trusting the model.</b></sub></td>
</tr>
</table>

| Where AI helps | What keeps it safe |
|---|---|
| Reads a plain-language change or request | A fixed reader reads it too; the engineer confirms old and new values |
| Drafts missing wording and its translations | Glossary, number, unit and code checks; RA approval before any use |
| Reads a translation back into English without seeing the English | Fixed comparison; it advises, a qualified person decides |
| Proposes a label layout | Text size, completeness, grouping and barcode quiet zone are measured |
| Proposes a rule from a regulation excerpt | The quote must match the saved law text word for word; market and counterexample gates; people review |

Every AI answer is labelled where it is shown: **LIVE** (a model answered now), **RECORDED** (a saved real answer,
replayed offline) or **FIXTURE** (hand-written, not a model output). AI is off by default and has a daily call cap.

## 🧭 Built for the whole case study

| # | Case study approach | What works today | Status |
|:-:|---|---|---|
| 1 | GenAI label authoring | AI writes and repairs missing wording; an RA approves it | ✅ Built · AI |
| 2 | AI compliance checker | Drop a label PDF or photo: each required part is marked found, missing or different | ✅ Built · rules |
| 3 | Change impact engine | Names every affected label and why (262/262 in our test) | ✅ Built · rules |
| 4 | Computer vision artwork check | Old and new label, PDF or photo: a before/after slider marks every change | ✅ Built · image |
| 5 | Regulatory intelligence bot | Daily check of the official US and EU law sites; alerts name the rules and labels | ✅ Built · timer |
| 6 | Translation validation | EN/DE/FR side by side; AI reads a translation back into English | ✅ Built · AI |
| 7 | Voice / prompt to label | Speak or type a change; drafts are made and wait for review | ✅ Built · AI |
| 8 | Predictive label quality | Change Forecast: which labels fail if a rule or fact changes; no learned model | ✅ Built · rules |
| 9 | AR label verification | Live Scanner: boxes on a printed label in the camera view; tried with simulated photos so far | ✅ Built · camera |
| 10 | Agentic AI ecosystem | Five agents in a fixed order that stop for people | ✅ Built · AI |

The case study's 18-step process is covered from product data to release. The line scan (step 17) is simulated and
the production switch-over (step 18) is on the [roadmap](docs/variantsafe-roadmap.md).

## 🖥️ A tour of the screens

<table>
<tr>
<td width="50%"><img src="docs/images/review-evidence.jpg" alt="Review and Evidence: five-step progress, the label artwork with one element highlighted, RA and QA signature cards with the same fingerprint, and the Why am I here trace"></td>
<td width="50%"><img src="docs/images/live-scanner.jpg" alt="Live Scanner: a simulated photo of a printed label with green boxes on matching parts and a red box on the wrong MR symbol; result: do not use this label"></td>
</tr>
<tr>
<td><b>Review & Evidence.</b> RA and QA sign the same file: both cards show its fingerprint, a picture drawn from the
SHA-256. Click any part of the label and ask <i>“Why am I here?”</i>: element → rule → clause → product fact → change.</td>
<td><b>Live Scanner.</b> Green and red boxes stay on the printed label and show which text, symbol or barcode value
differs from the approved artwork. Shown here: a simulated photo with one wrong symbol.</td>
</tr>
<tr>
<td><img src="docs/images/change-forecast.jpg" alt="Change Forecast: a heatmap with one row per possible change and one column per label; the four new EU rules would make 24 of 32 labels fail"></td>
<td><img src="docs/images/regulation-watch.jpg" alt="Regulation Watch: a timeline of saved law texts and two changes to review, one marked simulated, not law"></td>
</tr>
<tr>
<td><b>Change Forecast.</b> Every possible change, tried on every label in effect: the 4 new EU rules would make 24 of 32
labels fail. It says what would happen, not how likely it is.</td>
<td><b>Regulation Watch.</b> The law texts our rules cite, on a timeline. A changed clause raises an alert with the
changed words, its rules and its labels. Demo texts are marked “simulated, not law”.</td>
</tr>
<tr>
<td><img src="docs/images/translation-check.jpg" alt="Translation Check: one pouch label in English, German and French side by side, with a finding a person must look at"></td>
<td valign="top"><b>Translation Check.</b> One label in English, German and French side by side, checked at once.
Pointing at a glossary term lights it up in all three languages; a person must look at anything the rules
cannot settle.<br><br>
<b>Also in the app:</b> Impact Workspace, Label Studio, Wording Assistant, Validation & Judge Mode (corrupt a sandbox
copy and watch the gate refuse it), Compliance Check, Artwork Compare, Release Risk, Line Check, AI Obligation Lab
and the Benchmark Dashboard.</td>
</tr>
</table>

## 🏗️ How it works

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

The path above uses **no AI and needs no internet**. The AI agents sit beside it, and what they produce must pass it.

| Stage | What it does | Key modules |
|---|---|---|
| **Connect** | Versioned product facts with provenance; source conflicts become explicit `CONFLICT` obligations | `domain/catalog.py`, `compiler/compile.py` |
| **Detect** | Recompiles every in-scope variant for a proposed change; names each affected label and why | `compiler/simulate.py`, `compiler/closure.py` |
| **Forecast** | Tries every possible rule or fact change on every label in effect | `compiler/forecast.py` |
| **Author** | Fills label slots only from approved phrases, facts and symbols; deterministic PDF with a real GS1 DataMatrix | `authoring/slots.py`, `authoring/render.py`, `verification/layout_check.py` |
| **Verify** | Reads the *rendered* file: text layer (or OCR), barcode decode = HRI = product data, symbols, redline | `verification/verify.py`, `verification/upload_check.py` |
| **Govern** | Separate RA and QA signatures bound to artifact, rule, fact and phrase hashes; one reason code per failed gate condition; ledger anchored outside the database | `governance/gate.py`, `governance/ledger.py` |
| **Trace** | Every printed element → obligation → rule@version → clause and saved source text → fact → approvals → ECO | `rules/trace.py`, `evidence/pack.py` |

## 📊 Measured, not claimed

Held-out benchmark on one synthetic catheter family (32 label variants): **20 change events and 246 label files**,
pre-registered before scoring, with the answer key frozen before the compiler was written. Raw counts with Wilson
intervals in [`context/benchmark.md`](context/benchmark.md) §10.

| Metric | VariantSafe | Today's method (automated stand-in) |
|---|:-:|:-:|
| Affected label variants found | **262 / 262** | 226 / 262 (where-used search) |
| Existing elements needing attention | **352 / 352** | 276 / 352 |
| New required elements found (on no current label) | **4 / 4** | 0 / 4 |
| Seeded artwork faults blocked | **191 / 192** | 157 / 192 (artwork comparison) |
| Correct labels wrongly blocked | **0 / 54** | 30 / 54 |

- **The one miss, shown:** a removed lot number was not blocked, because the same code is also printed beside the
  barcode. It was fixed afterwards (192/192 in a logged post-hoc rerun); the measured result stays 191/192.
- **AI rule proposals** (live Gemini 2.5 Flash, 10 frozen cases, pre-registered): 7/10 correct and **0 unsupported
  proposals passed the gates**. It found 1 of 4 real rules at first and 4 of 4 with a better prompt (post-hoc, not blind).
- **Plain sentences by an outside student** (live Gemini 2.5 Flash, 8 Dec): 20/20 label requests and 10/10 product
  changes read correctly; the improved fixed reader gets the same with AI off. AI layouts met **7 of 10** wishes after
  repairs (2 at the first try; standard layout 4, fixed search 2); our own target was 8. Not a blind test: the
  developer had read the sentences ([scorecard](docs/scorecard.md)).
- **OCR fallback** on scanned labels: 64/104 text elements confirmed, **0/72 false passes** (§15).
- **Speed, on a laptop:** all 32 labels re-checked in 89 ms, 1,000 labels in 1.8 s; one label verified in 87 ms with
  218 MB of memory ([`context/performance_review.md`](context/performance_review.md)).
- **Reviewer time:** two people, 8-label tasks: 12 and 12 min by hand, 11 and 13 min with VariantSafe, all answers
  correct. No time saving shown yet; a pilot must time real changes.
- On current code, precision against the original key is 262/310: the engine now also flags printed changes (GS1
  expiry/lot, header) that key v1 did not count (§14).

## 🚀 Run it in four commands

Requires Python 3.12, [uv](https://docs.astral.sh/uv/) and Node 20+. No Docker and no database server: the default
database is a local SQLite file.

```bash
python scripts/dev.py setup        # .env, Python + web dependencies, migrate and seed
python scripts/dev.py users        # demo accounts: engineer, ra, qa, auditor, operator
python scripts/dev.py api          # API  → http://localhost:8000  (OpenAPI at /docs)
python scripts/dev.py web          # UI   → http://localhost:5173
```

The app works fully offline: with AI off it replays saved real Gemini answers for the exact prompts they were made
for (RECORDED) and otherwise shows hand-written examples (FIXTURE). For live answers, set `GEMINI_API_KEY`,
`GEMINI_MODEL`, `AI_REQUESTS_ENABLED=true` and an `AI_DAILY_CALL_CAP` above 0 in `.env`, then restart the API.
`REGULATION_FETCH_ENABLED=true` lets Regulation Watch ask the official US and EU sites.

<details>
<summary><b>More commands</b></summary>

| Command | Purpose |
|---|---|
| `python scripts/dev.py check` | Lint, type check, full test suite, web build |
| `python scripts/dev.py demo-check` | Offline rehearsal: two clean storyboard runs and one deliberate failure |
| `python scripts/dev.py eval` | Benchmark harness on the dev split → `artifacts/evaluation/<run_id>/` |
| `python scripts/dev.py test-pg` | Full suite on a local PostgreSQL |
| `python scripts/dev.py demo-release` | Release the reference pouch so Line Check has a revision in effect |
| `python scripts/dev.py trace` | Example trace: UDI-DI fact → rule → required output |
| `python scripts/dev.py checklist` | Regenerate [`docs/citation-review.md`](docs/citation-review.md) |

</details>

## 🧱 Tech stack

| Layer | Choice |
|---|---|
| Core engine | Python 3.12, pure (no web or database imports), mypy strict |
| API | FastAPI, SQLAlchemy 2, Alembic; SQLite by default, PostgreSQL tested |
| Web | React 19, TypeScript (strict), Vite, Tailwind; dark theme, fonts served by the app |
| Artwork | ReportLab (byte-identical PDFs), PyMuPDF, Zint / zxing-cpp (GS1 DataMatrix), Tesseract OCR |
| AI | Gemini 2.5 Flash behind one provider interface, a daily call cap, every answer labelled LIVE / RECORDED / FIXTURE |
| Security | argon2id passwords, signed session cookie, CSRF guard, role-based access |
| Quality | pytest (**1,001 tests**, 9 Dec), ruff, mypy, GitHub Actions incl. a Chromium end-to-end release |

<details>
<summary><b>Repository layout</b></summary>

```
packages/labeltwin/   core engine: domain, rules DSL, compiler, authoring, verification,
                      governance, evidence, manufacturing (line check), AI lab, evaluation
apps/api/             FastAPI service (routes, services, persistence)
apps/web/             React + TypeScript UI
data/                 rules + saved official sources, synthetic product families, templates,
                      phrase library, frozen answer keys, AI corpus, study data
tests/                unit · contracts · integration · adversarial
scripts/              task runner (dev.py), benchmark, studies, demos
artifacts/            committed evidence: benchmark runs, live AI runs, line check, timing study
context/              system design, architecture and ADRs, benchmark protocol and ledger
docs/                 deck, citation review, reviews by outside people, study protocols, images
```

</details>

<details>
<summary><b>Documentation</b></summary>

| Document | Contents |
|---|---|
| [Deck (PDF)](docs/deck/VariantSafe_Round2.pdf) | The Round 2 deck, 10 slides |
| [PROJECT.md](PROJECT.md) | Full specification and case-study requirement matrix |
| [requirement.md](requirement.md) | Testable requirements (FR/NFR), known gaps, open questions |
| [context/system_design.md](context/system_design.md) | Algorithms, state machines, data model, API, invariants |
| [context/architecture.md](context/architecture.md) | Layers, dependency rules, ADR log |
| [context/benchmark.md](context/benchmark.md) | Evaluation protocol, oracle independence, results ledger |
| [docs/citation-review.md](docs/citation-review.md) | Every rule with its clause and saved source text |
| [docs/humanisation-backlog.md](docs/humanisation-backlog.md) | What is AI-assisted and still awaits human review |
| [docs/open-evidence-items.md](docs/open-evidence-items.md) | Evidence that needs outside reviewers |
| [docs/variantsafe-roadmap.md](docs/variantsafe-roadmap.md) | The road to a pilot |
| [CHANGELOG.md](CHANGELOG.md) | Change history |

</details>

## 🧪 What it is not yet

We would rather show a limit than hide one.

- **Synthetic data.** Two made-up product families: the catheter CVC-7020 (4 SKUs × pouch and shelf box × US/EU ×
  EN/DE/FR = 32 labels) and WR-83 (16 labels). The benchmark uses the catheter family only.
- **Rules:** 10 active, clause-cited rules from FDA 21 CFR 801, the FDA MRI guidance and EU MDR 2017/745, plus 5
  proposed rules that enter only through a governed change (1 signed off, 4 waiting). Signed off by the project
  author and reviewed in part by peers, **not yet by a regulatory professional**.
- **EU labels** are complete for the modelled requirements only after the change that adds the four proposed EU rules.
  Until then an EU label is reported as REVIEW_REQUIRED with the missing items.
- **Symbols** are the project's own drawings, not licensed ISO/ASTM artwork; ISO 15223-1 reference numbers await
  verification.
- **The benchmark was measured on earlier artwork**, before the symbols were redrawn (ADR-038), and has not been run
  again on the new artwork.
- **Few real AI answers are saved for offline replay** (one each for wording, back-translation, a plain request, a rule
  proposal and a layout request). They show that the path works, not how good the model is.
- **Integrations** (PLM, ERP, RIM) are simulated file adapters. The line check is simulated on images and is never
  line clearance.
- **Change Forecast** says what would happen if a change came, not how likely it is. It cannot know the new text of a rule.
- **Photos** in Compliance Check and Artwork Compare, and **Live Scanner**, were tested with simulated photos and a
  simulated camera, not yet with real photos, a real camera and a real print. A picture never passes by itself, and
  Live Scanner records nothing.
- **Signatures** are Part 11-style demonstration controls on simulated accounts, not validated e-signatures.
- AI-assisted work is labelled `ai_provisional` everywhere and listed in the
  [humanisation backlog](docs/humanisation-backlog.md); it is never recorded as human review.

<div align="center">
<br>
<b>VariantSafe</b> · Team Zenith · TELIPORT Season 4<br>
<sub>AI may read, write and design. Fixed checks test it. People decide.</sub>
</div>
