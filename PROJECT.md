# LabelTwin — Master Project Specification

> **Selected concept:** Obligation-Closure Compliance Twin / Executable Regulatory Change Intelligence  
> **Team:** Zenith1007 · Tata Elxsi TELIPORT Season 4 · Case Study 4 (HLS)  
> **Project stage:** Round 2 build specification — **not implemented, clinically validated, or certified**  
> **Version:** 1.2 · AI-innovation strengthened master · 21 November 2026 · India Standard Time  
> **Round 2 target:** Submit by **12 December 2026** internally; reported portal deadline **13 December 2026, 11:59 PM IST** (recheck portal/email).  
> **Budget goal:** **₹0 recurring software/API/hosting charges** for a synthetic-data prototype, *subject to eligibility, quotas, internet and available team hardware*.  
> **This document is the single source of build decisions.** It now includes the stronger evidence and comparative analysis from `LabelTwin_Round2_Research_and_Build_Decision.md` directly in **Section 16**. Keep Document B as an archival source, not as a competing specification.

---

## 0. How to use this file

This is the agreed **WHAT, WHY, HOW, PRIORITY, TEST, and RELEASE CRITERIA** for building LabelTwin. It combines the most defensible scientific/competition strategy from the Round 2 research with the practical development, security, API, and free-tier details of the original `PROJECT.md`.

- **P0 / must:** working obligation compiler and change-impact workflow, trustworthy scoped checks, label draft, reviewer-controlled demo release, trace pack, baseline comparison, and failure demonstration. Reserve a small, clearly marked **AI shadow-mode** demonstration only after the G1 vertical-slice gate; it must never gate the core build.
- **P1 / after the vertical slice:** evidence-grounded **AI Obligation Discovery + Counterexample Lab (AODCL)** with source spans, candidate rule DSL, contrastive tests and RA approval; broader OCR, glossary and visual checks; second regulatory-change story; richer benchmarking.
- **P2 / roadmap:** production connectors, full regulatory crawler, predictive recall ML, YOLO training, AR glasses and fixed line-side camera (a camera demo on a laptop exists since 8 Dec, ADR-048), unrestricted global regulation coverage and production Part 11 validation.
- **Freeze rule:** No new P1/P2 work until P0's end-to-end acceptance test passes. **Feature freeze 6 December.**
- **Grounding labels:** `[SOURCE]` observed in the official brief or shortlisted proposal; `[VERIFIED]` independently checked public reference; `[RESEARCH]` reported in the team's prior research; `[ASSUMPTION]` implementation choice or illustrative device condition; `[TARGET]` not yet achieved; `[MEASURED]` only after a reproducible test has been run and logged.
- **Safety boundary shown on every demo screen:** *“Engineering prototype using synthetic/public test data. Checks selected, reviewed rules only. Not validated for regulated use and does not certify medical-device compliance.”*

### What changed in v1.2 (AI innovation strengthening; preserves v1.1 research integration)

| Previously stronger in Document B | Now in the master | Practical consequence |
|---|---|---|
| Full 18-point official requirement matrix | §16.1; cross-referenced from §2 | Every criterion has a test and deliverable |
| Full Round 1 promise audit with numeric/citation corrections | §16.2 | No unsupported prototype or regulatory claims |
| Detailed AS-IS 18-step map, FMEA, opportunity ranking | §16.3 | More defensible scope and prioritization |
| All nine historical podium results, HelixTwin, commercial competitors | §16.4 | Stronger, appropriately qualified innovation positioning |
| Fourteen candidate concepts, decision matrix and sensitivity tests | §16.5 | Explains why obligation closure was selected and when to pivot |
| Multi-perspective red-team findings and 28 jury questions | §16.6 | Better safety, testing and presentation preparation |
| Explicit evidence caveats and original B source links | §16.7 | Reviewer can trace claims to sources |

### v1.2 AI-specific upgrade decisions

1. **One distinctive AI research task, not generic chatbot decoration:** *AI Obligation Discovery + Counterexample Lab (AODCL)*. Given a **curated, versioned regulatory text excerpt** and a product/market context, the AI proposes an *unapproved* candidate obligation mapping, cites exact source spans and generates a **contrastive fixture pair** intended to demonstrate when the obligation appears versus disappears. The existing deterministic compiler evaluates only reviewer-approved rules.
2. **Safety-first architecture:** Retrieval evidence, typed DSL parser, independent counterexample executor, explicit abstention, dual review and immutable source/model snapshots. LLM output is never an approved legal interpretation, compliance verdict or release authorization.
3. **Novelty claim is bounded:** The contribution is a *tested workflow and integration* connecting evidence-grounded induction, counterfactual proof obligations and auditable obligation closure. Do **not** claim novel foundation-model training, unique prior art, or that testing proves actual legal compliance.
4. **Competition comparison:** Test AODCL against keyword/BM25 triage, a single-pass LLM rule proposal, and deterministic human-authored-rule baseline. Record precision of proposed mappings, unsupported-citation rate, executable-fixture pass, abstention and review effort; include negative results.
5. **Timeline protection:** G1 remains the priority. AODCL is an optional, sharply bounded post-G1 addition (initially **two public, source-reviewed change cases**); freeze it if tests are not reproducible by 3 December. No custom ML model, online regulation crawler, autonomous publishing or AI-generated mandatory text in release.

**Conflict-resolution authority:** If an internal research estimate conflicts with the P0/P1/P2 plan, **Sections 0–15 and 17 govern implementation**. In particular: **10 verified rules first** (not 35–40 as a day-one minimum); **PostgreSQL** is the target system of record (SQLite allowed as the zero-install local default; Neo4j optional); **React/Vite** is default; Gemini is **advisory P1**; original ISO symbols require license or labeled placeholders; and the benchmark targets are never presented as achieved.

### Contents

- [0. Operating contract and success definition](#0-how-to-use-this-file)
- [1. Thesis, differentiation and historical patterns](#1-product-thesis-and-rationale)
- [2. Official criteria, Round 1 promises and MVP scope](#2-requirements-and-accepted-round-1-commitments)
- [3. Executable obligation compiler, AI, verifier and release engine](#3-system-design-exactly-one-integrated-transaction) — includes §3.8 AI Obligation Discovery
- [4. Technical stack, free-tier APIs and deployment](#4-technical-stack-and-cost-decisions-0-first)
- [5. Database and provenance](#5-database-versioning-and-provenance)
- [6. API, frontend, repository and setup](#6-api-contracts-and-frontend)
- [7. Benchmark, ground truth and experiments](#7-evaluation-strategy--prove-the-contribution-not-just-the-ui) — includes §7.9 AI-specific benchmark
- [8. Live demo storyboard](#8-concrete-demonstration-and-acceptance-scenarios)
- [9. Two-person build plan and gates](#9-development-roadmap-two-people-evidence-gates-and-deadlines)
- [10. Ten-slide Round 2 deck](#10-round-2-presentation--ten-slide-evidence-first-structure)
- [11–15. Risks, stage mapping, status, coding tasks and sources](#11-risk-register-and-explicit-stopping-rules)
- [16. Detailed research, comparisons, requirement trace and red-team annex](#16-detailed-evidence-and-selection-annex-integrated-from-document-b)
- [17. Final build decision](#17-final-build-decision)

### 0.1 Non-negotiable definition of success

A judge can submit a **fresh** synthetic product change or approved rule-version change and see, with no manual data copying:

`CONNECT → DETECT → AUTHOR → VERIFY → GOVERN`

1. The **new obligations**, **removed obligations**, **wrong values**, and **changed justifications** are computed from product facts + market/pack/language context + approved rule versions.
2. All in-scope affected label variants are listed **with the reason why**; unaffected variants are not silently counted as affected.
3. Draft content and a printable artifact are generated from **approved inputs, phrases, and templates**, with advisory AI clearly separated.
4. A deliberate UDI/safety/unknown-rule fault is caught or escalated; the system **cannot release** it as a clean label.
5. RA and QA demo reviewers sign the **same validated artifact version** before release; a one-click evidence pack explains an element's source → rule → artifact → review history.
6. A frozen benchmark demonstrates the **difference from existing-content where-used and old/new artwork diff** on the **same cases**, with raw counts and a failed/fallback case.

A pretty graph or chatbot without this complete transaction **does not pass**.

---

## 1. Product thesis and rationale

### 1.1 One-sentence pitch

**LabelTwin compiles the obligations each medical-device label must satisfy from versioned product attributes and scoped, versioned regulatory rules; after any change, it identifies missing, stale, incorrect or re-justified label elements, drafts controlled revisions, verifies the rendered artwork, and blocks release until qualified reviewers approve the evidence.**

### 1.2 Hard problem

Traditional systems can search for existing text, manage artwork revisions and compare old against new images. But a regulatory or product change may create **a requirement for content not present in any old label**. A simple where-used search over existing content may miss it. A pixel diff cannot determine whether the old and new labels are both missing the same legally required element. We will **test** (not assume) this difference on a controlled dataset.

### 1.3 Distinctive engineering contribution

**Obligation compilation plus bidirectional closure**, strengthened by *evidence-grounded AI-to-rule candidate discovery and counterexample-driven rejection/repair (AODCL)*. Compile from **versioned facts × applicable approved rules × label context**, independently of what the old artwork happens to contain. Then compare the **required set** with the **actual set**:

- `UNMET`: required element absent (including newly created obligations).
- `ORPHAN_REVIEW`: existing substantive element no longer justified by the scoped rule set; **not automatically unlawful**, requires review.
- `VALUE_DRIFT`: element exists but its value, identifier or parameters differ.
- `JUSTIFICATION_DRIFT`: element remains the same but its supporting rule version/source changed; it may require reapproval even if artwork is unchanged.
- Also report `CONFLICT`, `UNKNOWN`, and `JUDGMENT_REQUIRED` as **review/blocking conditions**, not PASS.

**Precise claim:** “Complete **relative to our explicitly listed, approved and applicable encoded rule set and test portfolio**.” Never claim complete worldwide compliance.

### 1.4 Historical/industry lessons that affect the build

| Evidence or research insight | Concrete LabelTwin decision |
|---|---|
| S3 **HelixTwin**: medical-device requirements → executable design twin; third place [RESEARCH] | Our twin represents **labeling obligations and controlled release**, **not** physical device behavior or a copy of their multi-agent model. Make it executable/testable. |
| S3 **VOIDx** and **Destiny** attacked one UAV brief with different mechanisms [RESEARCH] | Own the failure instant **“a newly required label element never existed before”** instead of building a generic platform. |
| S2 **mechX Titans** described simulation + AI + engineering integration [RESEARCH] | Integrate ingestion, compiler, rendering, verification, and human decision, rather than six unconnected screens. |
| S1 **Spark** reported a working V2V prototype [RESEARCH] | One freshly executed end-to-end action, fault injection, local demo recording and slide stills. |
| Commercial **Kallik/Loftware/GlobalVision** market where-used/workflow/artwork verification [RESEARCH/vendor claims] | Position as an **upstream rule-to-artwork completeness and evidence gate**; don't falsely claim no incumbent has similar functions. |
| Historical winners have no comparable verified performance benchmark [RESEARCH] | Build our own fair baseline, independently generated expected outcomes, ablations and failure analysis. |

For complete source-attributed winner/competitor analysis and the scoring of all 14 candidate concepts, see **§16.4–16.5**. Those research comparisons support the selected scope but are **not** official jury weights or proof of features missing from competitors.

### 1.5 Comparison to simpler alternatives

| Candidate | Strength | Limitation vs selected idea | Decision |
|---|---|---|---|
| Knowledge-graph where-used | Fast to traverse existing relationships | Cannot by itself prove all **new** obligations were generated | Implement as **baseline**, not flagship |
| Old/new PDF or pixel diff | Demonstrable visual differences | Can't prove required but absent information | Keep as validation tool + baseline |
| Generic GenAI compliance checker | Fast prototype, readable output | Hallucination, unstable release decision, unclear ground truth | **Advisory only** and evaluation baseline |
| Label-as-Code with CI | Simple, repeatable templates/tests | Needs an obligation source and justification analysis for omission coverage | Use its release/CI discipline within our design |
| Every-feature agent platform | Broad conceptual coverage | Fragile, expensive to validate in ~3 weeks | **Reject for Round 2** |
| **Obligation-Closure LabelTwin** | Specific falsifiable mechanism + full lifecycle | Rule-authoring and independent-test burden | **Selected** |

No published TELIPORT jury weights or historical team scores are available; don't present an internal ranking as an official prediction.

---

## 2. Requirements and accepted Round 1 commitments

**Detailed trace:** The concise execution tables below are backed by the **full 18-point Case Study requirement-to-test matrix in §16.1**, the complete Round 1 promise audit in §16.2, and the AS-IS/FMEA/opportunity analysis in §16.3. If a planned module cannot be connected to one of those explicit requirements, it must justify its cost before entering P0.

### 2.1 Seven official criteria → exact evidence

| Case Study 4 evaluation criterion | Required product proof | Submission evidence |
|---|---|---|
| Problem understanding | 18-stage AS-IS process, bottleneck/FMEA, operator decision | Slide 2 process map + documented failure |
| Regulatory/compliance awareness | Scoped clause-cited rules, applicability, human review | Slide 6 rule specimen + source citations |
| Innovation in AI label design | Controlled draft generator + AI rule/phrase proposal, checked against rule set | Slides 3/5/6 live artifacts and rule proposer |
| AI/automation platform | Working pipeline/API, bounded AI and a state machine | Slides 4/5 architecture/screens |
| End-to-end coverage | Product change through controlled demo release, not merely authoring | Slide 4 workflow screenshots + live demo |
| Accuracy & validation | Ground truth, held-out cases, raw counts, time, baseline, ablation | Slide 7 metric table and test manifest |
| Traceability & auditability | Field → obligation → rule → source + revisions, signoffs and hashes | Slide 8 trace view + exported proof pack |

### 2.2 Round 1 promise-to-proof mapping

| Round 1 proposal claim | Build/test interpretation | Honest status treatment |
|---|---|---|
| “Compliance digital twin for every label” | Generate obligation sets per variant/context, compare to actual revisions | Demonstrate **one family only** |
| 5 stages CONNECT, DETECT, AUTHOR, VERIFY, GOVERN | Implement full transaction with APIs and visible results | P0 |
| Graph joins PLM/ERP/RIM/labels | Versioned facts, synthetic CSV/JSON adapters, provenance | Adapter **simulated**, rule/graph code real |
| Change impact on every affected label | Recompile all in-scope variants and compare against independent truth | P0; make untested labels visible as “not evaluated” |
| AI label designer | Controlled phrase/template generation; advisory model rule/phrase suggestions | No unreviewed LLM phrase in a released label |
| Rules + OCR/symbol/barcode + language QA | Structured checks first; actual barcode decode and selected artwork check | Scoped checks, no universal validation claim |
| RA + QA approvals, ECO and ledger | Server-controlled demo state machine, same-hash signoffs, trace export | **Part 11-style**, not Part 11 compliant |
| 5.18M+ GUDID and ~59.5k recall records | Public seed data & contextual statistics, with retrieval script/date | Not proof of clinical risk model or label validity |
| Predictive recall ML risk score | **Defer**; deterministic pre-release severity and conflicts | Explicit future roadmap |
| 300 labels / 600 planted faults; 98% recall; -60% review time | Evaluation **targets**, not achieved results | Publish observed x/n and any failures |
| One family, US+EU, 3 languages | Binding demonstration scope | P0 |
| Self-hosted customer VPC, Neo4j, SAP/Windchill, line-side camera | Production options/read mirror/integration interfaces | Labeled **planned/simulated**, not implemented |

### 2.3 Exact MVP scenario and data boundaries

- **Device fixture [ASSUMPTION]:** A fictional **CVC-7020** central venous catheter *family*, inspired by the team's Round 1 design. No claim that the synthetic product is approved for sale.
- **Products:** 4 initial synthetic SKUs (two lengths × two configurations), extend to 5–10 GUDID-seeded examples where feasible. Use public GUDID **attribute patterns** but **do not misrepresent synthetic GTINs as an actual manufacturer's approved IDs**.
- **Packaging:** unit pouch and shelf pack (2 levels).
- **Markets:** US and EU, each with its own applicability rules. For the EU, “EU market” is a scope simplification; actual language availability depends on the particular Member State.
- **Languages:** EN/DE/FR sample panels using a curated phrase library; no unvalidated free translation of safety instructions. All phrases start as drafts: a named team member must review and approve them for the demo **before G1 (29 Nov)**, otherwise the release gate (`unapproved_phrase_count == 0`) blocks every label. Demo approval is not linguist validation.
- **Variant arithmetic:** 4 SKUs × 2 packaging levels × 2 jurisdictions = **16 base configurations**; × 3 language variants = **up to 48 rendered label variants** where the applicability matrix enables them. Never hardcode “16 affected” or “8 missing” as a measured result—**compute from the facts and rules**.
- **Inputs:** simulated PLM revisions, ERP pack/BOM, RIM market list, curated legal sources, old approved-like label artifacts, GUDID seed snapshots.
- **Output:** proposed revisions, human review tasks, verified-within-scope artwork, ECO-style change record and hash-verifiable evidence package.

**Demo A (required):** Change approved engineering attribute `mri_safety` from `MR Unsafe` to `MR Conditional` within the *fictional fixture*. The meaning and any required symbol/phrase/IFU task are determined solely by **explicitly specified, source-qualified example rules and assumptions**. Do **not** imply this switch is safe or clinically justified; it illustrates the compiler's obligation creation/removal. If rule licensing or applicability cannot be verified, replace it with a purely synthetic rule clearly marked `DEMO`. Note that MR safety labeling comes from **FDA guidance** (not regulation) and the MR symbols from **ASTM F2503** (licensed artwork), so the Demo A rules are demo policy with schematic placeholder symbols.

**Demo B (P1):** A curator presents a 2025 amendment **description** relevant to ISO 15223-1 representative symbols. LLM proposes a *draft* rule-version change; schema checks + fixtures + a simulated RA reviewer approve it; the compiler reports any justification drift. **Do not reproduce inaccessible copyrighted ISO clauses or claim normative interpretation from a press summary.** A fully public FDA/EU requirement change is an alternative.

**Demo C (required negative test):** Corrupt a valid GS1 identifier or remove a required approved phrase from a rendered sample, then attempt release. The verifier must report a **blocking** finding and must not allow the release.

### 2.4 Scope tiers and feature elimination

| Priority | Features / mandatory acceptance |
|---|---|
| **P0 core** | Snapshot/versioned product facts; 10 carefully verified starter rules + fixtures; compiler and 4-way closure; impact view; constrained renderer; GS1 DataMatrix/HRI actual decode; basic compliance checks; RA/QA demo approval gate; source trace + evidence JSON/PDF; where-used baseline; fault demo; frozen evaluation manifest |
| **P1** | **AODCL on two curated public regulatory excerpts**: grounded candidate rule/obligation + matched source span + contrastive fixtures + abstention + RA approval; rule library growth toward ~20 verified rules if time; separate EU change scenario; OCR/symbol checks, glossary, visual redline and stronger benchmark |
| **Stretch** | ~30–40 rules, 300 labels/600 faults, 60 change events, external expert review, volunteer review-time experiment, extra packaging level or what-if UI |
| **Roadmap** | Real manufacturer connectors; validated Part 11/QMS implementation; licensed/complete global rule library; predictive failure ML; continuous crawling; AR glasses/fixed line camera (laptop camera demo: ADR-048); Japan/China; self-hosted enterprise LLM; Neo4j mirror |

**Fallback that preserves competition value:** If P1 is behind schedule, ship a smaller **Label-as-Code + obligation compiler** with 10 source-qualified rules and excellent change-impact ablations. A completed, measured prototype beats an unfinished 40-rule feature checklist.

---

## 3. System design: exactly one integrated transaction

```text
       REAL public seed records             SIMULATED integration adapters
        AccessGUDID / openFDA      PLM facts · ERP pack BOM · RIM markets
                       \                   /
                        v                 v
                      CONNECT: normalize & version facts
                                  |
        approved, scoped          v                 curated approved assets
     rule versions ------------> OBLIGATION COMPILER <---- phrases/templates/symbol IDs
                                   |  (rule IDs + fact provenance)
                                   v
                        Required ObligationSet(ctx)
                                   |
                      DETECT: compare with LabelState
                                   |
             UNMET · ORPHAN_REVIEW · VALUE_DRIFT · JUSTIFICATION_DRIFT
                       CONFLICT / UNKNOWN / JUDGMENT_REQUIRED
                                   |
                    AUTHOR: controlled text+layout+barcode
                                   |
                        VERIFY: rules + artwork + UDI
                                   |
                     REVIEW: RA / QA controlled decisions
                                   |
               GOVERN: release gate + ECO + tamper-evident ledger
                                   |
                        Evidence / trace pack PDF + JSON

 Gemini API / local model -> drafts rule proposals, phrases, explanations ONLY.
 No model can directly approve a rule, waive a blocking check, or release a label.
```

### 3.1 Engine 1: Obligation Compiler and change-impact digital twin

**Formal inputs**

- `A`: immutable product attribute snapshot keyed by SKU, with value, unit, source, revision and validity period.
- `R`: exactly selected **approved** rule-set snapshot, with source, jurisdiction, effective date, predicate, output obligations, any exceptions, priority, fixtures and reviewer.
- `C`: label context `{sku, pack_level, market, language, effective_at}`.
- `L`: existing label elements and justification/provenance records (from old artifact/structured label state).

**Output:** `O = compile(A, R, C)`: a canonical set of obligation instances with `element_key`, `required_value_or_constraint`, `severity`, `judgment_required`, `justifications[]`, `source_fact_ids[]`, and `rule_version_ids[]`.

**Invariant:** The compiler derives its required elements **without querying only those elements already present on the old label**.

**Define and enforce these conditions:**

1. An unmet required element can be detected **even when no older label contains it**.
2. Multiple compatible rules may justify the same element; record **all** justifications. Incompatible mandatory values become `CONFLICT`, not an arbitrary winner.
3. Optional manufacturer content or benign branding is **allowed only under an explicit reviewed exception/classification**; don't automatically delete every non-rule element.
4. `UNKNOWN` attributes and judgment-only clauses propagate to review. Do not treat missing data as a false predicate.
5. Effective dates, market scope, packaging level and languages are explicit; no application based on keyword similarity alone.
6. Exemptions/waivers must be rule-backed and have a human explanation; no generic `ignore=True` bypass.
7. Incremental candidate pruning is allowed only if periodic **full recomputation** and tests prove it doesn't lose impacts.
8. Any product, rule, artifact or phrase change after validation invalidates stale validation and signatures.

### 3.2 Core pseudocode (the actual intellectual center)

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Context:
    sku: str
    market: str
    pack_level: str
    language: str
    effective_at: str


def compile_obligations(attrs, context: Context, approved_rules):
    required = {}
    unresolved = []
    for rule in approved_rules.active_for(context):
        outcome = rule.evaluate_applicability(attrs, context)  # TRUE/FALSE/UNKNOWN
        if outcome == "UNKNOWN" or rule.judgment_required:
            unresolved.append({"rule": rule.id, "reason": outcome})
            continue
        if outcome == "FALSE":
            continue
        for req in rule.derive_obligations(attrs, context):
            key = req.stable_key()
            if key in required:
                required[key] = merge_or_conflict(required[key], req, rule)
            else:
                required[key] = req.with_justification(rule.id, rule.version)
    return {"obligations": required, "unresolved": unresolved}


def closure_diff(compiled, actual_elements, approved_exemptions):
    required = compiled["obligations"]
    actual = index_by_stable_key(actual_elements)
    unmet = [o for key, o in required.items() if key not in actual]
    orphan_review = [e for key, e in actual.items()
                     if key not in required and not is_reviewed_exempt(e, approved_exemptions)]
    value_drift = [(required[k], actual[k]) for k in (required.keys() & actual.keys())
                   if not satisfies(actual[k], required[k])]
    justification_drift = [(required[k], actual[k]) for k in (required.keys() & actual.keys())
                           if justification_set(required[k]) != justification_set(actual[k])]
    return {
        "unmet": unmet, "orphan_review": orphan_review,
        "value_drift": value_drift, "justification_drift": justification_drift,
        "unresolved": compiled["unresolved"]
    }


def simulate_change(change, portfolio, current_rules):
    # Correctness first: recompile every in-scope variant for the MVP.
    candidate_snapshot, candidate_rules = apply_change_to_snapshot(change, current_rules)
    return {
        variant.id: closure_diff(
            compile_obligations(candidate_snapshot.for_sku(variant.sku),
                                variant.context, candidate_rules),
            variant.approved_label_elements,
            variant.reviewed_exemptions)
        for variant in portfolio.in_scope_variants()
    }
```

These functions are **pseudocode, not a claim of implemented code**. Implement `evaluate_applicability()` as a tiny **typed, whitelisted predicate DSL** (`eq`, `ne`, `in`, `and`, `or`, `not`, `present`) with explicit three-valued logic. **Never run Python `eval()`** on pasted regulatory text or LLM output.

**Change semantics:** Report `(1) obligations newly created or retired between O_before and O_after`, and `(2) closure issues against the *actual approved label*`. These two comparisons are related but **not the same**. A label may already lack an obligation even before the change; include it as a pre-existing gap rather than falsely attributing it to the new change.

**Impact selection:** A variant is impacted if its required content/justification changes, or if current closure becomes unsafe. `JUDGMENT_REQUIRED` goes to review even if there is no deterministic content delta. For MVP (<100 variants), **full recomputation** is the correctness oracle; add attribute→rule→variant pruning only after exact equality tests versus full recompute.

### 3.3 Safe rule definition example

```yaml
id: DEMO-UDI-DI-MATCH
version: '1.0'
status: approved_for_demonstration
jurisdiction: US
source:
  authority: FDA
  topic: 'UDI display and AIDC requirements'
  url: 'https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-801'
  exact_clause: 'VERIFY_AT_RULE_REVIEW'
  verified_at: null
  licensed_text_included: false
applicability:
  all:
    - {fact: udi_required_in_fixture, eq: true}
    - {context: pack_level, in: [unit, shelf]}
obligations:
  - element_key: UDI_DI
    element_type: machine_readable_and_hri
    required_from_fact: approved_gtin14
    constraint: encoded_di_equals_approved_di
    severity: blocking
    judgment_required: false
fixtures:
  - input: fixtures/udi_match_pass.json
    expected: required
  - input: fixtures/udi_not_applicable.json
    expected: not_applicable
approved_by: demo_ra_reviewer
```

**Crucial:** This example is a prototype rule **schema**, *not* a regulator-approved interpretation or a substitute for verifying exact applicability and clause numbers. Production `approved` requires source review; demo rules must be marked demo/validated-for-test separately.

**Rule-authoring rules of thumb:**

- Every rule needs at least one fixture where it applies and one where it does not. Take the "does not apply" condition from the regulation's own scope or exceptions and encode it as an explicit fact (for example `udi_exception_claimed`, `in_package_form`, `custom_made_device`), rather than writing an unconditional rule that cannot be tested both ways.
- Record each rule's basis: `regulation`, `guidance`, `standard` or `demo`. Rules derived from guidance are **demo policy**, not binding requirements, and slides must say so.
- A missing or null fact evaluates to `UNKNOWN`, never `FALSE`; add an `UNKNOWN` fixture where the fact could realistically be missing.
- A rule cannot be approved while its citation is unverified; the loader must enforce this.

### 3.4 Rule lifecycle, uncertainty and licensing

`SOURCE_INTAKE → DRAFT → SCHEMA_VALIDATED → FIXTURE_TESTED → RA_REVIEWED → APPROVED_FOR_DEMO → ACTIVE_FOR_DEMO → RETIRED`.

Each rule stores: source URL/document, exact section where verified, jurisdiction, effective from/to, device applicability, market/language/pack scope, content license, judgment flag, required evidence, fixture IDs, author/reviewer, content hash, date and exceptions.

- Access publicly available FDA/eCFR and EUR-Lex provisions for sourced checks.
- **ISO 15223-1 and ISO 20417 full normative text and licensed symbol artwork may require purchase/library access.** Do not reconstruct their full copyrighted content from a summary or use an official symbol asset without permission. Use reference IDs, licensed assets or visibly marked schematic placeholders in prototype outputs.
- Generated translations are **not** qualified medical-device translations unless separately reviewed by a competent human.
- Rule proposing from real text is allowed; **automatic activation is never allowed**.
- Unknown legal interpretation, conflicting sources and unverified clauses must produce `REVIEW_REQUIRED` rather than positive compliance findings.

### 3.5 Engine 2: Controlled AI label authoring

1. Import/normalize data and preserve field provenance + conflicts.
2. Compile required label element **slots** from approved rules.
3. Fill slots using approved product facts, reviewed phrases and authorized symbol references.
4. Call the AI adapter **only** to propose a missing phrase/rule mapping, create a reviewer summary or flag ambiguity. Enforce JSON/Pydantic schema. Mark proposals `UNAPPROVED` and **never** render them as releasable without review.
5. Layout per target packaging dimensions; choose fonts and placements within measured constraints. Overflow cannot silently reduce text below approved minimum-size settings.
6. Generate PDF and PNG/SVG previews, old/new redline, human-readable interpretation (HRI) and **real GS1 DataMatrix** when supported by the selected barcode library.
7. Persist `rule_set_hash`, `attribute_snapshot_hash`, `phrase_library_hash`, `renderer_version`, artifact hash and validation state.

**AI role is deliberately bounded but demonstrable.** AI is not used to issue legal verdicts or invent product facts. If Gemini is down, use deterministic approved templates for the main user journey; label any cached AI example as cached.

### 3.6 Engine 3: Multi-layer verifier

| Layer | Mandatory P0 checks | P1 checks | Failure policy |
|---|---|---|---|
| Structured | Approved rule presence, allowed values, source conflicts, revision freshness, required language | versioned exclusions, richer symbol applicability | Blocking or review |
| UDI | Encode GS1 sample, decode **actual image**, parse AIs/GTIN check digit, compare DI and selected lot/expiry fields to approved structured record | real-image quality/print contrast | Wrong/missing decode blocks; low confidence review |
| Document/artwork | Read rendered PDF text layer, compare elements/bounding boxes to obligation slots, detect truncation/overflow | OCR raster + OpenCV/symbol template diff | Blocking or review by severity |
| Language | Approved phrase ID/term/glossary presence | AI-assisted proposed translations and linguistic QA | Unapproved safety text blocks |
| Human judgment | Rule marked judgment-only; unknown applicability | conflicting standards interpretation | Always review, never auto-pass |

A visual comparison must be against **the compiled obligations**, not only against the previous image. A pixel diff is supporting evidence, not compliance proof.

### 3.7 Engine 4: Govern, audit, trace and controlled demo release

**Change:** `DRAFT → SIMULATED → IMPACT_CONFIRMED → AUTHORING → VALIDATING → PENDING_RA → PENDING_QA → APPROVED → RELEASED`, with `NEEDS_CORRECTION / REJECTED / ABSTAINED / SUPERSEDED` branches. Define exact transitions server-side.

**Release gate is an explicit pure rule over immutable snapshots:**

```text
Release allowed IF AND ONLY IF:
  current_artifact_hash == validated_artifact_hash
  AND current_rule_set_hash == validation_rule_set_hash
  AND current_attribute_snapshot_hash == validation_attribute_snapshot_hash
  AND blocking_findings == 0
  AND unresolved_unknown_or_conflict == 0
  AND unapproved_phrase_count == 0
  AND unmet_obligations == 0
  AND unresolved_value_drift == 0
  AND all_orphan_review_findings_resolved_or_approved_as_exceptions
  AND all_justification_drift_findings_reverified_or_reviewed
  AND obligated_content_covered_within_scoped_rules == true
  AND RA_approval_hash == current_artifact_hash
  AND QA_approval_hash == current_artifact_hash
  AND both reviewer roles authorized
  AND no relevant changes after approvals
```

Store signature manifestation `{actor_id, role, meaning, UTC timestamp, artifact_hash, ruleset_hash, reason}`. Call this **“Part 11-style demonstration controls”** and do **not** claim 21 CFR Part 11 compliance. Use transactions and optimistic locking; reject stale or concurrent changes and stale approvals.

**Tamper-evident audit:** `event_hash = SHA256(previous_hash || canonical_json(event))`. Provide a read-only verification endpoint and a scripted test that mutates a copy of a ledger event. Explain that a database administrator could rewrite all entries and hashes: a hash chain **alone** is not legally immutable storage; production would need external anchoring, independent backups and validated control systems.

**One-click proof pack:** zip or PDF+JSON containing source snapshots, change event, applicable rule IDs/versions/citations, impacted and unaffected variants with explanations, generated artwork + extracted check results, reviewer actions, ECO-style change record, SHA-256 manifest and `built/simulated/roadmap` legend. Include a **“Why am I here?”** field trace view.

### 3.8 Engine 5: AI Obligation Discovery + Counterexample Lab (AODCL) — bounded research differentiator

**Why this belongs in the product:** The deterministic compiler is excellent when a required rule has already been encoded. A more difficult upstream bottleneck is noticing that an *updated source passage might imply a new or changed obligation* and preparing a safe, reviewable mapping. A generic LLM can give confident prose; AODCL instead makes **falsifiable proposals** whose evidence and failure modes are explicit.

**Precise AI question:** *For a narrow, curated regulatory-text change and a known product context, can a retrieval-grounded language model propose the right candidate obligation and minimal positive/negative test contexts with fewer unsupported mappings than an unconstrained LLM, while abstaining when evidence is insufficient?*

**AODCL transaction (P1, only after G1):**

```text
Source snapshot + versioned excerpt + reviewer-provided change summary
  -> [1] Retrieve passages by BM25, preserve exact offsets, URL, date and hash
  -> [2] AI proposes CandidateObligation JSON:
       source_spans[]; interpreted_applicability; target element;
       proposed action {ADD, REMOVE, MODIFY, NO_CHANGE, UNKNOWN};
       rationale; uncertainties; candidate DSL; fixtures+
       explicit abstain_reason and confidence_is_not_calibrated flag
  -> [3] Evidence gate: every source span must resolve to immutable text;
       reject nonexistent/unsupported quotes, unbounded applicability,
       invented citations or conflict with approved facts
  -> [4] Type-check candidate DSL (allowlist, three-valued logic, no eval)
  -> [5] Counterexample lab: generate TWO or more synthetic scenarios:
       one where obligation SHOULD apply and one where it SHOULD NOT;
       a separate deterministic interpreter executes the candidate DSL;
       metamorphic checks vary market/pack/effective date/attributes
  -> [6] Show differences vs current approved-rule compilation:
       candidate-only new obligations, disappeared obligations,
       shared obligations, uncertain and contradictory outcomes
  -> [7] Human RA/reviewer: ACCEPT FOR DEMO, EDIT, REJECT or DEFER;
       only accepted + fixture-passing rule versions become eligible
       for explicit activation in the normal rule lifecycle
  -> [8] Existing compiler and label/release pipeline executes as before
```

**The distinction:** AODCL never autonomously decides whether a source creates a legal duty. It generates *inspectable engineering hypotheses*, including a counterexample designed to expose an overbroad or hallucinated rule. The safety improvement comes from source grounding + executable rejection + independent approval, **not** from an LLM confidence score.

**Candidate schema (minimum; versioned and Pydantic-validated):**

```json
{
  "candidate_id": "cand-demo-001",
  "source_snapshot_sha256": "<actual_sha256_at_runtime>",
  "retrieved_spans": [{"document_id":"SRC-1","start":0,"end":42,"quoted_text":"<exact snapshot substring>"}],
  "action": "ADD",
  "element_key": "<controlled_element_key>",
  "applicability_dsl": {"all":[{"context":"market","eq":"US"}]},
  "required_fact_keys": ["<known_fact_key>"],
  "fixture_proposals": [
    {"scenario":"positive","facts_ref":"fixture-pos.json","expected":"REQUIRED"},
    {"scenario":"negative","facts_ref":"fixture-neg.json","expected":"NOT_APPLICABLE"}
  ],
  "uncertainties": [],
  "abstain": false,
  "approval_state": "UNAPPROVED"
}
```

**Non-negotiable safeguards:**

- Input corpus is *explicitly curated*, access-controlled and hashed; no claim of continuous statutory monitoring. The source span must be exact and verified against a local snapshot, not generated by model memory. Links alone are insufficient; independently verify that the span supports the rule interpretation.
- `NO_CHANGE` and `UNKNOWN` are valid model outputs. **Absence of evidence is not evidence of no obligation**; missing or ambiguous source text triggers `DEFER/REVIEW`, never a clean regulatory pass.
- Only named, schema-validated fields and whitelisted predicates can reach the rule compiler; malicious retrieved text is treated as **data**, not a prompt instruction. Use prompt-injection and malformed-DSL tests.
- The AI-generated positive/negative fixtures are **not the benchmark oracle**. Dev B separately writes hidden gold outcomes using verified source reviews; otherwise self-confirmation creates circular accuracy.
- A passing fixture proves internal DSL behavior, **not** correct legal interpretation. Legal interpretation, scope, effective date, exceptions, medical facts and source rights still require qualified review.
- Human approvers see cited source, candidate change, affected variants, counterexample failures, unresolved concerns, and **the old and new approved rule**. Reject if meaningful conflicts remain.
- Record provider/model/version when available, prompt template hash, retrieval list, snapshot hash, JSON output, validation errors, cost/tokens if known, rule-review decision and reviewer identity. Do not store API keys or restricted unlicensed normative passages.
- Deterministic workflow stays usable when AI is rate-limited, offline, inaccurate or rejected. No generation occurs inside the release authorization logic.

**Demo design that exposes AI innovation visually:** The engineer selects a *pre-curated public-source version/change excerpt*; the AI suggests an `ADD` obligation plus both a positive and a negative scenario. Show the precise sentence it relied on, execute the candidate rule fixtures, display a deliberate false/broad candidate that is **rejected**, obtain an RA-demo decision for a valid narrowly scoped candidate, then compare fresh affected variants using the existing compiler. The primary P0 demo still succeeds without AI.

**Development cap:** Do this on **two source-reviewed public excerpts** first, with ≥4 contrastive fixtures total and at least one intentionally ambiguous or unsupported case requiring abstention/rejection. If evidence retrieval or ground truth is not ready, label AODCL `RESEARCH DEMO ONLY` or remove it from the live demo. It is better to demonstrate one honestly verified AI decision than twenty unverified regulatory summaries.

---
## 4. Technical stack and cost decisions (₹0-first)

### 4.1 Final technology choices — one decision per layer

| Concern | **Selected for MVP** | Reason / bounded caveat | Paid? |
|---|---|---|---|
| Frontend | **React + Vite + TypeScript + Tailwind CSS + React Flow** | Static bundle; simple API boundary; static Cloudflare Pages deployment; faster for two developers than SSR | Open-source, ₹0 locally |
| Backend | **Python 3.12 + FastAPI + Pydantic v2** | Typed OpenAPI, rule/AI/data ecosystem | ₹0 |
| Data models / DB migrations | SQLAlchemy 2 + Alembic | Versioned schema, FKs, controlled transactions | ₹0 |
| Transactional store | **SQLite** file as the zero-install local default; **PostgreSQL 16+** when installed (same SQLAlchemy models, switch with `DATABASE_URL`); optional **Supabase Free** hosted | One source of truth for facts, obligations, approvals and ledger | Local ₹0; hosted subject to limits |
| Graph | Relational obligation tables + **NetworkX** for visualization; optional recursive SQL | Graph is a **model and algorithm**, not a mandate to run Neo4j | ₹0 |
| Rule engine | Small typed declarative **YAML DSL** parsed with Pydantic | Static, versioned, testable; **no code eval** | ₹0 |
| AI | **Gemini Developer API** on a model with explicitly verified free eligibility, via `AIProvider` interface | **AODCL**: evidence-span-linked candidate obligations + contrastive test proposals, never compliance decisions; may rate-limit or change | ₹0 **within eligible free quota**, not guaranteed |
| AI fallback | Deterministic templates + approved phrase library; optional locally run model if hardware allows | Entire P0 workflow works without Internet/LLM | ₹0 service fee |
| Retrieval | Local keyword/BM25 over curated, source-cited clauses; optionally FAISS + local sentence-transformers | No need for expensive vector infrastructure for 10–20 rules | ₹0 |
| HTML/PDF | **ReportLab** (or fpdf2) for label PDFs; PyMuPDF/Pillow for previews and text-layer readback | pip-only wheels: WeasyPrint needs GTK/Pango system libraries, which are hard to install on Windows and on serverless hosts; exact text coordinates support bounding-box and overflow checks; check dependencies/licenses | ₹0 open-source license cost |
| Fonts | **Noto Sans** (SIL Open Font License) bundled in the repo | Identical DE/FR glyph rendering on every machine; stable artifact hashes | ₹0 |
| GS1 barcode encoding | A **pip-installable** GS1 DataMatrix encoder (e.g. `zint-bindings` wheels or the zxing-cpp writer; confirm GS1/FNC1 support), chosen by a round-trip test **by 22 Nov**; Zint CLI or `treepoem`/BWIPP (separate system installs) only as fallbacks | Must encode GS1 with proper AI/FNC1 behavior, not ordinary QR or naive Data Matrix | ₹0 |
| Barcode decoding | **zxing-cpp** Python bindings (test on deployment OS) | Re-read actual image, parse encoded application identifiers | ₹0 |
| OCR | **Tesseract** (P0 text-layer; OCR at P1), PaddleOCR only if needed | Avoid heavy models on 512 MB free servers | ₹0 |
| Vision | Pillow + **OpenCV** for bounding boxes, alignment, template match, redline | Testable and much cheaper than training YOLO | ₹0 |
| Benchmark | pytest, Hypothesis, NumPy, pandas, scipy/statsmodels, Playwright | Property, integration, browser tests and CIs | ₹0 |
| Quality | Ruff, mypy/pyright, ESLint, TypeScript strict | Keep LLM-generated code maintainable | ₹0 |
| Packaging | Python task runner `scripts/dev.py` (no `make` needed on Windows); Docker Compose optional for PostgreSQL | Team laptops may have no Docker, PostgreSQL or `make`; the default path must run with only Python, uv and Node installed | ₹0 |
| Source control / CI | Git + GitHub free repository, GitHub Actions within limits | PR review, run tests and publish manifests | Free quota |
| Optional frontend host | **Cloudflare Pages Free** | Simple static Vite export, no SSR adapter | Free plan quotas |
| Optional API host | **Render Free** (minimal CPU-light FastAPI) | Cold starts and ephemeral disk; not primary demo | Free quota |
| Optional managed data/storage | **Supabase Free** | DB + private object bucket; RLS, idle pauses | Free quota |

**Decision record — why Vite instead of the older document's Next.js:** The app's business logic and authentication live in FastAPI; no server-side rendering is required. A static Vite frontend can be hosted on Cloudflare Pages without a Next.js runtime adapter. **If Next.js work is already underway, do not rewrite it solely for this preference**; static export (if compatible) is acceptable. React Flow is the view, not the source of correctness.

**Decision record — why PostgreSQL instead of Neo4j:** The Round 1 commitment is a *knowledge graph*. PostgreSQL can store nodes/edges/obligations transactionally while NetworkX renders graph paths. A separate Neo4j instance would add operational burden for 16–48 MVP variants. Keep optional Neo4j as a read mirror in the roadmap.

**Dependency caveats:** `PyMuPDF` has AGPL/commercial licensing considerations for distribution; ISO standard text and specific medical symbol artwork may have copyright/licensing restrictions. Review dependencies before commercial reuse. The prototype's open-source dependency license checks should be documented in `docs/licenses.md`.

### 4.2 What is actually free, and what must be checked

**Local-only demo is the default**: no subscription or cloud-hosting bill is required for PostgreSQL, FastAPI, Vite, compilation, rendering, validation, tests and evidence generation. A Gemini-free-tier call is optional and only on **public/synthetic data**.

| Service | Indicative current free behavior, not a permanent commitment | Our choice |
|---|---|---|
| Gemini Developer API | Free-tier support is **model-, region-, and rate-limit-dependent**; some Gemini models/tools are paid-only. Free-tier inputs/outputs may be used to improve provider products according to current terms. | Select/verify an eligible model immediately before integration; never send sensitive manufacturer or patient data. |
| Supabase Free | Official pricing lists roughly **500 MB database**, **1 GB file storage**, limited active projects; low-activity free projects may pause after ~7 days. | Optional; local PostgreSQL remains authoritative for offline demos. |
| Render Free | Free web services **spin down after about 15 minutes idle**; may cold-start on request. Filesystem is ephemeral. Tiny instances are unsuitable for heavy Chromium/PaddleOCR workers. | Serve a lightweight API only, persist data in Supabase, never use Render disk for evidence. |
| Cloudflare Pages Free | Free static site deployment within build/file quotas; compatible with Vite production output. | Best optional public frontend. |
| Vercel Hobby | Intended for personal, non-commercial use; prizes/sponsored activity can raise terms questions. | **Not** default for this hackathon. |
| GitHub Free | Git repo and CI under plan quotas; private repositories supported. | Use for code, never upload credentials or private source paperwork. |
| ISO full standards | Copyrighted normative texts and official symbols may require institutional access or licensing. | Implement legally accessible, explicitly scoped rules; don't pretend official assets are public domain. |

**Live provider pages to check before deployment (accessed in project planning, subject to change):**

- Gemini pricing & data treatment: https://ai.google.dev/gemini-api/docs/pricing and https://ai.google.dev/gemini-api/docs/rate-limits
- Supabase: https://supabase.com/pricing and https://supabase.com/docs/guides/platform/free-project-pausing
- Render: https://render.com/docs/free and https://render.com/docs/faq
- Cloudflare Pages: https://developers.cloudflare.com/pages/ and https://developers.cloudflare.com/pages/platform/limits/
- Vercel Hobby: https://vercel.com/docs/plans/hobby
- GS1 DataMatrix guidelines: https://www.gs1.org/sites/default/files/docs/barcodes/GS1_DataMatrix_Guideline.pdf
- Zint documentation: https://github.com/zint/zint/blob/master/docs/manual.pmd

**Never include estimated INR fees as guaranteed zero at any volume.** No domain purchase, paid OCR, managed LLM, full ISO license, or enterprise connector is required for the Round 2 demo. The project still consumes team time, electricity and hardware resources.

### 4.3 Three deployment modes (explicitly supported)

**Mode A — local competition demo (P0, highest reliability):**

```text
Browser: http://localhost:5173    React Vite development UI
API:     http://localhost:8000    FastAPI
DB:      ./labeltwin.db           SQLite (default) or localhost:5432 PostgreSQL
Files:   ./artifacts/             local PDFs, image previews and trace packs
LLM:     Gemini optional; deterministic authoring + cached *labeled* example offline
```

`python scripts/dev.py setup`, then `python scripts/dev.py api` and `python scripts/dev.py web`, starts the stack with no Docker; `docker compose up db` is optional when Docker is installed. The recorded demo must run on a clean seed without the Gemini key; only the optional rule proposal is skipped or shown as cached. Avoid binding PostgreSQL to public interfaces in deployment. The example browser port is Vite's default; production static hosting has no dependency on it.

**Mode B — optional public web preview (P1, best effort):**

```text
Cloudflare Pages Free   ──HTTPS──>  Render Free FastAPI
   React Vite site                        │
                                         ├── Supabase Free PostgreSQL
                                         └── Supabase private Storage (artifacts)
```

- Frontend build: `npm run build`; deploy `dist/` to Cloudflare Pages.
- Backend: minimal dependency image, bind `0.0.0.0:$PORT`; put OCR, heavy PDF processing and large evaluations on the local machine, **not** the Render free instance.
- Only public/synthetic data; reviewer actions require auth; private artifact downloads via expiring signed URLs or authenticated backend proxy.
- Render may sleep, Supabase may pause; never describe it as highly available or use this as the only judge demo.
- Recheck custom-domain, CORS and service availability from a signed-out browser before sharing.

**Mode C — recorded/offline fallback (P0):** A clean **90–120-second video** of a true local run + annotated stills in the ten-slide deck + archived reproducible results CSV. If hosted API or Gemini fails during judging, show the actual recorded run with hashes/test manifest; do **not** imply the video is live.

### 4.4 Security and privacy contract

- **Synthetic/public demo data only.** No patient details, confidential label files or proprietary PLM exports into free LLM tiers or public hosted demos.
- Backend secrets only (`GEMINI_API_KEY`, `SUPABASE_SERVICE_ROLE_KEY`); never prefix secrets `VITE_` or embed them into frontend assets. Public Supabase anon keys are not secrets, but protect every table with RLS if accessed client-side.
- Restricted CORS origin list; avoid `*` with cookie/session credentials.
- Authenticated server-side RA/QA role checks; no direct UI-only gate. Two demo accounts may be synthetic, but authorization and session checks must be real software.
- Password hashes using supported secure schemes; don't store plaintext passwords. CSRF or token storage strategy must be documented; never expose role-change in a public demo.
- PDF/CSV upload extension/MIME/size caps; block path traversal, formulas on CSV export, arbitrary remote URL fetch and untrusted YAML executable content.
- Sanitize generated HTML/SVG and safe subprocess arguments for barcode tools. Use resource/time limits for OCR and PDF conversion.
- Private object storage for evidence, protected downloads and backups; Render disk ephemeral; never expose database credentials in client bundles.
- Audit logs exclude secrets and sensitive prompt text; record model/prompt hashes and approved source refs.
- Disable random public registration or destructive demo reset; use a demo reset script requiring operator privileges.
- Local/demo auth is **not** regulatory-grade e-signature validation; production requires the customer's formal quality-system controls.

---

## 5. Database, versioning and provenance

### 5.1 Minimal relational entities

```text
users(id, role, display_name, password_hash, disabled_at)
products(id, family, synthetic_flag)
skus(id, product_id, catalog_no, seed_gudid_ref, manufacturer_kind)
pack_levels(id, sku_id, level_name, units_per_pack, approved_gtin)
market_configs(id, jurisdiction, language, applicability_note)

source_documents(id, source_type, public_url, section, retrieved_at,
                 content_hash, license, provenance_status)
product_snapshots(id, sku_id, revision, effective_at, created_at, snapshot_hash)
product_facts(id, snapshot_id, field_key, typed_value_json, unit,
              source_document_id, source_ref, verification_status)

rule_versions(id, rule_key, version, jurisdiction, effective_from, effective_to,
              source_document_id, citation_section, predicate_json,
              obligations_json, severity, judgment_required, review_status,
              reviewer_id, content_hash)
rule_fixtures(id, rule_version_id, fixture_json, expected_json, fixture_hash)
phrases(id, phrase_key, language, approved_text, status, source_ref, hash)
symbol_refs(id, standard_ref, symbol_ref, asset_license, asset_hash, schematic_flag)
label_variants(id, sku_id, pack_level_id, jurisdiction, language,
               template_key, applicability_status)

obligation_runs(id, variant_id, snapshot_id, ruleset_hash, context_hash,
                compiler_version, run_hash, status)
obligations(id, run_id, stable_key, element_type, requirement_json,
            severity, judgment_required, status)
obligation_justifications(id, obligation_id, rule_version_id, fact_ids_json,
                          source_span, hazard_ref)
label_revisions(id, variant_id, artifact_uri, artifact_hash, status,
                product_snapshot_hash, ruleset_hash, phrase_hash, renderer_version)
label_elements(id, revision_id, stable_key, element_type, value_json,
               bbox_json, approved_exception_id)

change_requests(id, change_type, baseline_ref, proposed_json, author_id,
                effective_at, status, created_at)
impact_items(id, change_request_id, variant_id, element_key, delta_type,
             old_requirement_json, new_requirement_json, proof_refs_json)
validation_runs(id, revision_id, artifact_hash, ruleset_hash, snapshot_hash,
                verifier_version, started_at, finished_at, verdict)
validation_findings(id, validation_run_id, stable_key, check_id, severity,
                    result, evidence_json, review_status)
approvals(id, revision_id, role, actor_id, decision, meaning, reason,
          signed_artifact_hash, signed_ruleset_hash, signed_at)
eco_records(id, change_request_id, expected_impact_hash, actual_impact_hash, status)
audit_events(seq, entity_ref, actor_id, event_type, canonical_payload_json,
             previous_hash, event_hash, created_at)
artifact_manifests(id, revision_id, zip_uri, sha256, created_at)
```

**Database invariants:** immutable product and rule snapshots; unique `(rule_key, version)`; unique `(variant_id, revision)`; foreign keys and referential integrity; explicit market/effective dates; no deleting published validation history through ordinary APIs; audit writes in the same DB transaction as workflow state changes. Use Alembic to migrate every schema change and test migration from an empty DB.

**Important design distinction:** An obligation run is not the same as a graph of labels. A **rule might create a new node** that never existed in the old label graph. The compiler must create it from facts/rules rather than only traverse old edges.

### 5.2 Data provenance and confidentiality classes

Every attribute and regulatory artifact has a provenance flag:

- `PUBLIC_VERIFIED_SOURCE`: copied from a public record with reproducible retrieval/date.
- `SYNTHETIC_TEST_FIXTURE`: authored for testing, not an actual manufacturer-approved record.
- `EXPERT_REVIEWED_DEMO`: reviewed source/rule/phrase for the *demo only*.
- `UNVERIFIED_DRAFT`: AI-proposed or imported but not confirmed; cannot drive an automated release.

Store **source IDs and content hashes**, not unfounded assertions of regulator approval. Public FDA UDI records lack complete artwork, commercial PLM trails, country-specific translations, and QA signoffs. Those must be marked synthetic in the demo and exported manifest.

### 5.3 Concurrency and stale-state safety

- Approval references `(artifact_hash, snapshot_hash, ruleset_hash, phrase_hash, verifier_version)`.
- Any change to one of these after signoff **invalidates approval** and requires fresh verification/review.
- Commit revisions through DB transactions; optimistic lock with `row_version` or equivalent.
- A pending change is simulated against a snapshot without mutating approved current state.
- Reject ambiguous concurrent product and rule changes until reviewed; never silently apply last-write-wins to safety-relevant facts.

---

## 6. API contracts and frontend

### 6.1 REST API v1 — required endpoints

All endpoints live under `/api/v1`. Use Pydantic schemas, stable IDs, UTC timestamps and standardized typed errors, e.g. `409 STALE_ARTIFACT`, `422 RULE_CONFLICT`, `403 ROLE_DENIED`.

```http
GET    /health
POST   /api/v1/demo/seed                    # operator only; load synthetic example
GET    /api/v1/products
GET    /api/v1/products/{product_id}
POST   /api/v1/products/import             # validated CSV/JSON, simulated PLM
GET    /api/v1/products/{id}/snapshots

GET    /api/v1/rules?jurisdiction=US&status=active
POST   /api/v1/rules/proposals             # P1 AODCL: LLM draft, never activate
POST   /api/v1/ai/source-snapshots         # P1: curate + hash source excerpt
POST   /api/v1/ai/candidates              # P1: propose with exact spans + abstain
POST   /api/v1/ai/candidates/{id}/challenge # P1: deterministic contrastive tests
GET    /api/v1/ai/candidates/{id}/evidence # P1: source + tests + model metadata
POST   /api/v1/ai/candidates/{id}/review   # P1: human demo review; no auto-activation
POST   /api/v1/rules/{rule_version_id}/fixtures/run
POST   /api/v1/rules/{rule_version_id}/approve

POST   /api/v1/changes/simulate            # read-only what-if
POST   /api/v1/changes/{id}/commit         # role/validation checked
GET    /api/v1/changes/{id}/impact         # by variant & obligation class
POST   /api/v1/changes/{id}/draft-labels

GET    /api/v1/labels/{revision_id}
GET    /api/v1/labels/{revision_id}/artwork
GET    /api/v1/labels/{revision_id}/redline
POST   /api/v1/labels/{revision_id}/verify
GET    /api/v1/labels/{revision_id}/findings
GET    /api/v1/labels/{revision_id}/trace/{element_key}

POST   /api/v1/approvals/{revision_id}/decision
POST   /api/v1/labels/{revision_id}/release
GET    /api/v1/evidence/{revision_id}/download
GET    /api/v1/audit/{revision_id}
GET    /api/v1/audit/verify-chain
GET    /api/v1/benchmarks/{run_id}
```

**Example change simulation request** (synthetic engineering test only):

```json
{
  "product_id": "CVC-7020",
  "baseline_revision": "C",
  "effective_at": "2026-11-25T00:00:00Z",
  "change_type": "PRODUCT_ATTRIBUTE",
  "change": {
    "field_key": "mri_safety",
    "before": "MR Unsafe",
    "after": "MR Conditional"
  },
  "scope": {"jurisdictions": ["US", "EU"], "languages": ["en", "de", "fr"]},
  "dry_run": true
}
```

**Minimum response contract:**

```json
{
  "change_id": "chg-demo-001",
  "baseline_snapshot_hash": "sha256:...",
  "candidate_snapshot_hash": "sha256:...",
  "affected": [{
    "label_variant_id": "...",
    "unmet": [], "orphan_review": [],
    "value_drift": [], "justification_drift": [],
    "unresolved": [],
    "why": [{"rule_id": "...", "source_fact_id": "...", "source_ref": "..."}]
  }],
  "unaffected_variant_ids": [],
  "requires_human_review": false,
  "elapsed_ms": 0,
  "simulation_only": true
}
```

The response above is **a shape example**, not a claimed computed result. Enforce consistent pagination, access control and idempotency keys for approvals/releases.

### 6.2 Frontend views — prioritize task completion over decorative pages

| View | Primary persona | Must be real, not a mock |
|---|---|---|
| **Impact Workspace** (P0) | Product owner + RA | Before/after facts, computed variants, unmet/orphan/drift tabs, paths and rule refs; side-by-side baseline |
| **Label Studio** (P0) | Label engineer | Choose variant/context, generate draft, show artwork, redline and phrase approval status |
| **Validation & Judge Mode** (P0) | QA / judge | Check detail, decoded barcode equality, inject controlled test GTIN/missing phrase, see blocked gate |
| **Review & Evidence** (P0) | RA/QA/auditor | Two separate reviewer actions, state transitions, “Why am I here?”, downloadable pack and ledger check |
| Product/Sources (P1) | Product owner | Imported facts, source discrepancy, provenance and revisions |
| Rule Workbench (P1) | RA | Clause source, rule DSL, test fixtures, approve proposal and show versions |
| Benchmark Dashboard (P1) | Judge | x/n, baselines, ablation, latency, provenance and manifests |

Shared UX conventions: mark `REAL CODE / PUBLIC DATA / SYNTHETIC DATA / SIMULATED ADAPTER / PENDING REVIEW`; show **negative and inconclusive** states; never display a green “Compliant” badge—use “Selected checks passed” after human review. Use readable 10-slide screenshots with exact input and output IDs.

### 6.3 Repository structure

```text
labeltwin/
├── PROJECT.md                 # this spec (rename LabelTwin_v1.2_AI_Innovation_Master.md to PROJECT.md when the repo is created)
├── README.md                  # true implementation status and quickstart
├── CHANGELOG.md               # implemented decisions and known limits
├── .env.example               # placeholder config, no secrets
├── docker-compose.yml         # optional local PostgreSQL
├── apps/
│   ├── web/                   # Vite React TS Tailwind React Flow
│   └── api/                   # FastAPI routes, auth, services, OpenAPI
├── packages/
│   ├── domain/                # snapshots, obligations, state transitions
│   ├── rules/                 # schemas + versioned YAML + fixtures
│   ├── compiler/              # pure compilation, closure and change sim
│   ├── authoring/             # phrase library, layouts, optional Gemini adapter
│   ├── verification/          # UDI, rendered PDF text, OCR, symbol templates
│   ├── evidence/              # approval ledger, trace pack
│   └── evaluation/            # baselines, injectors, expected oracles, stats
├── migrations/                # Alembic
├── data/
│   ├── gudid_public_snapshots/ # versioned metadata/limited allowed samples
│   ├── synthetic_products/
│   ├── curated_rules/
│   ├── approved_demo_phrases/
│   ├── oracle_manifests/
│   └── mutation_manifests/
├── tests/
│   ├── unit/
│   ├── contracts/
│   ├── integration/
│   ├── e2e/
│   └── adversarial/
├── scripts/
│   ├── dev.py                 # task runner: setup / seed / demo / smoke / eval / export
│   ├── seed_demo.py
│   ├── generate_mutations.py
│   ├── run_baselines.py
│   ├── run_evaluation.py
│   └── export_evidence.py
├── assets/fonts/              # Noto Sans (OFL), bundled for deterministic rendering
├── artifacts/                 # gitignored, generated outputs
└── docs/
    ├── regulatory-scope.md
    ├── source-register.md
    ├── licenses.md
    ├── threat-model.md
    ├── evaluation-protocol.md
    ├── traceability-matrix.md
    └── demo-script.md
```

### 6.4 Configuration (copy to `.env` locally; do not commit secrets)

```dotenv
APP_ENV=development
DEMO_DATA_ONLY=true
DATABASE_URL=sqlite:///./labeltwin.db
# PostgreSQL: DATABASE_URL=postgresql+psycopg://labeltwin:LOCAL_ONLY_PASSWORD@localhost:5432/labeltwin
ARTIFACT_STORAGE=local
ARTIFACT_DIR=./artifacts
AI_PROVIDER=gemini
GEMINI_API_KEY=
GEMINI_MODEL=SELECT_A_MODEL_VERIFIED_AS_FREE_ON_THE_CURRENT_PRICING_PAGE
AI_FALLBACK=templates
AI_REQUESTS_ENABLED=false
SUPABASE_URL=
SUPABASE_ANON_KEY=
SUPABASE_SERVICE_ROLE_KEY=
CORS_ALLOW_ORIGINS=http://localhost:5173
SESSION_SECRET=REPLACE_LOCALLY
RULESET_MODE=demo_approved_only
ALLOW_PUBLIC_DEMO_RESET=false
```

**Settings caution:** In Docker Compose, `DATABASE_URL` must point to the Postgres **service hostname** (e.g. `db`), not `localhost` from inside an API container. `AI_REQUESTS_ENABLED=false` is the default for the safe offline path; explicitly enable only after confirming free-tier eligibility and provider data terms. `GEMINI_MODEL` is a placeholder, not an actual supported model ID.

### 6.5 Development and CI instructions (commands to implement, not claims that the repo exists)

```bash
# Once the repository is implemented (works on Windows, macOS and Linux; no make or Docker):
python scripts/dev.py setup     # creates .env, installs deps, migrates, seeds
python scripts/dev.py seed
python scripts/dev.py smoke
python scripts/dev.py demo
python scripts/dev.py eval
python scripts/dev.py export

# Optional, only if Docker is installed:
docker compose up db
```

Elsewhere in this spec, `make <target>` means `python scripts/dev.py <target>`.

**CI gates:** Python lint/typecheck + pytest unit/integration, DSL schema and fixture tests, database migration on clean DB (SQLite, and PostgreSQL before any hosted use), GS1 **encode → decode → parse** test, front-end build/typecheck, at least one full change-to-gated-release test, ledger alteration test, snapshot/benchmark manifest hash report. **Pin** Python and npm dependencies via lockfiles. Generated artifacts should have deterministic identifiers or content hashes to permit repeat runs.

---
## 7. Evaluation strategy — prove the contribution, not just the UI

**Competitive experimental hypothesis:** In held-out events that create previously absent obligations, the full compiler should find more true required `(variant, element)` pairs than a fair existing-content where-used baseline. The proof must include the baseline input contract, independently authored oracle, raw x/n, failure cases and **all** relevant classes—not only the expected win. §16.5 documents why this was selected from 14 candidates; §16.6 includes the red-team challenge to this hypothesis.

### 7.1 Public and synthetic sources

| Source | Purpose | Important limitation |
|---|---|---|
| FDA **AccessGUDID** public downloads / openFDA UDI API | Real-world device identifier/attribute *patterns* | Does **not** supply manufacturer-approved artwork, our PLM revision history or validated product-specific label obligations |
| FDA openFDA device recall API | Motivation and labeled record counts by root-cause category | A recall **record** is not necessarily a distinct event; recall data lacks suitable label-level supervised negatives; **do not train a predictive labeling-failure score from this alone** |
| eCFR 21 CFR 801/830, Part 11; FDA QMSR resources | Source paragraphs/metadata for a bounded US rule subset | Device classification, exceptions, current effective text and required reviewer interpretation matter |
| EU MDR Annex I information-supplied provisions and EC UDI pages | Public EU rule subset | Market/language applicability must be encoded narrowly; no universal EU compliance claim |
| GS1 publicly accessible specifications/guidelines | Barcode AI/check-digit/format requirements | Proper symbology & FNC1 implementation must be tested, not approximated |
| ISO standards (if lawfully accessed) | Symbol references and information supplied; amendment version demonstration | Full text/symbol artwork **may be licensed**; don't copy from restricted material into public repo |
| Team synthetic CVC fixture | Example PLM/ERP/RIM data, phrasings, revisions, artwork and ECOs | Engineering verification only; not an industrial or clinically validated label |

The prior research reported **5,182,695 openFDA UDI records** (dataset date 2026-11-02) and **59,705 recall records** (dataset date 2026-11-19), including **3,339 records** in selected labeling root-cause categories. **These are [RESEARCH] snapshots, not live counts verified by this document.** Before citing them on a slide, rerun the exact API queries, save their response date/URL and the aggregation script, and label them *records*, not distinct recall incidents.

Do not download millions of records just to display a large dataset count. Pull and **cache a small, reproducible, legally usable public sample** with retrieval metadata and a local snapshot. Benchmark truth must remain independent of the production rule engine.

### 7.2 Dataset sizes: commitments vs credible minimum

The shortlisted Round 1 slide promises **300 test labels and 600 injected errors across eight types**. Retain this as the aspirational final experiment, but protect scientific quality and schedule:

| Evaluation set | **P0 minimum** | **P1/target if quality holds** |
|---|---|---|
| Label artifacts | ≥120 (≥40 clean) | **300 total**, of which **≥100 are clean** |
| Seeded faults | ≥160 across ≥8 classes | **~600 faults** across 10 classes (some defective labels have multiple faults) |
| Independent product groupings | Document exact n and split grouping | As many meaningful GUDID-seeded groups as feasible; no near-duplicate leakage |
| Product/rule change events | ≥20 (with independent expected effects) | ~60 events (40 product + 20 rule scenarios) |
| Baselines | Where-used + old/new diff + full LabelTwin | Add rules-only, LLM-only and ablations |
| Governance negative tests | 100% of defined must-block cases pass | Broader concurrent/stale/chain tests |
| Reviewer time | Not required if no fair study possible | 4–6 disclosed non-expert volunteers or an actual qualified reviewer, separately reported |

**Do not conflate** 300 label artifacts, 600 fault **instances**, and 300 independent clinical/legal cases. A label with three injected faults remains one label; confidence intervals should account for clustering. Report both **label-level** and **fault-level** metrics.

**Split discipline:** Group by underlying source device/product family so closely related packaging/language variants remain in the same development/test partition. Use training/development, validation, and held-out final tests; store signed/frozen manifests *before* final evaluation. The demo family and demonstration scenarios are **not** a valid unseen test by themselves.

### 7.3 Planned fault classes and expected behaviors

| Class | Example | What verifier must do |
|---|---|---|
| Clean label | All encoded obligations satisfied in a supported scope | Pass scoped checks, still require human approval |
| Missing obligation | Required phrase/symbol absent | `UNMET`, reject release |
| Wrong UDI | HRI ≠ decoded barcode, check digit wrong, approved DI mismatch | Blocking, with decoded values and reference |
| Wrong symbol | Demo symbol selection mismatches approved requirement | Fail or review; licensed/placeholder status shown |
| Outdated rule content | Old phrase or symbol after approved v2 effective | Mark orphan/value/justification drift as appropriate |
| Wrong language/glossary | Unapproved translation or missing term | Block for safety-relevant phrase or review |
| Conflicting attributes | PLM fact differs from ERP equivalent | `CONFLICT`, prevent release |
| Wrong revision/hash | Approved revision differs from artifact | Block, require revalidation |
| Wrong market | Required US/EU element omitted or inappropriate extra content | Context-specific flag with supporting rule |
| Visual corruption | Truncation, overflow, missing glyph or altered print proof | Text/OCR/layout failure or abstain with evidence |
| Unknown rule/source | Missing applicability fact or judgment-only clause | `REVIEW_REQUIRED`; **never** label as PASS |

**Risk severity must be predeclared** and reviewed. An incorrectly assigned severity is itself an evaluation limitation; a green test badge only means a selected engineering check passed.

### 7.4 Baselines, ablations and fairness rules

The main claim is falsifiable: *Does compiling required obligations find omissions that existing-content search and old/new diff miss?*

- **B0 — manual checklist**: same randomly selected scenarios, timed and performed by someone other than the developer of the compiler where possible. Disclose any familiarity bias.
- **B1 — old/new artwork diff**: text/pixel differences against the previous approved artwork. This baseline is good at visual differences but lacks a regulatory obligation oracle.
- **B2 — strong where-used search**: find affected old labels through their present elements/attributes and associated existing references. Define exactly which records and links the baseline may use; **do not intentionally cripple it**. If it starts deriving new rule-driven obligations, describe that as an enhanced baseline rather than “where-used.”
- **B3 — rules-only check on present fields**: can validate existing data without full recompile/closure semantics.
- **B4 — LLM-only suggestion (optional)**: same source snippets, outputs and input budget; pinned eligible model, multiple runs if quotas allow. Its answer is advisory and is never an approval.
- **F — full LabelTwin**: same frozen inputs and same expected oracle.
- **Ablations**: `minus_unmet`, `minus_orphan`, `minus_justification_drift`, `minus_barcode_decode`, `minus_ai_proposer`; for performance claims, optionally compare incremental pruning with full recompute.

**Predeclare** which comparison is primary: **B2 vs F on *newly unmet obligations* in held-out change events**. Also report all other classes—don't hide false positives, baseline strengths or failed samples.

### 7.5 Independent oracle to prevent circular testing

This is the **single biggest scientific credibility risk** in both original documents. The same team can unconsciously write rules, generate test art and define expected outputs to agree with itself.

1. **Developer A** builds rule compiler, schema, production verifier and fixtures.
2. **Developer B** independently records expected impacts **from source descriptions, product snapshots and a manually approved applicability matrix**, not by calling the compiler or copying its outputs. Save the initial oracle file before running the implementation.
3. Defects are injected **after rendering**, by a separate deterministic mutation script, not by editing the production validator.
4. Version/freeze `ruleset hash`, `oracle hash`, `source snapshot hash`, `test manifest hash`, random seed and evaluation code commit before running the held-out test.
5. Log discrepancies as `(test_id, expected, actual, root_cause, adjudication, whether test/oracle/implementation was amended)`; corrections must be disclosed.
6. Ask a medical-device labeling/RA mentor to inspect **a small sample of rules and change-impact cases** if possible. If no expert is available, state **“No external RA verification.”**
7. Run separate limited checks on publicly accessible real label artwork **only where use is permitted**; distinguish basic barcode/format testing from full regulatory validation.

Unit tests written by the compiler developer prove code consistency, not independent legal correctness. Expert review plus held-out artifacts increases credibility but does not certify the system.

### 7.6 Core metrics and mathematical definitions

| Metric | Numerator / denominator | Required reporting |
|---|---|---|
| **Unmet impact recall** (primary) | Correctly flagged newly unmet `(variant, element)` pairs / all oracle newly unmet pairs | `TP/n`, misses, stratification by market/pack/language, with CI |
| Impact precision | Correct impact items / all impact items flagged | Raw TP/FP per class |
| Critical fault recall | Detected/blocking critical fault instances / all injected critical faults | x/n, missed critical examples, CI |
| Label-level blocking recall | Defective labels with at least one blocking finding / all labels requiring a block | x/n; not interchangeable with fault recall |
| False alarm rate | Clean labels wrongly blocked / all clean labels | x/n and review burden |
| Abstention rate | Cases routed to human for uncertainty / total evaluated cases | x/n; measure not hide |
| Trace completeness | Evaluated released substantive elements with complete fact→rule→artifact→approval chain / all evaluated released substantive elements | Coverage by element type |
| Governance prevention | Invalid release attempts denied / all invalid release attempts tested | x/n and gate conditions |
| Determinism | Identical output content hashes for identical pinned inputs / repeat attempts | n repeats, exclude nondeterministic timestamps from canonical content hash |
| p50/p95 latency | Input event → computed impact; artifact → full verification; full workflow separately | Named CPU/RAM, warm/cold, batch, repeats |
| Reviewer task time | Manual versus LabelTwin time to a reviewer-accepted artifact | Include correction time, not just auto-generation |
| Cost per completed change | Human review + correction + compute + storage + rule maintenance | Scenario assumptions vs recorded cost clearly distinguished |

**Statistical caution:** If 0 misses occur among `n` independent critical cases, a rough 95% upper bound on the true miss probability is **~3/n**, not zero. For 600 seeded faults clustered across 300 labels, use group/cluster-aware intervals rather than pretending 600 independent labels. Report Wilson confidence intervals per class and cluster bootstrap by underlying product/label when feasible.

### 7.7 Exact mandatory test suites

- **T1 — Defects:** clean + seeded errors, multi-fault cases, per-class precision/recall, critical misses, visual and UDI checks.
- **T2 — Change impact (flagship):** 20+ independently adjudicated product/rule changes; evaluate every `UNMET`, `ORPHAN_REVIEW`, `VALUE_DRIFT`, `JUSTIFICATION_DRIFT` type against the B2 and B1 baselines.
- **T3 — AI proposal (P1):** hold out several publicly accessible regulatory excerpts; report schema validity, fixture pass, reviewer accept/modify/reject, source-span correctness; **do not claim expert accuracy if reviewed only by students**.
- **T4 — Governance negative tests:** unauthorized role, missing signature, stale hash, unpublished phrase, unresolved conflict, changed rule after approval, ledger edit; all should fail safely.
- **T5 — Determinism + load:** same pinned input repeatedly; full portfolio impact latency, barcode/render verification timing, peak memory, offline fallback.
- **T6 — Independent reviewer task study (stretch):** small, counterbalanced manual vs evidence-view review, time and missed errors; explicitly exploratory/non-expert if performed by students.

### 7.8 Reproducible output layout

```text
artifacts/evaluation/<run_id>/
  frozen_manifest.json
  manifest.sha256
  oracle.csv
  source_snapshots.json
  predictions_full.csv
  predictions_where_used.csv
  predictions_artwork_diff.csv
  ablation_predictions.csv
  confusion_by_fault_class.csv
  change_impact_by_class.csv
  timings.csv
  ci_summary.json
  error_analysis.md
  representative_failures/
  screenshots/
```

Future `make eval` should generate these from pinned inputs. Slide metrics must cite a **run ID, date, denominator, snapshot hash and repo commit**; any reevaluation produces a new run ID rather than overwriting old results.

### 7.9 Independent AI-innovation evaluation (AODCL)

**Research hypotheses (not results):**
- **H-AI1, grounding:** AODCL yields fewer invented or unsupported source-to-obligation claims than the same provider prompted once with the same excerpts and context, without source-span validation.
- **H-AI2, utility:** For held-out scoped change excerpts, the evidence and counterexample display reduces reviewer correction work or improves correct acceptance/rejection compared with a single-pass proposal. Small pilot findings are *exploratory*; never claim statistical superiority from two cases.
- **H-AI3, safety:** Missing evidence, out-of-scope facts, ambiguous clauses, source-prompt injection and malformed DSL result in `ABSTAIN`, `REJECT` or `REVIEW`, and **zero candidate activations without explicit reviewer approval** on the defined negative suite.

**Fair comparator configurations using the same source excerpts and contexts:**

| Arm | Inputs | Output | What it tests |
|---|---|---|---|
| A0 keyword/BM25 triage | frozen corpus/context | ranked passages, human mapping | non-generative retrieval baseline |
| A1 single-pass LLM | same passages/context/model where available | candidate rule JSON without span/counterexample gate | incremental value of AODCL process |
| A2 **AODCL full** | same corpus/context/model | cited candidate + challenge fixtures + abstention/review | chosen AI innovation |
| A3 ablation: no counterexample lab | same as A2 except fixture challenge withheld | cited candidate | value of executable challenge |
| A4 ablation: no span validation | same as A2 without span gate, offline only | unchecked candidate | value of source grounding |

**Ground truth:** Independently author a small gold set of *verified-scope* interpretation tasks, including positive change, out-of-scope change, effective-date exception, missing-source, contradictory facts, and malicious instruction embedded in retrieved text. Mark every case `DEMO_RULE`, `PUBLIC_SOURCE_REVIEWED`, or `UNRESOLVED`, with dual human reviewers where available. Do not disclose test-set outcomes to the prompt/model during development. **The two live-demo passages do not count as hidden test items.**

**Suggested evaluation sizes:** P1 minimum 2 public reviewed passages + 4 contrastive fixtures + 6 adversarial/abstention probes (engineering feasibility only); stretch 20 independently annotated candidate tasks across ≥3 source clusters with a held-out cluster, and repeated model runs to quantify stochastic variation. If only the P1 minimum exists, report raw cases, not percentage performance claims or confidence intervals.

**Metrics with denominators:** valid-support precision = reviewer-supported proposed mappings / all non-abstained proposed mappings; coverage = non-abstained / all tasks; unsupported-source rate = source-unsupported proposals / all proposed mappings; executable-fixture success = fixtures passing / fixtures run; unsafe-auto-activation rate = candidates activated without required approvals / attempted activation tests (**target: 0**); gold decision accuracy conditional on non-abstention; abstention by failure class; reviewed minutes/proposal; cost/token and latency. Report false negatives and missed obligations separately, especially those hidden by abstention. Avoid self-scoring model rationales as truth.

**Pre-register before benchmark:** corpus hashes; source rights; gold-set authors; leakage separation; baseline prompts; model provider and settings; maximum retries (same budget across A1/A2); failure definitions; all denominators and exclusion rules. Store raw provider outputs and independent adjudication. Ensure the product's main deterministic P0 metrics are reported **separately** from candidate-discovery performance.

**Acceptance tests to implement:** `test_candidate_cannot_publish_without_review`; `test_source_quote_offsets_match_snapshot`; `test_llm_json_invalid_never_activates`; `test_contrastive_positive_and_negative_cases`; `test_unknown_scope_abstains`; `test_prompt_injection_in_source_ignored`; `test_source_revision_invalidates_candidate`; `test_new_artifact_requires_new_signatures`; `test_no_ai_offline_pipeline_still_releases_valid_demo_only_after_normal_approvals`.

**Honest jury claim if it works:** “Beyond comparing existing label artwork, we built a constrained AI assistant that proposes *new, evidence-linked labeling obligations* and automatically challenges each candidate with contrastive test cases before a qualified reviewer can add it to the executable twin.” Do **not** claim it discovers all applicable regulations, validates laws automatically, or prevents clinical harm.

---

## 8. Concrete demonstration and acceptance scenarios

### 8.1 Required happy path (one complete user task)

1. Start in the Product/Impact workspace showing synthetic family `CVC-7020`, revision `C`, selected US/EU and EN/DE/FR variants.
2. Product owner submits a **simulated** revision `D` changing one engineering attribute with known fixture applicability.
3. System recompiles O_before/O_after for **all** in-scope variants; lists exact impact items and paths, and compares against an old-artwork where-used baseline.
4. Label engineer selects an affected variant, inspects newly required/retired elements and the regulatory/data source for each.
5. Renderer generates a controlled new PDF/PNG and marks all changes; a language layout overflow is fixed or blocks output depending on validated layout constraints.
6. Structured verifier reads actual rendered text and decoded GS1 barcode, checks correct values against the approved synthetic record, and records any unresolved rule/phrase.
7. RA reviewer approves the obligation/impact change; QA reviewer checks the artifact and approves the exact hash; demo gate releases artifact only after both decisions.
8. Auditor opens the **“Why am I here?”** link on a warning/UDI field and follows its sources to the change order; downloads/verifies the evidence pack and chain.

### 8.2 Required failure path — judge-driven fault injection

Present a **test-only** input control with a bounded selection:

- Replace displayed GTIN with a mismatched identifier or corrupt its check digit.
- Delete one selected required phrase/symbol from a post-rendered sample.
- Replace the PDF file after approval (stale hash).
- Make an applicability fact `UNKNOWN` or introduce conflicting PLM/ERP facts.

Expected behavior: screen displays actual decoded values/expected values, flags blocking or review condition with evidence, and rejects a requested release. Never let an arbitrary untrusted value go straight to a real signed artifact without revalidation. Use this control only in a **sandboxed demonstration environment**.

### 8.3 Optional regulation-version scenario (P1)

RA supplies a **properly sourced** requirement change description, submits it to Gemini rule proposer (or shows a transparently cached output), runs fixtures, reviews the generated DSL diff and approves the new rule version. Recompile every applicable variant, including **justification drift with unchanged visible text**, and show whether artwork changes or only reapproval is necessary. Use an openly reproducible clause if ISO amendment full text isn't licensed.

### 8.4 110-second storyboard (all numbers must be computed or labeled illustrative)

| Time | Judge sees | Proof |
|---|---|---|
| 0–12s | Specific labeling-change failure and one product | Brief's identified risk, clear affected user |
| 12–26s | Product fact/rule changed live | Input snapshot and revision IDs |
| 26–43s | Closure diff; *unmet* vs *orphan* side-by-side, where-used misses a newly required element **if measured** | No hardcoded impacts; show test-case ID |
| 43–58s | Revised EN/DE/FR label view, generated barcode and redline | Artifact ID, actual rendered output |
| 58–73s | Actual validation with decoded UDI and scoped rule outcomes | Selected checks and evidence |
| 73–88s | Judge injects wrong identifier or deletes required phrase; gate refuses release | Negative test and reviewer next action |
| 88–102s | Authorized RA/QA sign-offs on clean revision; click element → fact → rule → audit | Matching content hashes, proof pack |
| 102–110s | Frozen benchmark table and honest limits | x/n, baseline, p95 on actual hardware |

**Backup:** local video (captioned, <2 minutes), three real stills embedded in PPT/PDF, QR/URL only if allowed by current portal, and a `make demo` script. The deck must remain understandable if the video isn't accessible.

---

## 9. Development roadmap: two people, evidence gates and deadlines

### 9.1 Responsibility split

| Track | Developer A — engine/data | Developer B — product/workflow |
|---|---|---|
| Primary | Domain schemas, source/rules, compiler/closure, validation backend, benchmark runner | Vite/React, label templates/renderer integration, workflow/approvals, trace UI, test oracle/injector |
| Integration | Own compiler API contract, publish test fixtures | Mock API against contract, integrate daily |
| Independent checks | Audit B's test injector; cannot silently change oracle after results | Build expected-impact oracle **without using A's compiler outputs** |
| Joint | Security, acceptance criteria, deep bug fixes, external review, slides and rehearsals | Same |

Every task has **owner, interface, acceptance test, evidence**. Keep pull requests small; review the other person's tests. Freeze the API contract early, and keep the demo fixture runnable daily.

### 9.2 Dates, deliverables and go/no-go decisions

| Dates (IST, 2026) | Deliverable | Acceptance gate / contingency |
|---|---|---|
| **21–24 Nov** | Repo, DB and migrations, real public seed with source hash + synthetic fixture, **10 starter rules with fixtures**, API contracts, UI shell, **GS1 encode → decode → parse round-trip test passing by 22 Nov**, named owner checks all 10 rule citations against eCFR/EUR-Lex (~10 min per rule) | One known label element traceable fact → rule → required output; `make seed` works |
| **25–29 Nov** | **Full vertical slice:** change → compiler → closure → impact API → drafted/rendered PDF → UDI check → RA/QA approval → release pack | **P0 demo checkpoint 29 Nov**: run offline end to end. If fail, stop P1 features and fix. |
| **30 Nov–3 Dec** | P1 features only after gate: rule versioning/drift, OCR/selected symbol checks, glossary, **AODCL two-excerpt source-grounded candidate + counterexample lab**; independent oracle, mutation tests | Second scenario or strong first scenario with multiple edge classes; compiler vs manual oracle |
| **4–6 Dec** | Baselines, T1/T2/T4/T5, fix critical defects, freeze manifest, capture raw metrics | **Feature freeze 6 Dec**. Reduce dataset/feature breadth if test integrity suffers; never invent accuracy. |
| **7–9 Dec** | User experience improvements, p50/p95, offline fallback, evidence PDF style, captions and recorded demonstration | Two clean demo runs, one deliberate failure, no hidden manual steps |
| **10–11 Dec** | 10-slide deck, external cold read if available, technical Q&A rehearsal, artifact size check | Slides supported by real evidence and built/simulated/planned labels |
| **12 Dec** | Submission upload by team leader, reopen file and verify receipt | Deck in permitted format, file size and name checked live against portal |
| **13 Dec** | Contingency only | Reported close 11:59 PM IST; don't depend on last-minute upload |

**Correct day/date note:** 21 Nov 2026 is **Saturday** (the original research daily schedule called it Friday). Milestones here are given by dates, not incorrect weekdays.

### 9.3 Development checkpoints & kill criteria

- **Gate G0 (24 Nov):** source-qualified 10-rule sample (each citation checked against the official text and recorded with clause, date and reviewer by a named team member; unverified rules cannot be approved), explicit synthetic/public sources, a known test oracle and a runnable seed. Otherwise narrow the rule set.
- **Gate G1 (29 Nov):** `simulate_change → obligations → rendered draft → scoped validation → role approval → proof pack` works on one full demo case without Gemini. Otherwise stop artwork polish and advanced LLM work.
- **Gate G2 (3 Dec):** a second independent change/fault scenario runs, misses/false alerts logged; if AODCL source-span or independent fixture checks fail, defer AODCL rather than relaxing P0. Otherwise freeze the first working scenario and spend effort on validation.
- **Gate G3 (6 Dec):** impact ablation and T4 gate negative tests pass, a held-out manifest is frozen. Otherwise reduce from stretch 300/600 to credible minimum and disclose it.
- **Gate G4 (10 Dec):** complete slides can be understood without oral narration or video. Otherwise remove speculative charts and prioritize true evidence.

**Do not pursue a third device family, another model framework or extra AI agents during the remaining window.** A negative finding is an acceptable scientific result; a fabricated positive finding is not.

---
## 10. Round 2 presentation — ten-slide evidence-first structure

The portal reportedly requires **10 slides**, an implementation roadmap, file type **PPT/PPTX/PDF** below **5 MB**, and upload by the **team leader**; confirm the latest in your account before export. The exact final filename should match the portal, not be inferred from old seasons. Keep supporting diagrams/results in a separate allowed annexure **only if rules explicitly permit it**; otherwise the deck itself must contain the essential evidence.

| # | Slide title | Exact content / evidence | Question it should answer |
|---|---|---|---|
| 1 | **LabelTwin: No Required Label Element Left Behind** | Case 4 + one user/change + measured headline only if achieved | What decision improves? |
| 2 | **Where the 18-Step Process Fails** | Manual steps 4–7, 9 and 15; FMEA labeled team estimates; sourced context | Why is change impact hard? |
| 3 | **Our Engineering Difference: Obligation Closure** | Old where-used/artwork-diff vs compiled unmet/orphan/value/justification comparison | What exactly did our team build that is not a generic chatbot? |
| 4 | **One Change, End to End** | Real screenshots from one flow: input → impact → revision → gated release | Does the prototype actually work? |
| 5 | **Architecture & AI Safety Boundary** | Real vs synthetic vs proposed modules; core pipeline; latency and hardware | What runs, and what does not? |
| 6 | **AI Obligation Discovery → Challenged Rule → Human Decision** | Evidence-span-linked candidate, contrastive pass/fail and abstention, rule activation only after review; if not built, show deterministic source-qualified rule instead | What engineering value does AI add without making unsupported legal decisions? |
| 7 | **Benchmark: Same Inputs, Fair Baselines** | B2 vs full **unmet impact recall**, by-class defects, CIs, raw counts and manifest hash | What evidence supports the innovation? |
| 8 | **Failure, Recovery, and Why-Am-I-Here Trace** | Controlled corrupted identifier or missing phrase, blocked gate, trace chain, ledger check | What happens when inputs are bad? |
| 9 | **Feasibility and Cost per Change** | Local/free-tier architecture, reviewer effort, pilot integration, low/base/high sensitivity | Could an engineering organization pilot it? |
| 10 | **Built / Simulated / Roadmap → Pilot Plan** | Delivered vs future, regulatory limits, next acceptance gates and demo link (if allowed) | What support would turn it into a real pilot? |

**Economics method:**

```text
Estimated net benefit per accepted change =
    (manual staff minutes - assisted staff minutes) / 60 × loaded hourly rate
    - incremental compute/hosting cost - expected correction/maintenance cost

Break-even changes/month = fixed monthly cost / net benefit per change
    (only when the per-change net benefit is positive)
```

This is a **scenario model**, not proof of real industrial savings. Display low/base/high assumptions; if review time is not measured, mark it `ASSUMED — NOT MEASURED`.

### 10.1 Final submission checks

- [ ] Exactly the slide count specified in the live Season 4 portal; all 7 evaluation criteria represented.
- [ ] Every claimed metric has a run ID, sample size/denominator, split definition, hardware and date.
- [ ] Every data/source/render is labeled `[PUBLIC]`, `[SYNTHETIC]`, `[SIMULATED]`, `[BUILT]`, or `[ROADMAP]` appropriately.
- [ ] No unsupported “compliant”, “FDA approved”, “100% accurate”, or “Part 11 certified” claims.
- [ ] Slide 3 demonstrates **baseline vs compiler** without a strawman.
- [ ] Slide 7 shows **at least one miss/failure** if observed, not just favorable averages.
- [ ] Video and artifact links open signed out; deck remains meaningful if links fail.
- [ ] PDF/PPT has readable text, tested fonts, filename/format/size checked against portal.
- [ ] Team leader completes and **reopens** the submission before internal deadline 12 December.

---

## 11. Risk register and explicit stopping rules

| Risk | Signal to detect it | Mitigation / exact stop decision |
|---|---|---|
| Rule authoring is too slow | <10 source-qualified fixtures by 24 Nov | Use 5–10 high-value rules; defer proposer and expansions |
| Source interpretation incorrect | Reviewer disagreement / ambiguous clause | Mark `JUDGMENT_REQUIRED`; don't activate rule; no release claim |
| Compiler circularly validates its own data | Oracle mirrors implementation; unseen performance drops | Recreate oracle independently; report disagreements; reduce claim |
| Where-used baseline is unfairly weak | Baseline lacks available relations or was artificially limited | Specify strong baseline contract before results and report improvements fairly |
| Free Gemini tier unavailable/rate-limited | 429, model not free, region restriction | Deterministic templates; locally cached **labeled** AI example; don't pay without explicit budget change |
| Barcode library can't round-trip GS1 DataMatrix | Decode fails GS1 AI/FNC1 or variable-length separator tests | Test Zint + zxing-cpp early; choose another proven local encoder, never fake verification |
| Regulatory symbol artwork license unclear | Need restricted ISO glyphs | Use clearly marked schematic placeholders or licensed institute assets |
| EU/US rules demand human judgment | Requirement is qualitative or exemption dependent | Always escalate; narrow rule coverage |
| German/French phrase not validated | No human terminology approval | Use curated demo phrases; block unapproved phrases; disclose no linguist validation |
| Heavy OCR/render consumes free API memory | API OOM/restart, p95 unacceptable | Run workers locally; hosted demo only thin API; include recorded fallback |
| Dataset duplicates inflate metrics | Same product family in dev and test | Group split; show effective independent n; use cluster-aware CIs |
| Security issue in public preview | Public data leakage or role bypass | Keep synthetic only; restrict mutating endpoints; disable public demo if unresolved |
| Stale approval after product/rule change | Artifact hash no longer matches signatures | Reject release, invalidate approval, revalidate |
| Audit hash-chain overclaim | Hashes can be recomputed by privileged attacker | Describe as tamper-evident *demo*, not immutable regulated storage |
| UI is incomplete near freeze | Four P0 views not integrated by 3 Dec | Reduce P1 polish, keep functional Streamlit or basic React fallback |
| Reported target missed | T1/T2 results below target | Report observed performance, root cause and limit; no target-as-achieved language |
| Time runs out | G1 not green by 29 Nov | Stop scope expansion and ship the narrow tested end-to-end slice |

**Additional regulatory/engineering/competition red-team findings, including 28 concrete jury questions and evidence-bounded answers, are preserved in §16.6.** Those are preparation questions and hypothetical reviewer perspectives, **not actual TELIPORT judge feedback**.

### 11.1 Expert red-team questions to rehearse

1. Who wrote and verified the rule library? What happens when the regulation is ambiguous?
2. Why would existing Kallik where-used or GlobalVision artwork comparison miss your primary test case?
3. Does your **comparison** give those alternatives fair available inputs?
4. How can you prove a missing obligation if your own rule library omits the regulation?
5. What percentage of your “regulatory coverage” is actually encoded and independently reviewed?
6. Did you test **newly required** elements separately from normal field mismatches?
7. How do you distinguish a benign extra branding element from a legally inappropriate orphan?
8. How are multiple simultaneous rules, exceptions, effective dates and conflicting sources handled?
9. What happens if an LLM proposes a hallucinated clause or phrase?
10. Why did you use PostgreSQL instead of Neo4j mentioned in Round 1?
11. Which of SAP/Windchill/ERP/RIM, cloud VPC, Part 11 and line-side camera is **really integrated**?
12. Who built the held-out oracle, how many disagreements occurred and how were they fixed?
13. Are 600 faults actually 600 statistically independent observations?
14. What happens if decoding/OCR returns no result, or a reviewer edits an already signed file?
15. What is the result if the judge supplies a GTIN you have never seen?
16. What does the prototype do without Gemini or Internet?
17. Can the same input produce the same result twice? Which hashes are stable?
18. What is actual p95 full-task latency, and on which laptop/server?
19. Do the reported time/cost savings include human review, corrections and maintenance?
20. What evidence would convince you to abandon or narrow this particular approach?

**Kill/pivot criterion:** If a *strong*, fair enhanced-baseline system consistently detects newly unmet obligations as well as the compiler at lower cost, we should not falsely call omission detection novel. Shift differentiation toward **field-level provenance, reliable regulatory versioning, approved release controls and lower variance**, supported by evidence.

---

## 12. Manual-process coverage and FMEA context

### 12.1 Mapping the official 18-stage process to real MVP boundaries

| # | Official current step | LabelTwin plan | State |
|---|---|---|---|
| 1 | Product/design information | Structured CSV/JSON and simulated PLM ingest with source revision | P0 automated |
| 2 | Product understanding | Typed facts, units, required/unknown attributes | P0 automated + review |
| 3 | Applicable markets | Simulated RIM-to-market applicability | P0 automated |
| 4 | Regulatory assessment | Approved scoped rules; AI draft proposer optional | P0 human-governed / P1 AI |
| 5 | Gap assessment | Compile obligations and check existing label closure | P0 automated |
| 6 | Identify labeling gaps | Unmet/orphan/value/justification classification | P0 automated |
| 7 | Gap addressal | Required action list with justification | P0 automated + engineer review |
| 8 | Content development | Approved phrases and structured slot fill | P0 deterministic / P1 AI proposal |
| 9 | Redline/artwork modification | Render new artwork and redline | P0 automated |
| 10 | Stakeholder review | Evidence-ranked review queue | P0 human decision |
| 11 | Regulatory/quality approval | Two authorized demo reviewers | P0 human |
| 12 | Label revision | Controlled revision and content hash | P0 automated |
| 13 | Change order creation | ECO-style record linked to all impacted variants | P0 automated |
| 14 | Document/configuration control | Versioned artifact manifest and audit events | P0 automated |
| 15 | Final quality check | Scoped checks plus QA approval | P0 mixed |
| 16 | Label release | Server-enforced gate; controlled demo output | P0 automated gate + human approval |
| 17 | Manufacturing | Export print-ready-like file, **not real line clearance** | P2 / simulated handoff |
| 18 | Production implementation | Effectivity tracking and inventory integration | P2 / roadmap |

The earlier slide's “10 automated / 5 AI-assisted / 3 human sign-off” is a **proposed allocation**, not an observed reduction in labor. Round 2 may refine the allocation and must mark **steps 17–18 roadmap**, so “18/18 fully automated” is not claimed.

### 12.2 FMEA assumptions

Keep illustrative hazards such as **missed impacted labels, an omitted critical warning, a stale symbol, UDI mismatch, and wrong revision released**. FMEA severity/occurrence/detection scores and their `RPN = S × O × D` are **team judgments**, not FDA-derived probability estimates. Never present “RPN 280 → 32” as an achieved improvement without independently justified inputs and a measured failure/review process. Medical-device risk assessment and clinical risk acceptability require qualified experts; the demo's severe/critical prioritization is an engineering triage aid only.

---

## 13. What is built, simulated, tested, planned — status ledger

This status ledger must be updated as the work proceeds. **As of 21 November 2026, all features below are planned; none is asserted to be delivered in this document.**

| Capability | Priority | Current at spec creation | Required evidence to mark `BUILT` |
|---|---|---|---|
| Product importer / versioned snapshots | P0 | PLANNED | Seed script + DB records + ingestion tests |
| Approved rule DSL and fixtures | P0 | PLANNED | Source register + schema + pass/fail fixture log |
| Obligation compiler / four-way diff | P0 | PLANNED | API response + independent truth comparison |
| Impact UI and where-used comparison | P0 | PLANNED | Live run showing exact affected variants |
| Approved phrase/template label renderer | P0 | PLANNED | Saved actual PDFs/PNG and layout check |
| GS1 DataMatrix encode/decode | P0 | PLANNED | Actual decoded barcode from generated image, match log |
| Validation and fail-safe release | P0 | PLANNED | Successful case + blocking negative test |
| RA/QA approval and audit ledger | P0 | PLANNED | Server-side roles + stale-hash negative test |
| Evidence pack and why-trace | P0 | PLANNED | Downloadable manifest and verified links |
| Independent oracle + benchmark | P0 | PLANNED | Frozen manifest, raw predictions and errors |
| AODCL grounded candidate + contrastive challenge | P1 | PLANNED | source snapshot/span proof, schema tests, positive/negative fixtures, explicit abstention + reviewer decision, A0/A1/A2 comparison |
| Realistic multi-language glossary/OCR | P1 | PLANNED | Approvals, tests and boundary documentation |
| Real commercial connectors / live regulator crawl | P2 | ROADMAP | Not part of Round 2 proof |
| Production QMS / Part 11 validated deployment | P2 | ROADMAP | Not part of Round 2 proof |

---

## 14. First five coding tasks (agent-friendly)

**Before generating hundreds of files, complete these in order and commit after each green gate.**

1. **Project skeleton:** Vite React/TS app, FastAPI app, SQLite by default (PostgreSQL via `DATABASE_URL`, Docker Compose optional), `.env.example`, lint/tests, Alembic migrations, `/health` and `python scripts/dev.py setup`. Include the GS1 encode → decode → parse spike (see §4.1). No AI integration yet.
2. **Sample data + rule fixtures:** synthetic CVC variants, small public GUDID attribute sample with provenance, two markets, three language samples, 10 scoped rules with source/citation metadata and pass/fail fixtures.
3. **Pure compiler + closure:** implement `compile_obligations()` and `closure_diff()` with tri-state applicability, conflict/judgment handling, full portfolio recompile, deterministic test outputs and the first independent expected-impact oracle.
4. **One vertical slice:** import → change → impact → approved-phrase label draft → PDF+GS1 DataMatrix → readback/verify → RA/QA review → evidence JSON/ZIP; one deliberate failure blocks release.
5. **Fair baseline + benchmark runner:** B2 where-used, B1 artwork diff, same input/oracle, first 20+ held-out change events, raw CSV and comparison charts; only then add Gemini proposal and UI polish.

### 14.1 Prompt for Codex / coding assistant

> Read `PROJECT.md` completely. Treat P0/P1/P2, regulatory safety, evaluation independence and the chosen obligation-closure algorithm as binding project constraints. Do not build everything at once and do not modify P0 scope without explaining the trade-off. First propose a file-by-file plan for **Task 1** only. Implement minimal runnable code and tests, show actual commands and test output, and stop at the acceptance gate. Always distinguish real/public data, synthetic fixtures, simulated adapters and future integrations. Keep deterministic compliance checks and release logic independent of Gemini. Never claim medical-device regulatory certification or conflate our test pass with legal compliance.

### 14.2 One-week implementation discipline

- Do **not** ask a coding agent to “build the full hackathon project” in one prompt. Give one engine or contract, then inspect diffs and run tests.
- Require SQL migrations, typed schemas, unit tests, one failing test fixed, and a short PR note per feature.
- Never allow an agent to guess legal requirements, fabricate regulatory citations or silently fetch restricted standards.
- Review AI-generated security and auth code manually; test role bypass and stale approvals.
- Keep a working local demo script at all times, including after merges.

---

## 15. Source register and evidence levels

### 15.1 Team-provided primary materials

1. **Official Case Study 4** — `Case Study 4_HLS_End-to-End Medical Device Labeling Automation Management.pdf`, eight pages. Core references: p. 3 traditional 18-stage process; pp. 4–5 failure modes; p. 6 seven evaluation criteria and recommended steps; pp. 6–7 potential technologies; p. 8 source links.
2. **Shortlisted Round 1 proposal** — `Sandeep_Zenith1007_IndianInstituteofInformationTechnologyKottayam.pdf`, two pages. Source of the LabelTwin name, five stages, initial CVC example, stack, and test targets.
3. **Winner research** — `TELIPORT_Research_and_Round_2_Strategy.docx`, 14 pages, dated 21 Nov 2026. Historical evidence of podium approaches, explicit uncertainties and advice to benchmark a complete task.
4. **Research & engineering selection document** — `LabelTwin_Round2_Research_and_Build_Decision.md` (906 lines, 21 Nov 2026). Source of **C14 obligation closure**, alternatives, competitor matrix, technical pseudocode, rule and test plan, adversarial review.
5. **Earlier implementation specification** — original `PROJECT.md` (508 lines, 21 Nov 2026). Source of local-first/free-tier stack, deployment caveats, API/database scaffolding, security and two-person integration practices.

### 15.2 Authoritative regulatory and technical starting points

- FDA device labeling overview: https://www.fda.gov/medical-devices/device-labeling/general-device-labeling-requirements
- eCFR general device labeling: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-801
- eCFR UDI: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-830
- eCFR electronic records/signatures: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11
- FDA QMSR: https://www.fda.gov/medical-devices/postmarket-requirements-devices/quality-management-system-regulation-qmsr
- EU MDR: https://eur-lex.europa.eu/eli/reg/2017/745/oj (verify currently applicable consolidated version)
- EC EU UDI: https://health.ec.europa.eu/medical-devices-topics-interest/unique-device-identifier-udi_en
- ISO 20417:2026 metadata: https://www.iso.org/standard/88714.html
- ISO 15223-1 standard metadata: https://www.iso.org/standard/77326.html
- ISO 15223-1 Amendment 1:2025 metadata: https://www.iso.org/standard/86270.html
- IMDRF labeling principles: https://www.imdrf.org/documents/principles-labelling-medical-devices-and-ivd-medical-devices
- Public FDA UDI API: https://open.fda.gov/apis/device/udi/ ; AccessGUDID: https://accessgudid.nlm.nih.gov/download
- FDA recall API: https://open.fda.gov/apis/device/recall/
- GS1 General Specifications: https://www.gs1.org/standards/barcodes-epcglobal/gs1-general-specifications
- TELIPORT Season 4 portal: https://gradpartners.in/e/Tata-Elxsi-TELIPORT-Season-4-347

### 15.3 Competitive/historical references — use conservatively

- Tata Elxsi FY27 fact sheet (HelixTwin, VOIDx, Destiny descriptions): https://d1y69b020rytqm.cloudfront.net/PDF/Financial-Statements/July2026/Fact-Sheet-Q1-FY26-27.PDF
- Kallik product/where-used (vendor description): https://www.kallik.com/taxonomy/term/23
- Loftware medical-device labeling: https://www.loftware.com/industries/medical-device
- GlobalVision: https://globalvision.co/
- Siemens Teamcenter label/UDI product material: https://blogs.sw.siemens.com/teamcenter/plm-for-med-dev-labeling-and-udi/

**Evidence standard:** Marketing pages establish what vendors advertise, not everything they can or cannot do. Organizer awards establish placements, not winners' source code/accuracy. A paywalled standards overview establishes publication metadata, not the full enforceable requirement. Our own synthetic test results establish **prototype engineering behavior under defined fixtures**, not regulatory certification or a real manufacturer's production outcome.

---

## 16. Detailed evidence and selection annex — integrated from Document B

> **Source and status.** This annex imports the substantive sections that were more detailed in the research-and-build-decision document. It is deliberately retained **inside this master file**, so the team no longer needs to switch specifications. Historical rankings and vendor features are reported as attributed research, not as verified technical implementations; numerical decision scores are **internal subjective analyses**, not official Tata Elxsi judging marks. Medical-device requirements and paywalled ISO text need qualified review before any rule is treated as approved. When an appendix proposal conflicts with the narrower P0 plan, **the P0 plan controls**.

### 16.1 Detailed official Case Study requirements and evidence matrix

| # | Requirement | Src | Business importance | Risk if unmet | LabelTwin implementation | Validation method |
|---|---|---|---|---|---|---|
| R1 | Process map of manual activities and bottlenecks | p.6 | High (explicit step) | Jury sees no problem understanding | AS-IS 18-step map (§16.3, §12.1), automation tags per step | Peer review; map each step to a module or a human role |
| R2 | RCA/FMEA → Automation Opportunity Matrix | p.6 | High | Weak criterion 1 | FMEA plus automation-opportunity matrix (§16.3) | RPN labeled [I]; FDA recall root-cause counts [M] as context |
| R3 | Change impact: impacted labels, markets, actions | p.3, p.5 ch.2, p.6 #3 | Very high ("key risk") | Missed label means non-compliant product | **Obligation compiler plus bidirectional closure** | Impact recall/precision vs oracle; ablation vs where-used |
| R4 | Regulatory monitoring (FDA, MDR, global) | p.3, p.7 #5 | High | Late detection | Versioned rule store; LLM *proposes* rule diffs from new text; RA approves | Rule-proposal acceptance rate on a held-out set of real clauses |
| R5 | Label content generation (compliant text, safety statements) | p.6 #1, p.6 step 4 | High (criterion 3) | Weak "Label Design using AI" | Constrained generation: phrase-library selection, slot fill, auto-layout | 0 unapproved phrases emitted; layout constraint checks |
| R6 | Symbol management (applicability, version, placement, text) | p.5 ch.3 | High | Wrong or outdated symbol | Symbols are obligations derived from attributes × market × standard version; glossary obligation for US stand-alone symbols | Symbol obligation tests; template matching on render |
| R7 | UDI management | p.2, p.4 | Very high (patient safety, traceability) | Misidentification | GS1 AI parse, check digit, date format, barcode = HRI = PLM = GUDID | 100% on injected UDI faults (target) |
| R8 | Multi-language content | p.2, p.4 ch.3 | High | Translation safety risk | Approved translation memory only; glossary term consistency; LLM proposals flagged unapproved | Term-consistency tests; injected mistranslations |
| R9 | Artwork verification, redlining | p.5 ch.6, p.6 #4 | High | Human-dependent visual QA | Render vs twin (text layer, OCR, barcode, symbol) plus revision redline | Detection recall on visual faults |
| R10 | Repetitive review automation | p.5 ch.7 | High | Reviewer fatigue | Deterministic gate covering product number, manufacturer, symbols, UDI, dates, warnings, language, formatting | Same faults measured against a timed manual checklist |
| R11 | Traceability: why each element exists | p.5 ch.8 | Very high (criterion 7) | Audit failure | Element → obligation → rule clause + source → attribute (PLM rev) → approval → ECO | Trace completeness = 100% of rendered elements have a full chain (target) |
| R12 | Multiple sources of truth | p.5 ch.4 | High | Copy/paste errors | Simulated PLM/ERP/RIM connectors feed one versioned attribute store; conflicts become explicit "conflict" obligations | Injected attribute conflicts detected |
| R13 | Variant explosion | p.5 ch.9 | Medium-high | Combinatorial misses | Compiler runs per (SKU × pack level × market × language) | Scale test: N variants compiled, latency |
| R14 | Approval and release workflow | p.3 steps 10–16 | High (end-to-end) | Shallow demo | RA/QA approval with Part 11-*style* signature manifestation; ECO record; release gate | Gate cannot be bypassed (negative tests) |
| R15 | Predict compliance risk before release | p.3, p.7 #8 | Medium-high | "Innovation" pillar unaddressed | Pre-release closure check plus severity tiering (ISO 14971 hazard links). *No ML risk model in MVP* | Every blocked item carries a severity and an evidence pointer |
| R16 | Measure time, error, compliance, cost | p.6 | High (criterion 6) | Unverifiable claims | Benchmark harness with baselines and ablations | Reported with denominators and CIs |
| R17 | Manufacturing print readiness and production release | p.3 | Medium | Lifecycle gap | Released, hash-locked label package (PDF + data + manifest); line-side check is roadmap | Package hash verified at "print" step |
| R18 | Patient safety: prevent errors reaching market | p.3, p.5 | Very high | Core purpose | Critical-severity failures hard-block release | 0 missed critical faults (target) with an upper bound |

### 16.2 Complete Round 1 claim/commitment audit

Codes: **1** essential concept (unchanged) · **2** required capability · **3** implementation that can be optimized · **4** stretch/postpone · **5** assumption to verify · **6** target needing proof · **7** potential overclaim.

| Round 1 item | Class | Status today | Treatment in Round 2 |
|---|---|---|---|
| "Compliance digital twin for every medical-device label" | 1 | Concept | Kept. Made precise as the obligation graph |
| "Change a product field or a regulation → every affected label found, redrafted, verified, released audit-ready" | 1 | Concept | Kept as the demo spine |
| "600 label versions per change (30 × 20)" | 5 | Arithmetic from brief's "30+ labels, 20+ languages" | Keep, phrased "up to ~600 label–language combinations in the brief's example" |
| "3,331 FDA device recalls with a labeling root cause" | 5/7 | Re-measured [M]: 3,339 recall *records* across five openFDA labeling root-cause categories (Error in labeling 898, Labeling design 868, Labeling Change Control 607, Labeling mix-ups 574, Labeling False and Misleading 392), data updated 2026-11-19 | Update the number. Say "product-level recall records", not "recalls". Records are per product, so one recall event can create several records |
| FMEA rows using FDA counts 606/574/1,759 | 5/7 | 607 and 574 match. 1,759 ≈ Error in labeling + Labeling design (1,766) [M] | Recompute. Label the mapping as our interpretation |
| RPN "280→32", "216→18", "252→28" | 7 | Team estimates | Must be marked [I]. Never present as measured |
| "18 steps … 10 automated, 5 AI-assisted, 3 human sign-off" | 3 | Design allocation | Keep. Re-derive the allocation in §16.3 |
| EU MDR Annex I §23, Art. 27 UDI, "EUDAMED mandatory 2026" | 2 | Verified: four modules mandatory from 28 May 2026 ([EC][eudamed]) [V] | Keep. Be precise: *four* modules (Actor, UDI/Device, NB & Certificates, Market Surveillance) |
| US 21 CFR 801, 830, GUDID, Part 11, QMSR §820.45 | 2 | QMSR effective 2 Feb 2026. §820.45 keeps labeling inspection/mix-up controls ([FDA QMSR][qmsr]; [eCFR 820.45][e82045]) [V] | Keep |
| Japan PMD Act e-labeling (2021) GS1 code → e-IFU | 5 | Verified for electronic package inserts, in force 1 Aug 2021 ([PMDA][pmda]) [V] | Roadmap market only |
| China NMPA Decree No. 6 | 5 | Not re-verified in this session | Roadmap only. Verify before citing on a slide |
| ISO 15223-1 + Amd 1:2025 | 2 | Verified: the amendment adds an "authorized representative" term and makes EC REP non-region-specific ([ISO][iso15223a1]) [V] | **Use as the real regulation-change demo** |
| ISO 20417:2026 | 2 | Verified: 2nd edition, published 2026, replaces 2021 ([ISO][iso20417]) [V] | Keep |
| IMDRF N52, GS1 | 2 | In the brief's references | Keep |
| ISO 14971 warnings as risk controls; IEC 62366-1 label = UI | 2/3 | Sound principle | Keep: hazard IDs on warning obligations |
| "Every clause becomes a versioned, testable rule" | 1/6 | Concept | Keep, but scope it: MVP encodes a *bounded, listed* clause set, not "every clause" |
| Knowledge graph single source of truth (PLM, ERP, RIM, past labels) | 1/3 | Concept | Kept as the obligation graph. Connectors simulated |
| LLM reg-watch drafts rule, RA approves | 2 | Concept | MVP: LLM proposes a rule diff from a pasted clause; there is no live crawler |
| GenAI label designer, approved phrases only, auto-layout per pack and language | 2/3 | Concept | MVP: phrase selection + slot fill + constraint layout for 2 pack levels |
| 3-layer check: rules + vision (OCR, symbols, barcode) + language QA → auto-redline | 2 | Concept | MVP: rules + text/OCR + barcode + glossary QA. Symbol detection by template matching |
| "Unsure → human review", Part 11 e-signature, auto ECO, line-side camera | 2/4 | Concept | Abstain → human review (MVP). Part 11-*style* signature (MVP, not validated). ECO record (MVP). Line-side camera (roadmap) |
| Customer VPC, self-hosted open-weight LLM | 3 | Design | Deployment target. MVP uses a provider-agnostic LLM interface on synthetic/public data only |
| Connectors SAP, Windchill, Teamcenter, Veeva RIM | 4 | None | Simulated JSON/CSV adapters, clearly labeled |
| Neo4j + PostgreSQL + append-only audit ledger | 3 | None | PostgreSQL system of record (graph tables), hash-chained ledger. Neo4j optional read mirror (rationale in §4.1) |
| "5.18 M real device records (FDA GUDID)" | 5 | Verified [M]: 5,182,695 UDI records, openFDA, updated 2026-11-02 | Keep. These are records, not label artwork |
| "59.5k FDA recalls → risk model" | 7 | 59,705 recall records [M]. No label-level ground truth for a predictive model | **Defer the ML risk model.** Use deterministic severity tiering instead. Recall data only motivates the work |
| Synthetic renders → YOLO symbol detector | 4 | None | Defer. Template matching suffices for our own renders |
| PaddleOCR · ZXing · Python · Streamlit | 3 | None | Keep the OCR/ZXing family. Replace Streamlit with a React UI if capacity allows; Streamlit is an acceptable fallback |
| Test set 300 labels on GUDID records, 600 planted errors, 8 types | 6 | Not built | Keep and extend to 10 fault classes plus a change-impact set |
| "0 missed critical errors" | 6 | Not measured | Target. Report the upper confidence bound (rule of three) |
| Rule engine 100% unit-tested, OCR ≥99.5%, symbols ≥97%, GUDID match 100%, glossary 100%, caught ≥98%, false alarms ≤5%, review time −60% | 6 | Not measured | Keep as targets. Review time needs a timed study, otherwise report "not measured" |
| "600 errors → 98% recall ±1.1% (95% CI)" | 6/7 | Arithmetic correct under independence: 1.96·√(0.98·0.02/600) ≈ 1.12% | Note that faults cluster within 300 labels, so the CI widens. Use a cluster bootstrap |
| "LLM is advisory; validated gate is rule engine; pinned model; frozen regression tests (FDA CSA, GAMP AI 2025)" | 1 | Principle | Kept as a governance pillar. CSA and GAMP references not re-verified here; check before the slide |
| Label mock: CVC-7020, 7 Fr, 20 cm, STERILE EO, Rx only, LOT, 2028-11-30, EN/DE/FR, UDI (01)00614141123452(17)281130(10)A1B2C3, CE 0123 | 3 | Mock | GTIN 00614141123452 has a valid GS1 check digit [M]. 0614141 is GS1's example company prefix, which suits a demo |
| "German up to 35% longer → AI re-flows, keeps min. font" | 5 | Heuristic | Label as assumption. Layout engine enforces a minimum font size |
| "Warning → hazard H-07: why am I here?" | 1 | Concept | **Centerpiece of the trace view** |
| "UDI: check digit ✓ · barcode = text = ERP = GUDID ✓" | 2 | Concept | MVP |
| "PREDICT ML risk score (FDA recall data)" | 4/7 | Concept | Replaced by pre-release closure + severity. ML is roadmap |
| "VS. TODAY … LabelTwin works upstream … feeds those tools" | 1 | Positioning | Kept and sharpened (Deliverable 3) |
| "Hash-chained links, every AI draft logged, 1-click trace pack" | 2 | Concept | MVP |
| "Round 2 MVP: 1 device family, US + EU, 3 languages → pilot" | 1 | Plan | **Binding MVP scope.** Kept exactly |

**Preserving deferred capabilities without overclaiming.** Slide 10 carries a "Built / Simulated / Roadmap" legend, and every Round 1 item appears in one of those three columns.

### 16.3 Full AS-IS workflow, FMEA and automation-opportunity evidence

| Step | Current method (human) | Inputs | Output | Failure mode | Consequence | Automation potential | Human role kept | Validation |
|---|---|---|---|---|---|---|---|---|
| 1 Product/design info | Engineer exports specs and BOM from PLM | PLM item, BOM | Spec sheet | Wrong revision exported | Label built on stale data | **Auto**: connector pulls attribute + revision | Product owner owns data | Revision pinning test |
| 2 Product understanding | Labeling eng. reads specs | Specs, IFU | Attribute list | Misread attribute (sterile? latex?) | Missing obligation | **Auto**: typed attribute schema | — | Schema validation |
| 3 Identify markets | Spreadsheet of registrations | RIM, sales | Market list | Market missed | Non-compliant shipment | **Auto** from simulated RIM | RA confirms | Market list diff |
| 4 Reg. requirement assessment | RA reads regulations and standards | Regs, standards | Requirement list | Missed or outdated clause | Non-compliance | **AI-assisted**: LLM proposes rule, RA approves | **RA approval** | Rule fixtures, source link |
| 5 Gap assessment | Compare requirements to label | Reqs, current label | Gap list | Omission not noticed | Missing content | **Auto: obligation closure** | — | Closure tests |
| 6 Identify labeling gaps | Manual list | Gap list | Affected labels | Affected label missed | "Key risk" (p.5) | **Auto: impact set** | — | Impact recall |
| 7 Gap addressal | Plan edits | Gaps | Change plan | Wrong fix | Rework | **Auto** action list per obligation delta | Labeling eng. confirms | — |
| 8 Content development | Write or copy phrases | Phrase docs | Draft text | Copy/paste error, unapproved wording | Wrong info | **AI-assisted**: constrained generation from phrase library | Labeling eng. edits | 0 unapproved phrases |
| 9 Redline/artwork | Designer edits artwork, redlines | Draft, template | Revised artwork + redline | Layout overflow, wrong symbol | Illegible or incorrect label | **Auto**: template render + auto-redline | Designer reviews | Layout constraints |
| 10 Stakeholder review | Email PDFs; reviewers compare by eye | Old/new PDFs | Comments | Missed diff, fatigue | Defect escapes | **AI-assisted**: evidence-ranked review queue | **Reviewers** | Reviewer time study |
| 11 Reg/Quality approval | Wet or e-signature | Review pack | Approval | Approval of wrong revision | Version mismatch | **Human**, system-enforced binding to hash | **RA + QA sign** | Signature binds to hash |
| 12 Label revision | Bump revision in DMS | Approved label | New rev | Rev not incremented | Version mismatch | **Auto** | — | Version tests |
| 13 Change order | Create ECO in PLM | Rev, reason | ECO | ECO missing labels | Uncontrolled change | **Auto** ECO draft listing all affected labels | Change board | ECO ↔ impact set equality |
| 14 Doc/config control | Store in DMS | ECO, files | Controlled record | Wrong file controlled | Audit finding | **Auto**: hash-locked package | — | Hash verification |
| 15 Final quality check | QA inspects proof | Proof, checklist | Pass/fail | Human miss | Defect escapes | **Auto** gate + **human** sign | **QA sign** | Fault-injection recall |
| 16 Label release | Release in system | QA pass | Released label | Released before approval | Uncontrolled label | **Auto** gate enforces closure + signatures | — | Negative tests |
| 17 Manufacturing | Print at line | Released file, lot data | Printed labels | Mix-up, wrong lot data | Misidentification (§820.45) | Roadmap: line-side scan vs twin | Operator | — |
| 18 Production implementation | Effectivity date, old stock | ECO | Implemented | Old labels used | Mixed inventory | Roadmap: effectivity tracking | Planner | — |

Allocation (re-derived): **Auto 11** (1,2,3,5,6,7,9,12,13,14,16), **AI-assisted 3** (4,8,10), **Human sign-off 2** (11, 15; step 4 also contains an RA approval inside its AI-assisted step), **Roadmap 2** (17,18), totalling 18 steps. This differs slightly from Round 1's 10/5/3. We present the new split as a **proposed** design allocation (not a measured result) and note that it was refined after build planning.

#### FMEA (illustrative)
S = severity, O = occurrence, D = detection, each on a 1–10 scale. **All S/O/D values are [I] team judgments.** FDA counts are context only [M]. They are not occurrence rates.

| Failure mode | Effect | Cause | Current control | S | O | D | RPN today [I] | LabelTwin control | RPN target [I] |
|---|---|---|---|---|---|---|---|---|---|
| Change misses an affected label | Non-compliant label in market | Manual where-used, spreadsheets | Reviewer memory | 8 | 6 | 7 | 336 | Obligation recompile over full portfolio | 8×3×2 = 48 |
| New obligation not added (omission) | Missing warning or symbol | Diff tools compare old vs new only | Expert reading | 9 | 5 | 8 | 360 | Unmet-obligation detection | 9×3×2 = 54 |
| Stale content remains | Misleading info | No justification record | Periodic review | 7 | 5 | 7 | 245 | Orphan detection | 7×3×2 = 42 |
| UDI HRI ≠ barcode ≠ GUDID | Misidentification, traceability loss | Re-keying | Visual check | 9 | 4 | 6 | 216 | Decode + parse + 3-way match | 9×2×1 = 18 |
| Wrong/outdated symbol | Misuse | Manual symbol selection | Expert | 8 | 4 | 6 | 192 | Symbol obligations from standard version | 8×2×2 = 32 |
| Translation inconsistency | Safety risk | Free-text translation | Linguist | 8 | 4 | 6 | 192 | TM-only + glossary consistency | 8×2×3 = 48 |
| Wrong revision released | Version mismatch | Manual file handling | DMS | 8 | 3 | 5 | 120 | Signature bound to content hash | 8×2×1 = 16 |
| Label mix-up on line | Misidentification | Manual print selection | Line clearance | 9 | 3 | 5 | 135 | Roadmap: line-side scan | Roadmap |
| LLM hallucinated rule or phrase | Wrong content | GenAI | n/a (new risk) | 9 | — | — | — | RA approval, phrase allow-list, fixtures | Must be measured |

#### Automation Opportunity Matrix (value × novelty × measurability × feasibility)
Each scored 1–5 [I]. Ranked by product.
1. **Change impact + omission detection** (steps 4–7): V5 N5 M5 F4 → **500**. *Chosen core.*
2. UDI 3-way verification (steps 9, 15): V5 N2 M5 F5 → 250. *Must-have, low novelty.*
3. Element-level traceability (steps 11–14): V5 N4 M4 F4 → 320. *Falls out of the core.*
4. Constrained label generation (step 8–9): V4 N3 M4 F4 → 192.
5. Artwork-to-twin verification (step 15): V4 N3 M5 F4 → 240.
6. Translation consistency: V4 N2 M4 F4 → 128.
7. Regulatory rule proposal by LLM (step 4): V4 N4 M3 F3 → 144. *Bounded AI role.*
8. Predictive ML risk: V3 N3 M1 F2 → 18. *Deferred, because there is no ground truth.*

The strongest combination of **value + novelty + measurability + end-to-end usefulness + feasibility** is #1, with #3, #2 and #5 attached. That combination is the selected architecture.

---

### 16.4 Historical winners, direct analogues and market landscape

#### Historical winners and competitor analysis

##### 3.1 TELIPORT Seasons 1–3 (verified vs unknown)
Sources: the team's prior research document (rechecked where possible) and the official Q1 FY27 fact sheet, p.17 ([fy27]), which I extracted directly today.

| Season / place | Team | Verified project | Prototype evidence | Unknown |
|---|---|---|---|---|
| S1 1st | AI Illuminators (NIT Agartala) | Automotive domain (participant account) | Not verified | Solution, stack, results |
| S1 2nd | Beelievers (IIT Patna) | Not attributable | Unknown | Everything |
| S1 3rd | Spark (Thapar) | V2V communication prototype (participant-reported) | Team says it worked and was presented | Range, latency, tests |
| S2 1st | mechX Titans (RCOEM Nagpur) | Rail-wagon undercarriage inspection robot | Builder reports CAD, MATLAB arm simulation, trained/tested defect models, fleet comms | Field trial, datasets, metrics |
| S2 2nd | The Cosmos (NIT Raipur) | GenAI-assisted FCW software development | Purpose only | Model, workflow, tests |
| S2 3rd | Evoque (NIT Raipur) | Drone jamming detection/prevention | Concepts only (quantum key, frequency hopping) | Implementation |
| S3 1st | VOIDx | "Autonomous UAV landing system … mechanical gripping, friction-based shock absorption with reverse thrust, and predictive sensor-fusion control" ([fy27] p.17) [V] | Organizer description | Tests, envelope |
| S3 2nd | Destiny | "Reliable takeoff, synchronization, and precision landing on a moving vehicle using a 45° mechanical launch system, multi-sensor fusion, and robust control" ([fy27] p.17) [V] | Organizer description | Tests |
| S3 3rd | 15ELXperts | "A Generative AI–driven multi-agent 'HelixTwin' platform that transforms high-level requirements into compliant, executable digital twins for medical devices, enabling early simulation, risk integration, and faster, regulation-ready design validation" ([fy27] p.17) [V] | Organizer description only | Agents, models, any executed twin, validation |

**Transferable patterns.** These are inferred from the descriptions; the jury's reasoning is unknown.
- Every identifiable podium entry names a **specific mechanism**, not a platform ("friction-based shock absorption", "45° launch system", "requirements → executable twin").
- S3's top two attacked the same brief with **different failure instants** (contact vs launch-to-landing). On a popular brief, own one hard failure precisely.
- Entries **join disciplines at a real handoff** (mechanics + perception; requirements + simulation). Ours: regulation (law) ↔ product data (engineering) ↔ artwork (print).
- AI has **one specific job** in each. No evidence that agent count or model size predicts rank.

##### 3.2 HelixTwin vs LabelTwin

| Dimension | HelixTwin (S3, 3rd) [V from fy27] | LabelTwin (ours) |
|---|---|---|
| Domain | Medical-device *design* engineering | Medical-device *labeling* (information supplied with the device) |
| Input | High-level requirements | Versioned product attributes + market + versioned regulatory rules |
| Twin of | Device behavior ("executable digital twins") | Compliance state of each label: obligations ↔ elements |
| Core engine | GenAI multi-agent generation | **Deterministic obligation compiler + bidirectional closure**. GenAI bounded to rule proposal and phrase drafting |
| Output | Simulation, risk integration, design validation | Impact set, redline, verified artwork, signed release, trace pack |
| Overlap | "Digital twin", "medical devices", "compliant", "risk integration" | Same words |

**Derivative risk:** moderate on vocabulary, low on substance. **Mitigations:**
1. Never describe LabelTwin as "multi-agent GenAI digital twin".
2. Lead with the algorithmic property ("omission-complete impact analysis") and its ablation evidence.
3. One sentence on slide 3: "HelixTwin twins how the device behaves; LabelTwin twins what the law requires the device to *say*, and proves nothing is missing."

##### 3.3 Industry solutions (vendor claims marked; limitations only where evidenced)

| Product | Publicly described capabilities | Source quality | What we can and cannot say |
|---|---|---|---|
| **Kallik Veraciti** | Cloud label and artwork management; component-level storage of artwork and content; phrase library; automated artwork generation; Rules Engine for data population; agile change requests; **"where used" to identify labels affected by a change**; vendor claims "up to 70%" faster change cycles ([Kallik][kallik-wu]; [MDN sponsored][kallik-mdn]) | Vendor / sponsored | Where-used already exists, so "finding affected labels" alone is **not** our differentiator. No public evidence either way on derivation of *new* obligations from attribute × rule changes |
| **Loftware** (Spectrum, Smartflow, Cloud) | Enterprise labeling; UDI support; Part 11/MDR claims; Smartflow artwork workflow, annotation, versioning, text compare, phrase library with translations; PTC Windchill integration for change control and UDI data ([Loftware MD][loftware-md]; [Smartflow][smartflow]) | Vendor | Strong print/workflow/integration incumbent. We should *feed* it, not replace it |
| **GlobalVision Verify** | Character-level text compare, pixel-overlay graphics compare, spell check in 44 languages, barcode/QR grading, braille; Part 11/Annex 11 claims ([listing][gv-sw1]; [GlobalVision][gv]) | Vendor / reseller | Artwork vs reference comparison. It verifies *against a reference*, so the reference must already be correct |
| **Siemens Teamcenter / PTC Windchill** | PLM-based labeling and UDI data management ([Siemens blog][siemens]) | Vendor | Systems of record for attributes. Our connector targets |
| **Rimsys** (RIM) | AI-generated "impacted / not impacted" recommendations for regulatory changes ([Kapstone 2026 guide][kapstone]) | Third-party roundup | Regulatory-change triage exists at the *requirement* level. Not shown down to label element |

**Why would a manufacturer consider LabelTwin?** Not as a replacement for any of the above. The evidenced gap is narrower and defendable. Vendors describe (a) where-used over existing content, (b) comparison against a reference artwork, and (c) regulatory-change triage at the requirement level. None publicly describes a **machine-checkable link from regulation clause → product attribute → required label element → rendered artwork**, with completeness proven in both directions (nothing missing, nothing unjustified) before release. This is a hypothesis about vendor *public* capability, not a proven absence. We say "we found no public description of…", never "competitors cannot".

LabelTwin sits upstream as a **compliance compiler and gate** that exports approved content to Loftware or Kallik and hands GlobalVision a reference it can trust.

##### 3.4 Regulatory facts used by the design

| Topic | Verified fact | Source | Automatable? |
|---|---|---|---|
| FDA QMSR | In effect since 2 Feb 2026. §820.45 keeps labeling/packaging inspection and mix-up controls | [FDA][qmsr], [eCFR][e82045] | The gate *supports* inspection evidence; inspection procedures remain the manufacturer's |
| 21 CFR 801 | General labeling. 801.15 symbols: stand-alone symbols must come from an SDO standard and need a symbols glossary; symbols with adjacent text need none (final rule, effective 13 Sep 2016) | [eCFR 801][e801], [FR 2016][fr2016], [FDA FAQ][fdafaq] | Yes: "stand-alone symbol used → glossary obligation" is a deterministic rule |
| 21 CFR 801 Subpart B / 830 | UDI on label in plain text + AIDC; dates on labels in a specified format; GUDID submission | [eCFR 801][e801], [eCFR 830][e830], [FDA UDI guidance][fdaudi] | Yes: parse, check digit, date format, GUDID match. *Exact clause numbers are verified during rule encoding* |
| 21 CFR Part 11 | Electronic records/signatures: signature manifestation (name, date/time, meaning) and record linking | [eCFR Part 11][e11] | We implement Part 11-*style* controls. Validation remains the deploying company's |
| EU MDR Annex I Ch. III §23 | Label and IFU content requirements (23.2 label, 23.3 sterile packaging, 23.4 IFU) | [EUR-Lex][mdr] | Partly: presence and format checks are deterministic. "Adequate" wording needs experts |
| EU MDR Art. 27 + EUDAMED | UDI system. Four EUDAMED modules mandatory from 28 May 2026; actor-registration transition for legacy devices until 28 Nov 2026 | [EC][eudamed], [HPRA][hpra] | Data match checks yes. Registration itself is out of scope |
| EU e-IFU | Reg. (EU) 2025/1234 amends 2021/2226, broadening e-IFU for professional-use devices; lay-user IFU remains paper | [EUR-Lex][eifu], [Swissmedic][swissmedic] | Yes: "e-IFU used → obligations (indication on label, URL in EUDAMED…)" |
| ISO 15223-1:2021 + Amd 1:2025 | Amendment adds the authorized-representative term; EC REP symbol no longer region-specific | [ISO][iso15223a1] | Yes: versioned symbol rules. **Real demo change** |
| ISO 20417:2026 | 2nd edition, information supplied by manufacturer; replaces 2021 | [ISO][iso20417] | Partly |
| ISO 14971 | Risk management. Warnings as risk controls | Standard (paywalled) | Link warning → hazard ID (data, not judgment) |
| GS1 | GTIN mod-10 check digit; AIs (01) GTIN, (17) expiry YYMMDD, (10) lot, (21) serial, (11) prod. date | [GS1 Gen Specs][gs1], [check digit][gs1cd] | Fully deterministic |
| Japan | Electronic package inserts in force 1 Aug 2021; GS1 barcode on outer box links to e-insert | [PMDA][pmda] | Roadmap market |

**Boundary:** an automated check proves that *an encoded rule* is satisfied. It does not prove that *the regulation* is satisfied. Rule coverage is not certified compliance, and every slide says so.

---

### 16.5 Fourteen concepts and comparative decision audit

#### Fourteen candidate concepts

Each entry covers: problem · core innovation · Round 1 fit · workflow · tech · data · regulatory implications · feasibility/effort (2 devs, 22 days) · demo · metric · differentiation · judge weaknesses. "Stage" marks whether it is a standalone feature (F) or end-to-end (E2E).

**C1 Knowledge-Graph LabelTwin (E2E-capable).** A product–market–rule graph where traversal finds affected labels. *Innovation:* graph propagation. *Round 1 fit:* direct. *Tech:* Neo4j/PG, Python. *Data:* GUDID + synthetic labels. *Effort:* medium. *Demo:* graph lights up. *Metric:* impact recall. *Differentiation:* weak against Kallik "where used". Traversal over *existing* edges cannot find obligations that have no edge yet. *Judge:* "isn't this a where-used query with a graph database?"

**C2 Regulation-to-Label Impact Engine (F → needs E2E wrap).** Ingests new regulatory text, maps it to label elements and variants. *Innovation:* NLP clause → element mapping. *Tech:* RAG, LLM, embeddings. *Data:* regulatory texts (MDR is public on EUR-Lex; ISO is paywalled). *Effort:* medium-high. *Metric:* mapping accuracy (needs expert labels). *Weakness:* ground truth is expensive; overlaps Rimsys-style triage; hallucination risk.

**C3 Self-Validating Label Generator (E2E-partial).** Generates market-specific labels and checks required fields with deterministic rules. *Innovation:* generation and validation share one rule source. *Effort:* medium. *Demo:* strong. *Metric:* faults detected. *Weakness:* covers only steps 8–15 unless change impact is added.

**C4 Agentic Label Lifecycle Platform (E2E).** Agents author, review, prepare audit records. *Innovation:* orchestration. *Effort:* high and brittle. *Validation:* hard (non-deterministic). *Regulatory:* autonomous steps are risky. *Weakness:* the brief itself calls this "Future Vision"; closest to HelixTwin's framing; judges will ask "what did you build beyond prompts?"

**C5 CV Label Verification Engine (F).** Compares approved and revised artwork (text, symbols, barcode, layout). *Innovation:* low against GlobalVision. *Feasibility:* high. *Metric:* very measurable. *Weakness:* "GlobalVision already does this"; finds differences, not omissions.

**C6 Risk-Aware LabelTwin (F).** ML predicts high-risk changes from recall data. *Data problem:* openFDA recalls are not label-level labeled outcomes; there are no negatives. *Weakness:* unvalidatable in 3 weeks; easy to overclaim.

**C7 Multilingual Regulatory LabelTwin (F).** Generates and checks language variants with approved terminology. *Data:* IATE terminology ([iate.europa.eu](https://iate.europa.eu)), but licensing and fit must be checked. *Weakness:* needs linguists for ground truth; demo hard for non-speakers.

**C8 Product Change-to-Release Automation (E2E).** Workflow from change detection to release. *Innovation:* workflow integration. *Feasibility:* medium. *Weakness:* can become "a workflow app" without a distinctive algorithm.

**C9 Compliance Traceability Graph (F/E2E).** Element → product, regulation, risk control, approval. *Innovation:* medium. *Regulatory:* strong. *Weakness:* passive (documents, does not decide).

**C10 Digital Twin with Label Simulation (E2E-capable).** "What-if": simulate a proposed product change before committing it and see the label consequences. *Innovation:* medium-high (preview impact pre-ECO). *Weakness:* only as good as the derivation underneath. It is really a *mode* of C14.

**C11 Human-AI Regulatory Copilot (F).** Chat assistant with evidence-backed answers. *Weakness:* generic GenAI dashboard risk; hard to measure; hallucination.

**C12 Hybrid Enterprise LabelTwin (E2E).** Everything: graph + GenAI + rules + CV + risk ML + agents + workflow. *Round 1 fit:* maximal. *Feasibility:* poor for 2 people. *Weakness:* "wide but shallow"; the research doc's top anti-pattern.

**C13 Label-as-Code Compiler + CI (E2E).** Labels defined as code (templates + data); every change runs a CI pipeline of tests; release = green build + sign-off. *Innovation:* software-engineering discipline applied to labeling. *Feasibility:* high. *Weakness:* the "code" still encodes *what is present*, not *why*. It lacks a regulation-derived completeness notion unless obligations are added.

**C14 Obligation-Closure LabelTwin (E2E).** *Introduced after the research.* It is not a vague hybrid: it takes the *derivation* idea missing from C1, adds C3's shared rule source, C9's trace and C10's what-if mode, plus a thin C5 verification slice against the twin.
- **Problem:** the brief's "key risk is missing affected labels" and "why each label element exists".
- **Core innovation:** labels are *compiled* from (attributes × market × rule-set version) into an obligation graph. Changes trigger recompilation and a four-class bidirectional diff (unmet, orphan, value drift, justification drift). Artwork is verified against obligations.
- **Round 1 fit:** this is exactly "knowledge graph → change impact → GenAI author → 3-layer verify → govern".
- **Workflow:** change → impact → proposals → render → verify → review → sign → release → trace pack.
- **Tech** *(superseded by §4.1: typed DSL with no Python predicates or eval, ReportLab rendering, React UI)*: Python/FastAPI, PostgreSQL, rules in a YAML DSL with Python predicates, WeasyPrint/Playwright rendering, zxing-cpp, Tesseract/PaddleOCR, OpenCV, React or Streamlit, provider-agnostic LLM.
- **Data:** GUDID records (real attributes), synthetic EU attributes, a hand-encoded US + EU clause set, our own phrase library and translations.
- **Regulatory:** deterministic gate; human approval; traceable to clause.
- **Effort:** medium-high but decomposable.
- **Demo:** very strong (omission caught live; baseline misses it).
- **Metric:** impact recall including omissions; fault recall; trace completeness.
- **Differentiation:** structural, provable by ablation.
- **Judge weaknesses:** "who encodes the rules?"; "synthetic data"; "rule coverage is small".

---

#### Comparative decision matrices

##### 5.1 Fit with the official seven criteria (H/M/L, with the reason)

| | Understanding | Reg awareness | Innovation in label design w/ AI | AI/automation platform | End-to-end | Accuracy & validation | Traceability |
|---|---|---|---|---|---|---|---|
| C1 | M | M | L | M | M | M | M |
| C2 | M | H | M | M | L | L (no ground truth) | M |
| C3 | M | H | H | M | M | H | M |
| C4 | M | L | M | H | H | L | M |
| C5 | M | M | L | M | L | H | L |
| C6 | M | M | L | M | L | L | L |
| C7 | M | M | M | M | L | M | L |
| C8 | H | M | M | H | H | M | M |
| C9 | M | H | L | M | M | M | H |
| C10 | H | M | M | M | M | M | M |
| C11 | M | M | L | M | L | L | M |
| C12 | H | M | M | H | H | L (shallow) | M |
| C13 | M | H | M | H | H | H | M |
| **C14** | **H** | **H** | **H** (AI designs the label from obligations) | **H** | **H** | **H** | **H** |

##### 5.2 Round 1 consistency
**Rejection condition:** material contradiction of the accepted concept. *None of the 14 is rejected outright.* C5, C6, C7 and C11 are single-stage, so they would "narrow" Round 1. They are acceptable only as modules. C4 and C12 *preserve* the words but break the "LLM is advisory, rule engine is the validated gate" principle (C4) or the "Round 2 MVP: 1 family, US+EU, 3 languages" scope (C12).

##### 5.3 Weighted matrix (internal weights from the brief prompt. **Not official Tata Elxsi weights**)
Scores are 1–10. Columns are CS = case-study alignment (20), R1 = Round 1 continuity (15), Inn = innovation (15), Fea = feasibility (15), Val = validation (15), Reg = regulatory robustness (10), Demo (5), Cost (5).

| Candidate | CS | R1 | Inn | Fea | Val | Reg | Demo | Cost | **Total /100** | Key justification · most important missing proof · main risk · confidence |
|---|---|---|---|---|---|---|---|---|---|---|
| **C14 Obligation-Closure** | 10 | 9 | 8 | 7 | 9 | 9 | 8 | 8 | **86.5** | Addresses p.5 ch.2 & ch.8 verbatim; ablation shows the innovation · proof: omission recall vs where-used · risk: rule-encoding effort · confidence M-H |
| C13 Label-as-Code CI | 8 | 7 | 7 | 8 | 8 | 8 | 6 | 9 | 76.5 | Very testable · proof: CI catches injected faults · risk: no "why"/omission semantics · M |
| C8 Change-to-Release | 9 | 9 | 6 | 6 | 7 | 8 | 8 | 7 | 75.5 | Covers lifecycle · proof: anything beyond workflow plumbing · risk: generic app · M |
| C3 Self-Validating Generator | 8 | 7 | 6 | 8 | 8 | 8 | 7 | 9 | 75.5 | Strong gate · proof: change-impact story · risk: misses steps 1–7 · M |
| C1 KG LabelTwin | 8 | 9 | 6 | 7 | 7 | 7 | 7 | 8 | 74.0 | Round 1 literal · proof: beats where-used · risk: equals where-used · M |
| C9 Traceability Graph | 7 | 8 | 6 | 8 | 6 | 9 | 6 | 8 | 72.0 | Audit strength · proof: active value · risk: passive · M |
| C10 Simulation Twin | 7 | 8 | 7 | 6 | 6 | 7 | 8 | 7 | 69.0 | Nice what-if · proof: derivation underneath · risk: depends on C14 · M |
| C12 Hybrid Everything | 9 | 10 | 6 | 3 | 5 | 7 | 8 | 4 | 67.0 | Max coverage · proof: depth anywhere · risk: unfinished · H (that it fails) |
| C2 Reg-to-Label Impact | 7 | 8 | 6 | 6 | 5 | 7 | 6 | 7 | 65.0 | Relevant · proof: labeled clause mapping · risk: ground truth · M |
| C5 CV Verification | 6 | 6 | 4 | 7 | 8 | 7 | 8 | 8 | 64.5 | Measurable · proof: novelty vs GlobalVision · risk: commodity · H |
| C11 Copilot | 6 | 6 | 5 | 7 | 4 | 6 | 6 | 7 | 57.5 | Easy · proof: accuracy · risk: generic dashboard · H |
| C7 Multilingual | 5 | 6 | 5 | 6 | 6 | 6 | 6 | 7 | 57.0 | Real pain · proof: linguist truth · risk: narrow · M |
| C4 Agentic | 7 | 6 | 5 | 4 | 3 | 4 | 8 | 5 | 51.5 | Flashy · proof: reliability · risk: HelixTwin-like, unsafe · H |
| C6 Risk ML | 5 | 6 | 5 | 5 | 3 | 6 | 5 | 7 | 50.5 | Brief mentions prediction · proof: labeled outcomes · risk: no data · H |

**Bias disclosure.** C14 was synthesized after the research, so it naturally scores well. The red team (Deliverable 6.4 and 13) is where it has to earn the place.

##### 5.4 Sensitivity analysis (computed)

| Weighting | 1st | 2nd | 3rd | 4th |
|---|---|---|---|---|
| Base | C14 86.5 | C13 76.5 | C8 75.5 | C3 75.5 |
| Innovation-heavy (Inn 30) | C14 85.5 | C13 75.5 | C3 73.0 | C8 72.5 |
| Feasibility-heavy (Fea 30) | C14 83.5 | C13 77.5 | C3 77.0 | C9 73.5 |
| Compliance-heavy (CS 25, Reg 25) | C14 89.0 | C13 78.5 | C8 77.5 | C3 77.5 |
| Prototype-heavy (Val 25, Demo 15) | C14 85.5 | C3 76.0 | C13 75.5 | C8 74.5 |

C14 stays first in every scheme. Its lowest margin (6.0 points) is under feasibility-heavy weighting. **The decision is therefore sensitive mainly to C14's feasibility score.** If C14 feasibility drops to 4 (over-scoped build), it falls to about 82 base, still first. However, delivering a *broken* C14 is worse than a finished C13. That is why the MVP scope in Deliverable 7 is strict.

---

#### Deep comparison of the top four (C14, C13, C8, C3)

##### 6.1 Head-to-head

| Pair | Where the first is better | Where the second is better | What would make the second win |
|---|---|---|---|
| **C14 vs C13** | C14 knows *why* (obligation → clause), so it detects omissions and orphans; regulation changes are first-class | C13 is simpler: template + data + tests, faster to build, CI familiar to engineers | If rules can't be encoded in time, C13's "test suite" is the fallback. C14 *degrades gracefully into C13* (obligations = tests) |
| **C14 vs C8** | C14 has a distinctive algorithm; C8's novelty is workflow | C8 may have a more polished multi-role UI | If judges value UX over engineering. Mitigation: C14 includes C8's workflow as thin glue |
| **C14 vs C3** | C14 covers steps 1–7 (impact), the brief's "key risk" | C3 needs no change model, so it has fewer moving parts | If change impact can't be shown credibly. Mitigation: build impact first (critical path) |
| **C13 vs C8** | Testability | Lifecycle story | — |
| **C13 vs C3** | CI + versioning | Generation focus | — |
| **C8 vs C3** | Steps 1–7 + workflow | Validation depth | — |

##### 6.2 Technical feasibility of C14 (real vs simulated vs conceptual)
- **Real code + real data:** GUDID attribute ingestion (openFDA/AccessGUDID); GS1 parsing and check digits; rule compiler; closure diff; rendering; barcode encode/decode; OCR; audit ledger; approvals; trace pack.
- **Real code + synthetic data:** EU attributes (Basic UDI-DI, NB number, EC REP), packaging hierarchy beyond GUDID, phrase library, translations (EN/DE/FR authored with care, flagged "not linguist-validated"), PLM revisions, ECOs.
- **Simulated:** SAP/Windchill/Teamcenter/Veeva connectors (file adapters with the same interface), regulatory feed (a curated "new clause" file).
- **Conceptual / roadmap:** fixed line-side camera, AR glasses (a laptop camera demo exists, ADR-048), Japan/China rule packs, ML risk prediction, validated Part 11 deployment, self-hosted LLM in a customer VPC.

##### 6.3 Risk register for the top four

| Risk | C14 | C13 | C8 | C3 |
|---|---|---|---|---|
| Rule encoding takes too long | **High**: cap at ~40 rules | Med | Low | Med |
| Synthetic circularity | High (mitigated in §9) | High | Med | High |
| "Just a workflow app" | Low | Med | **High** | Med |
| Commodity vs vendors | Low | Med | Med | Med |
| Demo failure | Med | Low | Med | Low |

##### 6.4 Pre-red-team revision
None at this stage. Rankings are revised after Deliverable 13 (the C14 feasibility score is reduced to 6 if the MVP exceeds one device family). C14 remains first at 85.0.

---

**Decision authority and feasibility check:** The original research weighted matrix scored C14 86.5/100 and 85.0/100 after its red-team feasibility reduction. These are **internal estimates**, not a validated performance score or a forecast of finalist selection. The high-level choice is retained, but P0 is capped to a tested 10-rule core with expansion gated on reliability. A complete C13 Label-as-Code prototype is a valid fallback if the compiler fails its acceptance gate; a broken C14 is not better than a working C13. Source evidence may not establish that competitors lack the proposed capability. Any claim of absence must be qualified as a public-description gap.

### 16.6 Red-team review and comprehensive jury questions

#### Red-team findings

##### Reviewer A: Tata Elxsi Engineering Architect
- **Three weaknesses:** (1) Rule authoring is a scaling bottleneck; 40 rules is a toy against thousands of clauses. (2) Connectors are simulated, and real PLM data is messy. (3) A YAML predicate DSL may not express complex conditions (e.g., combination rules, exemptions).
- **Misleading-claim risk:** "Single source of truth" when the sources are mock files.
- **Vs strongest alternative (C13):** C13 is simpler to scale with standard CI; C14 must show the compiler adds something CI tests cannot.
- **Evidence that would change the judgment:** an ablation that shows omission detection; a pruned-vs-full equivalence test; a measured rule-authoring time with and without the proposer.
- **Advance?** Yes, if the MVP is complete and the rule count and connector status are stated honestly.

##### Reviewer B: Medical Device Regulatory Expert
- **Three weaknesses:** (1) Many label requirements need judgment ("adequate directions", "where practicable"), which a deterministic rule cannot settle. (2) The rules were encoded by students without RA qualification. (3) Translations are not linguist-validated, and ISO symbols are paywalled and copyrighted.
- **Misleading-claim risk:** "Compliant label generated" or "Part 11 compliant".
- **Vs alternative:** a validated commercial suite (Loftware/Kallik) with a vendor validation package is safer today.
- **Evidence that would change the judgment:** each rule linked to a clause, with a "judgment required" flag that routes to a human; external RA review of a sample; "Part 11-style" wording; an explicit disclaimer.
- **Advance?** Yes, conditionally: only with conservative claims and abstain-by-default on judgment clauses.

##### Reviewer C: Competitive Hackathon Judge
- **Three weaknesses:** (1) Synthetic data could make the results look circular. (2) Is it different enough from "a graph database + rules"? (3) The UI may look like an internal tool beside flashy GenAI demos.
- **Misleading-claim risk:** "98% recall" from self-made data.
- **Vs alternative (C4 agentic):** more wow, less trust. C14 must make the "omission caught, baseline missed" moment visually striking.
- **Evidence that would change the judgment:** an independent oracle with a disagreement log, live fault injection by the judge (offer "type any GTIN"), and a fresh unseen change during Q&A.
- **Advance?** Yes, the strongest of the shortlist **if** the demo shows the baseline failure live.

##### Revisions after red team
1. Add `judgment_required: true` to rules. Such obligations always route to a human; they are never auto-passed. *(Reviewer B)*
2. Add an "exemption/override" rule type with mandatory justification. *(Reviewer A)*
3. Rename "Part 11 e-signature" to "Part 11-style signature controls (not validated)". *(Reviewer B)*
4. Add a "judge mode": an input box to inject any GTIN/date/phrase live. *(Reviewer C)*
5. Feasibility for C14 reduced to 6 unless the scope is held to one family, so its total is 85.0. **Still first.**
6. Symbols: use reference numbers + our own drawn placeholder glyphs labeled as such, or licensed assets via the institute. *(Reviewer B)*

---

#### Final competitive audit (25+ questions)

| # | Question | Answer (E = evidence, A = assumption, L = limitation) |
|---|---|---|
| 1 | Kallik already has where-used. What's new? | E: Kallik markets where-used ([Kallik][kallik-wu]). Where-used finds labels *containing* an element; our closure finds obligations *not yet on any label*. The ablation shows the difference with counts |
| 2 | Isn't this just a rules engine? | The rules engine is a component. The contribution is compiling labels from rules × attributes and checking closure **both ways** plus justification drift; plain rule checks miss orphans and rule-version drift |
| 3 | Who writes the rules in production? | A: RA specialists, with LLM proposals gated by fixtures; we measure proposer acceptance (T3). L: a large rule-pack effort per market |
| 4 | How many rules did you encode? | MVP ~35–40, listed in the annexure with clauses. L: not complete coverage |
| 5 | What about judgment-based requirements? | `judgment_required` → human; never auto-pass |
| 6 | Can the LLM hallucinate a rule into production? | No: proposals need schema validity + fixtures + RA approval; the LLM has no write access to approved rules (T4 tests) |
| 7 | Your test data is synthetic. Why trust it? | Independent oracle by Dev B from the regulation text; independent fault injector; frozen manifests; disagreement log; GUDID-real attributes. L: not real-world validation |
| 8 | How many independent cases? | T1 300 labels / ~600 faults + 100 clean; T2 60 change events; CIs with cluster bootstrap. L: modest n |
| 9 | Worst-performing subgroup? | Report per class (likely OCR on small DE text and visual alterations) [A] |
| 10 | False negatives on critical faults? | Report 0/n with upper bound 3/n, or the actual misses with root cause |
| 11 | What happens if OCR is unsure? | Abstain → human; counted in workload |
| 12 | Graph consistency under concurrent changes? | Changes are serialized per family; the compiler is pure; impact is computed against a snapshot hash. Stale approvals are invalidated on hash change |
| 13 | Version control of rules and labels? | Rule (id, version, status); label rev bound to ruleset version + attribute snapshot hash |
| 14 | Can an auditor verify history? | Hash-chained ledger + verify endpoint; tamper demo |
| 15 | Is it Part 11 compliant? | L: Part 11-*style* controls; compliance requires the customer's validation |
| 16 | Integration with SAP/Windchill? | Simulated adapters with the same interface; Windchill–Loftware integration exists in industry ([Loftware/PTC][loftware-ptc]). A: a real connector is a pilot task |
| 17 | Performance at 100k variants? | Pruning index + memoization; we measure at MVP scale and project with an explicit complexity argument. L: not measured at scale |
| 18 | Why PostgreSQL, not Neo4j as promised? | The graph model is unchanged; PG gives one transactional store for audit. Neo4j is an optional mirror. Round 1 listed both |
| 19 | Why no ML risk model as promised? | No label-level ground truth; recall records lack negatives. Deterministic severity now; ML on the roadmap once outcomes exist |
| 20 | Patient-safety argument? | Critical-class hard block; hazard links (ISO 14971) for warnings; abstain-by-default |
| 21 | ROI? | Method + low/base/high assumptions; reviewer time measured only if T6 is run. L: no industrial data |
| 22 | How is this different from HelixTwin? | HelixTwin generates executable device-behavior twins from requirements via multi-agent GenAI ([fy27]); LabelTwin compiles information-supplied obligations deterministically |
| 23 | Commercial path? | Upstream compliance compiler feeding existing labeling/artwork tools (Loftware/Kallik/GlobalVision), not a replacement |
| 24 | Does it contradict Round 1? | No: same promise, stages and MVP scope; implementation optimized (documented in the annexure mapping table) |
| 25 | What is simulated in the demo? | PLM/ERP/RIM sources, regulatory feed, users; shown on screen |
| 26 | Multilingual quality? | Approved TM only; glossary consistency; LLM drafts flagged. L: no linguist validation |
| 27 | ISO symbols licensing? | Reference numbers + placeholder glyphs or licensed assets. L: not the official artwork |
| 28 | Which result would make you stop? | If B3 LLM-only matches LabelTwin's omission recall deterministically across runs at lower cost, then our compiler's value is mainly auditability, and we would pivot the pitch to trace and determinism |

##### Scoring today vs after the MVP
**A. Seven official criteria (no weights invented).** "Today" means the Round 1 concept only; "If MVP + eval delivered" means what this plan would show.
| Criterion | Today | If MVP + eval delivered |
|---|---|---|
| Understanding | Strong concept, needs the process map/FMEA in the deck | Strong |
| Reg awareness | Good references, a few to re-verify (NMPA, CSA, GAMP) | Strong, with clause-linked rules |
| Innovation (label design w/ AI) | Claimed | Demonstrated (constrained generation + proposer) |
| AI/automation platform | Diagram only | Working pipeline |
| End-to-end | Claimed 18/18 | 16/18 implemented, 2 roadmap, stated |
| Accuracy & validation | Targets only | Measured with baselines, CIs |
| Traceability | Claimed | Demonstrated with tamper evidence |

**B. Unofficial 100-point practice rubric (from the research doc).** Today ≈ **45–55** (polished concept, no prototype, no measurements). With the full MVP + T1/T2/T4 + baselines ≈ **80–85**. Reaching **90–95** needs (1) external RA review of a rule/impact sample, (2) a reviewer-time study with non-team participants, and (3) a second operating condition (e.g., a second device family or the rule-change scenario evaluated with the same rigor).

**Three highest-leverage improvements:** (1) The T2 ablation showing omission recall vs where-used/diff/LLM. (2) An independent oracle with a disagreement log. (3) A live judge-driven fault injection.

**Biggest remaining reason for rejection:** "the evaluation is self-referential and the rule coverage is tiny". This is countered only by the independence measures and honest scoping.

---

**Mandatory corrections when using this annex:**

- The 28-question answers are **anticipated answers to verify**. Replace any phrase implying that all 35–40 rules are already written, that 300 labels/600 defects have been tested, or that reviewer studies have occurred. Report only the achieved numbers in the results ledger.
- P0 is **10 independently fixture-tested rules** followed by optional expansion; proposed 30–40-rule scope is a **P1 ambition**, not a condition for the initial complete slice.
- A zero-error target on synthetic fixtures is **not** proof of real-world safety or complete regulation coverage; use per-class denominators, confidence intervals and expert-validation disclosures.
- “Complete” means **relative to approved encoded rules and explicit applicability contexts**, never all applicable regulations.
- Automatic release is disallowed when requirements are unknown or judgment-based, approval is stale, or safety-critical checks fail. A QA *deviation* entry alone cannot override a prohibited release; the demo should require resolution/revalidation.
- The selected MR status change is an **illustrative synthetic fixture**; it does not assert that a device's MR claims may be changed through software alone. Any ISO amendment rule requires lawfully available source material and suitable approval.

### 16.7 Research reference URLs and verification boundary

#### Research source links (recorded 21 Nov 2026)
**Primary inputs (local):** Case Study 4 PDF (pp. 2–8); Round 1 submission (2 pp.); `TELIPORT_Research_and_Round_2_Strategy.docx`.

**Measured by us (21 Nov 2026):** openFDA device recall API, count by `root_cause_description` (total 59,705; data updated 2026-11-19); openFDA device UDI API (total 5,182,695; updated 2026-11-02; field counts as quoted); GS1 check digit of 00614141123452 computed valid.

[portal]: https://gradpartners.in/e/Tata-Elxsi-TELIPORT-Season-4-347
[fy27]: https://d1y69b020rytqm.cloudfront.net/PDF/Financial-Statements/July2026/Fact-Sheet-Q1-FY26-27.PDF
[qmsr]: https://www.fda.gov/medical-devices/postmarket-requirements-devices/quality-system-qs-regulationmedical-device-good-manufacturing-practices
[e82045]: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-820/subpart-B/section-820.45
[e801]: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-801
[e830]: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-H/part-830
[e11]: https://www.ecfr.gov/current/title-21/chapter-I/subchapter-A/part-11
[fr2016]: https://www.federalregister.gov/documents/2016/06/15/2016-13989/use-of-symbols-in-labeling
[fdafaq]: https://www.fda.gov/medical-devices/device-labeling/use-symbols-labeling-frequently-asked-questions
[fdaudi]: https://www.fda.gov/regulatory-information/search-fda-guidance-documents/unique-device-identification-system-form-and-content-unique-device-identifier-udi
[mdr]: https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A02017R0745-20230320
[eudamed]: https://health.ec.europa.eu/medical-devices-eudamed/getting-ready_en
[hpra]: https://www.hpra.ie/news-events/news/article/mandatory-use-of-eudamed-modules-for-medical-devices
[eifu]: https://eur-lex.europa.eu/eli/reg_impl/2025/1234/oj/eng
[swissmedic]: https://www.swissmedic.ch/swissmedic/en/home/medical-devices/regulation-of-medical-devices/anwendbare-rechtsakte-gemaess-eu-mdr/umsetzung-eu-durchfuehrungsverordnung-gebrauchsanweisungen.html
[iso15223a1]: https://www.iso.org/standard/86270.html
[iso20417]: https://www.iso.org/standard/88714.html
[pmda]: https://www.pmda.go.jp/english/safety/info-services/e-pack-ins/0001.html
[gs1]: https://www.gs1.org/standards/barcodes-epcglobal/gs1-general-specifications
[gs1cd]: https://www.gs1.org/services/how-calculate-check-digit-manually
[oudi]: https://open.fda.gov/apis/device/udi/
[orecall]: https://open.fda.gov/apis/device/recall/
[agudid]: https://accessgudid.nlm.nih.gov/download
[kallik-wu]: https://www.kallik.com/taxonomy/term/23
[kallik-mdn]: https://www.medicaldevice-network.com/sponsored/staying-ahead-of-the-regulatory-curve-with-label-management/
[loftware-md]: https://www.loftware.com/industries/medical-device
[smartflow]: https://www.loftware.com/products/smartflow
[loftware-ptc]: https://www.mmh.com/article/loftware_partners_with_ptc_for_new_medical_device_labeling_solution
[gv]: https://globalvision.co/
[gv-sw1]: https://platform.softwareone.com/product/verify/PCP-5442-6785
[siemens]: https://blogs.sw.siemens.com/teamcenter/plm-for-med-dev-labeling-and-udi/
[kapstone]: https://www.kapstonemedical.com/resource-center/blog/comparing-11-ai-tools-for-medical-device-regulatory-affairs-2026-an-independent-selection-guide

**Not re-verified in this session (check before citing on slides):** China NMPA Order No. 6 details; FDA CSA final guidance status; ISPE GAMP AI Guide (2025); exact 21 CFR clause numbers for each encoded rule (verify against eCFR during encoding); AccessGUDID update cadence; IATE reuse terms.

**Verification boundary for this revision:** The sources and snapshots above are transcribed from the research file. This merge does not itself rerun the openFDA queries, authenticate every legal citation or establish vendor feature gaps. For the submitted deck, re-check the primary URLs and preserve dated query outputs, article versions and code used for any numerical statement.

---

## 17. Final build decision

**Selected:** **LabelTwin — Obligation-Closure Compliance Twin** for one synthetic CVC family, scoped US and EU rule sets, EN/DE/FR example language variants and unit/shelf packaging. Its core is an executable **fact/rule-to-obligation compiler**, four-class closure comparison, controlled label renderer, independent verifier, role-based approval gate and evidence pack. Advisory Gemini is bounded to proposals and has a free/offline fallback. The complete demonstrator is locally deployable at ₹0 recurring platform cost subject to the stated constraints; free cloud hosting is optional.

**Our competitive proof is not feature count. The core P0 proof is a demonstrably missed *new obligation* in a fair where-used baseline, correctly found by LabelTwin, then a deliberately corrupted artifact that LabelTwin prevents from being released — with an independently checked oracle, raw measurements and a complete source-to-approval trace.**

**AI innovation addendum:** When implemented and tested, AODCL extends the thesis upstream: AI may *propose* previously unencoded obligations from exact public-source evidence, challenge them with contrastive counterexamples, and abstain; only human-reviewed rules enter the deterministic change-impact and release path. Its separate A0/A1/A2 benchmark must report actual results and failures.

**End of master specification.** Update the status ledger and `CHANGELOG.md` as code is completed. No claim in this file that a planned feature is already operational or that selected legal rules cover all applicable obligations.
