# LabelTwin — Requirements

> **Source of truth:** [PROJECT.md](PROJECT.md) (the build specification). This file restates its
> requirements as testable items with IDs, adds what the spec leaves unspecified, and records open
> questions. If this file and PROJECT.md disagree, PROJECT.md wins until the user approves a change.
>
> **Status:** written on 21 Nov 2026, before any code. The wording below is the original plan, so it does
> not say what is built. For that see [README.md](README.md), [CHANGELOG.md](CHANGELOG.md) and the
> roadmap log; for measured results see [benchmark.md](context/benchmark.md).

Related: [system_design.md](context/system_design.md) · [architecture.md](context/architecture.md) ·
[phasewise_roadmap.md](context/phasewise_roadmap.md) · [benchmark.md](context/benchmark.md)

---

## 1. Goal in one paragraph

A judge submits a **fresh** synthetic product change (or an approved rule-version change). With no
manual data copying, LabelTwin then **compiles** the label obligations of every affected variant
from versioned facts and approved rules, **diffs** them against the existing approved labels, drafts
a controlled revision, **verifies** the rendered artwork (including a real GS1 DataMatrix decode),
**blocks** release until RA and QA approve the same artifact hash, and exports an evidence pack
explaining every element. A frozen benchmark shows the compiler finds newly required elements that a
fair where-used baseline misses (PROJECT.md §0.1, §1.3, §7.4).

## 2. Evidence labels used in all context docs

| Label | Meaning |
|---|---|
| **[SPEC]** | Stated in PROJECT.md (section given) |
| **[CONFIRMED]** | Observed directly in this project (date given) |
| **[ASSUMPTION]** | Our working assumption; must be checked or approved |
| **[PROPOSED]** | Design addition not in PROJECT.md; needs user approval before it binds |
| **[OPEN]** | Undecided question |

## 3. Scope

| Item | Value | Source |
|---|---|---|
| Device | Fictional **CVC-7020** central venous catheter family | [SPEC] §2.3 |
| SKUs | 4 (2 lengths × 2 configurations) | [SPEC] §2.3 |
| Pack levels | unit pouch, shelf box | [SPEC] §2.3 |
| Markets | US, EU (EU is a scope simplification) | [SPEC] §2.3 |
| Languages | EN/DE/FR panels; applicability matrix decides which exist | [SPEC] §2.3 |
| Variants | computed, never hard-coded; ≤ 48 possible | [SPEC] §2.3 |
| Rules | **10** verified starter rules in P0; ~20 in P1; 30–40 stretch | [SPEC] §0, §2.4 |
| Data | Synthetic fixtures + small public openFDA/GUDID sample | [SPEC] §5.2, §7.1 |
| Demo A | `mri_safety` MR Unsafe → MR Conditional (required) | [SPEC] §2.3 |
| Demo B | Rule-version change + justification drift (P1) | [SPEC] §2.3, §8.3 |
| Demo C | Corrupted GS1 / removed phrase blocks release (required) | [SPEC] §2.3 |

**Out of scope for Round 2** [SPEC] §2.4: real PLM/ERP/RIM connectors, live regulation crawler,
predictive recall ML, YOLO, AR, line-side camera, Japan/China, validated Part 11 or QMS, full ISO
text or official symbol artwork, autonomous AI publishing.

## 4. Functional requirements

Priority: **P0** must ship · **P1** after gate G1 only · **S** stretch. "Trace" points to PROJECT.md
and the official criterion IDs R1–R18 in PROJECT.md §16.1.

### 4.1 CONNECT: facts and sources

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-01 | Load product facts as **immutable, versioned snapshots** per SKU (value, unit, source, revision, effective date, provenance class) | P0 | Snapshot hash stable across reloads; editing a stored snapshot is rejected | §3.1, §5.1, R12 |
| FR-02 | Every fact and source carries a provenance class: PUBLIC_VERIFIED_SOURCE / SYNTHETIC_TEST_FIXTURE / EXPERT_REVIEWED_DEMO / UNVERIFIED_DRAFT | P0 | Every API fact response includes provenance | §5.2 |
| FR-03 | Small public openFDA/GUDID sample stored with query URL, retrieval date, licence and content hash | P0 | Stored hash recomputes identically | §7.1 |
| FR-04 | Simulated PLM/ERP/RIM adapters (CSV/JSON) feed one normalized fact store; **disagreeing sources produce a `CONFLICT`**, never last-write-wins | P0 | Injected PLM≠ERP value → CONFLICT finding → release blocked | §5.3, §7.3, R12 |
| FR-05 | Missing or null facts evaluate as `UNKNOWN`, never `FALSE` | P0 | DSL truth-table tests | §3.1 cond. 4 |

### 4.2 Rules

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-10 | Rules are versioned YAML parsed into a **typed, whitelisted DSL** (`all/any/not`, `eq/ne/in/present`) with three-valued logic; **no `eval`, safe YAML only** | P0 | Malformed/code-like input rejected; truth tables pass | §3.2 |
| FR-11 | Each rule stores source, citation, basis (regulation/guidance/standard/demo), jurisdiction, effective dates, obligations, severity, `judgment_required`, fixtures, reviewer, content hash | P0 | Schema tests | §3.4 |
| FR-12 | Every rule has **contrastive fixtures**: ≥1 REQUIRED case and ≥1 case where it does not simply apply (NOT_APPLICABLE, or JUDGMENT_REQUIRED via a rule-backed exemption); UNKNOWN case where realistic | P0 | Loader rejects one-sided fixture sets | §3.3 (rules of thumb); refined 21 Nov because UDI rules only stop applying through exceptions |
| FR-13 | Lifecycle SOURCE_INTAKE → … → ACTIVE_FOR_DEMO → RETIRED. Machines may only reach FIXTURE_TESTED; approval needs a named human and a **verified citation**; only ACTIVE_FOR_DEMO rules reach the compiler | P0 | Approval with unverified citation rejected | §3.4, §9.3 G0 |
| FR-14 | Exemptions/overrides are explicit, rule-backed, carry a human justification; no generic `ignore=True` | P0 | Exemption without justification rejected | §3.1 cond. 6, §16.6 rev. 2 |
| FR-15 | Cross-file validation: every fact, phrase (per market language), symbol and source referenced by a rule exists | P0 | Typo in a key fails loading with a clear message | [PROPOSED] |

### 4.3 DETECT: compiler, closure, change impact

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-20 | `compile(A, R, C)` derives required obligations from facts × approved rules × context **without reading the old label** | P0 | Obligation absent from every old label is still produced | §3.1 invariant, R3 |
| FR-21 | Multiple compatible rules → all justifications kept; incompatible mandatory values → `CONFLICT` | P0 | Unit tests | §3.1 cond. 2 |
| FR-22 | Closure diff reports `UNMET`, `ORPHAN_REVIEW`, `VALUE_DRIFT`, `JUSTIFICATION_DRIFT`, plus `CONFLICT`, `UNKNOWN`, `JUDGMENT_REQUIRED` as blocking/review | P0 | One fixture per class | §1.3 |
| FR-23 | Change simulation recompiles **every** in-scope variant (full recompute is the oracle); reports obligations created/retired **and** closure issues, separating pre-existing gaps from change-caused ones | P0 | Demo A: exact created/retired sets; pre-existing gap labelled as such | §3.2 change semantics |
| FR-24 | Affected variants listed with reasons; unaffected variants listed explicitly; untested variants shown as "not evaluated" | P0 | API returns both lists; counts computed | §0.1 item 2 |
| FR-25 | Simulation is read-only; committing a change is a separate role-checked step | P0 | Simulate does not mutate stored state | §5.3, §6.1 |
| FR-26 | Incremental pruning only after equality tests against full recompute | S | Property test: pruned == full | §3.1 cond. 7 |

### 4.4 AUTHOR: controlled label drafting

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-30 | Fill compiled slots only from approved facts, **approved** phrases and authorized symbol references | P0 | Draft phrase never appears in a releasable artifact | §3.5, R5 |
| FR-31 | Layout per pack template; overflow never shrinks text below the approved minimum size: it blocks | P0 | Long DE text triggers block or valid reflow | §3.5 step 5 |
| FR-32 | Render PDF (ReportLab) + PNG preview + redline vs previous revision | P0 | Artifact files exist; redline marks changes | §3.5 step 6, ADR-003 |
| FR-33 | Real **GS1 DataMatrix** (FNC1, AIs 01/17/10) + HRI | P0 | Encode → decode → parse round-trip test | §3.6, R7 |
| FR-34 | Persist rule-set, snapshot, phrase-library hashes, renderer version, artifact hash | P0 | Revision record has all hashes | §3.5 step 7 |
| FR-35 | Symbols use reference IDs + visibly marked schematic placeholders (no licensed artwork) | P0 | Placeholder flag shown | §3.4, R6 |

### 4.5 VERIFY

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-40 | Structured checks: rule presence, allowed values, conflicts, revision freshness, required language | P0 | Fault classes in benchmark.md §4 | §3.6 |
| FR-41 | Decode the **actual rendered image**; parse AIs, GTIN check digit; compare DI/lot/expiry to approved record | P0 | Corrupted GTIN blocks with decoded vs expected values shown | §3.6, Demo C |
| FR-42 | Read rendered PDF text layer + positions; compare to obligation slots; detect truncation/overflow | P0 | Removed phrase detected | §3.6 |
| FR-43 | OCR raster + symbol template match | P1 | **Dropped (ADR-020, cut list item 2)** | §3.6 |
| FR-44 | Judgment-only or unknown applicability always routes to review, never auto-pass | P0 | Tests | §3.6 |
| FR-45 | Check an **uploaded** label PDF against what a chosen variant requires (today or after a change): missing / altered required text, GS1 barcode (GS1, check digit, DI, lot/expiry, HRI = barcode), symbols; no text layer or outside symbols → UNKNOWN, never a pass; advisory only, audited (ADR-029) | P1 | `tests/unit/test_upload_check.py`, `tests/integration/test_upload_check_api.py` | Case study approach #2 |
| FR-46 | Compare an **approved** and a **revised** label PDF (upload or released revision): text added / removed / changed, layout shifts > 0.5 mm, GS1 barcode differences by AI, non-text graphic changes, shown as a highlighted overlay; different page sizes or no text layer limit what is compared and say so; descriptive and advisory only, audited (ADR-030) | P1 | `tests/unit/test_artwork_compare.py`, `tests/integration/test_artwork_compare_api.py` | Case study approach #4 |
| FR-47 | Check EN/DE/FR label text for consistency: missing translations where a label needs them, unapproved phrases, every element in every language, same numbers/units and codes, glossary terms, untranslated text; and a proposed translation before approval. Glossary findings to review; never claims a translation is correct (ADR-031) | P1 | `tests/unit/test_translation.py`, `tests/integration/test_translation_api.py` | Case study approach #6 |
| FR-48 | Re-check a saved official source on request: the snapshot the rules cite vs a newer saved version, clause by clause (changed / added / removed / typography only), the rules citing each changed clause, and the label variants those rules shape today; damaged or mismatched snapshots are not compared; SIMULATED versions are flagged as not law; nothing changes automatically; not continuous monitoring; an on-request live fetch saves a new PUBLIC_FETCHED version and never overwrites the cited snapshot (ADR-032) | P1 | `tests/unit/test_source_recheck.py`, `tests/integration/test_source_recheck_api.py`, `tests/integration/test_fetch_sources.py` | Case study approach #5 |
| FR-49 | Rank every label variant before release by a rule-based points score over visible signals (open obligations vs the label in effect, unknowns, judgment, unapproved wording, authoring issues, recent rule changes, rules flagged by the latest source re-check, look-alike sibling packs, latest verifier findings), each reason listed; weights in an AI-provisional policy file; labelled not machine learning and not a probability; never a gate (ADR-033) | P1 | `tests/unit/test_release_risk.py`, `tests/integration/test_release_risk_api.py` | Case study approach #8 |

### 4.6 GOVERN: approvals, release, audit, evidence

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-50 | Server-enforced change state machine (DRAFT → … → RELEASED, with NEEDS_CORRECTION/REJECTED/ABSTAINED/SUPERSEDED) | P0 | Illegal transition → 409 | §3.7 |
| FR-51 | Real authentication + server-side role checks (RA, QA, ENGINEER, AUDITOR, OPERATOR); password hashes; no public registration | P0 | Role bypass tests (T4) | §4.4 |
| FR-52 | RA and QA sign the **same artifact hash**; any change to artifact/rules/facts/phrases after signing invalidates approvals | P0 | Stale-hash release attempt rejected | §3.7, §5.3 |
| FR-53 | Release gate = pure function over immutable snapshots (all conditions in PROJECT.md §3.7) | P0 | One negative test per condition | §3.7 |
| FR-54 | Hash-chained audit ledger, written in the same DB transaction as the state change; verify endpoint; tamper test | P0 | Mutated copy fails verification | §3.7 |
| FR-55 | One-click evidence pack (JSON + PDF/zip, SHA-256 manifest, built/simulated/roadmap legend) | P0 | Pack hash verifies | §3.7 |
| FR-56 | "Why am I here?" trace: element → obligation → rule → source → fact → approval → ECO | P0 | Trace complete for every released element | §3.7, R11 |
| FR-57 | Signature manifestation stored as "Part 11-style", never "Part 11 compliant" | P0 | UI/text review | §3.7 |

### 4.7 AI (bounded, advisory)

| ID | Requirement | Pri | Acceptance test | Trace |
|---|---|---|---|---|
| FR-60 | Whole P0 workflow works with AI disabled (default `AI_REQUESTS_ENABLED=false`) | P0 | E2E test with no API key | §3.5, §4.3 |
| FR-61 | `AIProvider` interface; proposals are schema-validated JSON marked UNAPPROVED; AI never approves, waives or releases | P1 | `test_candidate_cannot_publish_without_review` | §3.8 |
| FR-62 | AODCL: curated hashed source excerpt → candidate obligation with exact spans → evidence gate → typed DSL → contrastive challenge → human review | P1 | Acceptance tests in PROJECT.md §7.9 | §3.8, §7.9 |
| FR-63 | Prompt-injection text in sources is treated as data | P1 | `test_prompt_injection_in_source_ignored` | §3.8 |
| FR-64 | Wording assistant: AI drafts one phrase wording or translation grounded on the saved clause its rules cite; fixed checks (schema, length, no claim words, quote in source, changed, translated) decide NEEDS_REVIEW / REJECTED / ABSTAINED; a person adopts a passing text as a library DRAFT that blocks every label using it; an RA who did not adopt it approves the exact text (hash-bound); withdraw restores the file text; every step in the ledger; FIXTURE / LIVE labelled; shared daily cap (ADR-034); a rejected text, or a translation that reads back differently, goes back to the model with the reasons, at most 3 tries (ADR-047) | P1 | `tests/unit/test_phrase_draft.py`, `tests/unit/test_phrase_loop.py`, `tests/integration/test_phrase_drafts_api.py` | Case study approach #1 |
| FR-65 | AI back-translation of one DE/FR library phrase on request: the model sees only the translated text; its English is compared with the reviewed English by fixed checks (numbers, units, codes, glossary terms, negations; all `review`), with a word diff; stored with source-text hash (STALE when the text changes) and one ledger event; FIXTURE / LIVE labelled; shared daily cap; never blocks or approves (ADR-035) | P1 | `tests/unit/test_back_translation.py`, `tests/integration/test_back_translation_api.py` | Case study approach #6 add-on |
| FR-66 | Prompt to label: a plain-language request (at most 500 characters, engineer only) fills the Label Studio form (SKU, pack level, market, language, committed change) and nothing else. A fixed keyword reading always runs; it also finds a product by its description (length, lumens, gauge, short/long, from the product facts; a value no product has gives NOT_FOUND, ADR-041); a model reading (LIVE / FIXTURE / none) may name catalogue values only (else REJECTED); fields where they disagree are not chosen. Result RESOLVED (one label, no disagreement) / AMBIGUOUS (the person picks from the listed labels) / NOT_FOUND / UNCLEAR. Quoted text, claim words, content or layout edits, approval/release requests and instruction overrides are reported and ignored. Nothing is drafted: the person drafts through `POST /labels/draft` with `prompt_id`, which must match a listed label and the change, once only. Ledger events LABEL_PROMPT_READ / LABEL_PROMPT_USED; shared daily cap (ADR-036) | P1 | `tests/unit/test_label_prompt.py`, `tests/unit/test_sku_words.py`, `tests/integration/test_label_prompts_api.py` | Case study approach #7 |
| FR-67 | Layout suggestions: for one label and an optional wish (at most 300 characters, engineer only), the standard layout, a fixed search (no AI) and a model (LIVE / RECORDED / FIXTURE / none; at most 3 options per try) propose where the planned elements go. If the fixed checks refuse every option of a try, the model gets the reasons and tries again, at most 3 tries; every try is kept and shown (ADR-044). A layout is one or two columns of element names, a column width and a barcode place from fixed lists; it has no text, size, symbol or coordinates. Fixed checks refuse a layout that misses, repeats or invents an element, separates a pair that belongs together, does not fit, overlaps, leaves the margins, crowds the barcode, prints smaller text than the standard layout, or causes a new `verify_label` finding. Nothing is drafted: the person drafts through `POST /labels/draft` with the accepted option, once only, and the draft must equal the preview. The layout is stored with the revision and used by every later step. Not available where a family design review decided the design. Ledger events LAYOUT_SUGGESTED / LAYOUT_CHOSEN; shared daily cap (ADR-039) | P1 | `tests/unit/test_label_layout.py`, `tests/integration/test_layout_suggestions_api.py` | Case study evaluation criterion 'Label Design using AI' |
| FR-68 | Recorded answers: with AI off or over the daily limit, the wording assistant, back-translation, prompt to label and layout suggestions replay the newest committed LIVE answer to exactly the same prompt, labelled RECORDED, before any hand-written FIXTURE. A run whose prompt or answer file changed, that failed, or that is not LIVE is never replayed. With AI on, a failed call falls back to a recorded answer or to none, never to a fixture. Replays pass the same checks and do not count toward the daily cap (ADR-040) | P1 | `tests/integration/test_recorded_answers.py` | Case study 'using AI' |
| FR-69 | Product change in plain words: a sentence (at most 500 characters, engineer or RA) becomes a proposed `facts` change with each SKU's value before and after. A fixed reading always runs; a model reading (LIVE / RECORDED / none) may name only existing SKUs and facts, allowed values, and text or numbers that stand in the sentence (else REJECTED). Result PROPOSED / NO_CHANGE / UNCLEAR / NOT_POSSIBLE; relative values are never calculated, and readings that disagree propose nothing. Simulating from it needs exactly the proposed change and unchanged current values; only a person commits. A change that needs library wording with no text cannot be committed (ADR-042, ADR-043) | P1 | `tests/unit/test_change_prompt.py`, `tests/integration/test_change_prompts_api.py` | Case study 'using AI' |

### 4.8 UI (four P0 views)

| ID | View | Pri | Must show (real data, not mocks) |
|---|---|---|---|
| FR-70 | Impact Workspace | P0 | Before/after facts, affected/unaffected variants, per-class tabs, rule refs, baseline side by side |
| FR-71 | Label Studio | P0 | Variant/context picker, draft artwork, redline, phrase approval status |
| FR-72 | Validation & Judge Mode | P0 | Check details, decoded barcode vs expected, bounded fault injection, blocked gate |
| FR-73 | Review & Evidence | P0 | Separate RA/QA actions, state history, Why-am-I-here, pack download, ledger check |
| FR-74 | Safety banner on every screen; never a green "Compliant" badge ("Selected checks passed") | P0 | Visual check |
| FR-75 | Rule Workbench, Product/Sources, Benchmark Dashboard | P1 | Benchmark Dashboard built (`tests/integration/test_benchmark_api.py`); the other two not built (ADR-020) |
| FR-76 | Agent run: one plain request goes through impact, writer, designer, checker and audit in a fixed order, each step with input, output, result and who did it. It stops for a person for wording approval (RA), the change, the layout and the RA and QA signatures; it never signs, approves or releases; an interrupted run continues without repeating a commit or a draft; every step in the ledger (ADR-045) | P1 | `tests/integration/test_agent_runs_api.py`; Case study approach #7 |
| FR-77 | Regulation watch: a timer in the API compares the newest saved official texts with the cited ones without a click; a changed cited clause raises one alert naming clauses, rules and labels, open until an RA acknowledges it; optionally asks eCFR and the EU Publications Office first (off by default); SIMULATED text is marked; changes no rule (ADR-046) | P1 | `tests/integration/test_source_watch_api.py`; Case study approach #5 |
| FR-78 | Live scanner: the laptop camera (or a photo) is compared with a label's artwork; the barcode is read, text and symbols are compared as pictures, and each part is marked same, different or unclear on the moving label; poor pictures are never a pass; simulated test photos and a test sheet as backup; frames are not stored, nothing is signed or recorded; no AI; not line clearance (ADR-048) | P2 | `tests/unit/test_live_scan.py`, `tests/integration/test_live_scan_api.py`; Case study approach #9 |
| FR-79 | Pictures: the upload check and the artwork comparison also take PNG and JPEG, including a photo taken at an angle, which is straightened first; each required element is marked in the picture; a picture never passes by itself and only its barcode can block; before/after slider; ready sample files with known changes (ADR-049) | P1 | `tests/unit/test_pictures.py`, `tests/integration/test_picture_uploads_api.py`; Case study approaches #2 and #4 |
| FR-80 | Change forecast: try every reviewed rule that is not in effect, every rule in effect with another text, and every other listed value of a product fact on all labels in effect; show as a heatmap which labels would fail, which a person must look at, and why; hand a change over to the impact check. Rule-based, no probability, read-only (ADR-050) | P1 | `tests/unit/test_forecast.py`, `tests/integration/test_forecast_api.py`; Case study approach #8 |

### 4.9 Evaluation

See [benchmark.md](context/benchmark.md). P0: B1/B2 baselines, independent oracle, fault injector,
T1/T2/T4/T5, frozen manifests, raw counts with denominators, at least one failure case reported.

## 5. Non-functional requirements

| ID | Requirement | Target | Status |
|---|---|---|---|
| NFR-01 | ₹0 recurring cost | Free tiers / local only | [SPEC] §4.2 |
| NFR-02 | Runs on a Windows 11 laptop with only Python 3.12, uv and Node installed | No Docker/PostgreSQL/make required | [CONFIRMED] 21 Nov: those three are absent on the user's machine |
| NFR-03 | Determinism | Same pinned inputs → identical content hashes (timestamps excluded) | [SPEC] §7.6 |
| NFR-04 | Offline | Full P0 demo runs without Internet or Gemini | [SPEC] §4.3 |
| NFR-05 | Latency | Targets in [performance_review.md](context/performance_review.md) §1; **all 8 measured, all within target** (probe runs on the named dev laptop, 21–22 Nov; not a frozen evaluation run) | [CONFIRMED] 22 Nov |
| NFR-06 | Security | PROJECT.md §4.4 contract (secrets server-side, CORS allow-list, upload caps, no path traversal, safe subprocess) | [SPEC] |
| NFR-07 | Portability | Pip-installable dependencies only on the default path (also eases hosting) | [SPEC] §4.1 rows 2–3 |
| NFR-08 | Honesty | Every claim labelled BUILT/SIMULATED/ROADMAP; no unmeasured numbers | [SPEC] §10.1 |

## 6. Missing or under-specified requirements (found during analysis, 21 Nov)

| # | Gap | Why it matters | Proposed resolution | Status |
|---|---|---|---|---|
| M-1 | `product_facts` is unique per (snapshot, field), so PLM vs ERP disagreement cannot be stored | FR-04 `CONFLICT` is untestable | Add `fact_observations(source_system, field_key, value, …)`; normalization writes the snapshot fact or a CONFLICT marker (system_design.md §4.2) | Accepted (ADR-009) |
| M-2 | Baseline "existing approved labels" for all variants are not specified | Closure needs an actual label state; generating it with our compiler makes it circular | Hand-author baseline label element sets per (market, pack, language) for revision C, including ≥1 deliberate pre-existing gap; stored as data, never generated by the compiler | Accepted (ADR-012) |
| M-3 | Label template geometry (sizes, slots, minimum font) undefined | FR-31 overflow checks need numbers | Define 2 templates (unit 100×70 mm, shelf 150×100 mm) with min 6 pt text **[ASSUMPTION: illustrative values, not regulatory]** | Implemented (Phase 3): `data/templates/unit.yaml`, `shelf.yaml`; FR-31 blocking uses them. Values stay illustrative |
| M-4 | Where-used baseline input contract undefined | Unfair baseline invalidates T2 | Contract in benchmark.md §3; fixed before results | Implemented (Phase 2/5): generous B2 kept by user decision (D-001); frozen in the Phase 7 pre-registration (ccbe61b) |
| M-5 | Exemption/override rule type (red-team revision 2) missing from DSL | FR-14 | `exemptions:` block on a rule: condition + reason + reviewer role; holds or UNKNOWN → JUDGMENT_REQUIRED (fail closed) | Implemented (Phase 1); used by US-UDI-LABEL |
| M-6 | Lot/expiry values per production run undefined | GS1 (17)/(10) need values | Fixed synthetic lot `DEMO-LOT-001` and expiry from `shelf_life_months` fact | Implemented (Phase 3): `packages/labeltwin/authoring/slots.py`; values are SYNTHETIC |
| M-7 | Auth/session/CSRF strategy "must be documented" but not chosen | FR-51 | Signed httpOnly cookie session + required custom header on mutations (architecture.md ADR-011) | Accepted (ADR-011) |
| M-8 | Judge "type any GTIN" fault injection needs a bounded, sandboxed design | Safety of public demo | Injection only creates a sandbox copy revision; never touches released artifacts | Built (Phase 4): 8 bounded faults, sandbox copies never signable/releasable, purged on reset |
| M-9 | Oracle independence when an AI assistant writes most code | If Claude writes compiler **and** expected outcomes, T2 is circular | ADR-015 (Option B): **Claude writes the answer key before any compiler code exists**, from rule text and product facts; frozen by hash + git commit; user spot-checks ≥5 cases after the prototype (backlog H-2); disclosed on slides | Accepted (user, 21 Nov) |
| M-11 | **Coverage gaps found by the G0 source check (21 Nov)**: EU Annex I 23.2(c) manufacturer name/address, **23.2(d) EU authorised representative (our fictional manufacturer is outside the EU, so this applies)**, 23.2(i) use-by date, 23.2(q) medical-device indication, 23.2(a)/(b) device name and identification; **23.2(p) the words 'custom-made device' on a custom-made device's label (added 1 Dec from H-2 review finding F-2)**; US 801.109(b)(2) method of use, 801.15 symbols glossary; serial-number devices; investigational devices not modelled | Labels generated from 10 rules omit elements real labels need; slides must say coverage is partial | Add 4 high-value EU rules (23.2(c), (d), (i), (q)) in P1 toward the ~20-rule target; list the rest as known gaps | **7 Dec (ADR-038): 23.2(c), (d), (i) and (q) can be added in one `rules_add` change that completes the 24 EU labels; until then each EU label is REVIEW_REQUIRED and lists what is missing.** **7 Dec: 23.2(d), (i), (q) and US 801.18 date format added as reviewed PROPOSED rules (ai_provisional, H-13), entering only through a rule_add change; still open: 23.2(a)/(b), (p), 801.109(b)(2), 801.15, serial and investigational devices.** Earlier: **Decided (user, 22 Nov): known gaps.** The 10 rules stay; every item above is a disclosed coverage gap (deck slide 10 Roadmap). Not added after the Phase 7 freeze; 23.2(i) and (q) remain the AI lab's candidate-obligation demo |
| M-10 | Who on the team verifies citations and phrases | Gates G0/G1 depend on it | Claude provisionally now (ADR-015); the user signs off after the prototype (backlog H-1, H-3) | Resolved (21 Nov) |
| M-13 | **Outside clause review findings (Dinesh Saini, 1 Dec; record `docs/reviews/2026-12-01-Dinesh Saini-AI Data Labeler-Annotator-clause-review.md`)**: R1 US-RX-ONLY ignores the 801.109(b) surgical-instrument exclusion and accepts only 'Rx only' (the clause also permits '℞ only' and the caution statement); R2 EU-LOT-NUMBER checks a lot field is present, not that it carries the intended batch, and serial-only devices get no serial-number requirement; R3 EU-STERILE-INDICATION has a phrase and symbol only for EO (no STEAM/RADIATION) and no fixture for sterile with no method | Labels for surgical instruments, alternative Rx wording, serial-only or non-EO devices would be judged wrongly; the demo scope must say so | User decides per finding: new rule version + fixtures, or disclose as a known gap (slide 10) | **Decided (user, 1 Dec): known gaps.** Rules unchanged; R1-R3 are disclosed coverage gaps like M-11 (deck slide 10 Roadmap and its notes, updated 1 Dec) |
| M-12 | Idempotency keys for approvals/releases (PROJECT.md §6.1) had no FR or acceptance test; password re-entry at signing was a second, unlimited password-guessing path | A retried sign/release could only fail with 409, not return its result; FR-51 brute-force protection incomplete | ADR-019: required `Idempotency-Key` on sign, release and commit; shared failed-password limiter on login and signing | Implemented (22 Nov, user-approved scope); `tests/integration/test_hardening.py` |

## 7. Inconsistencies inside PROJECT.md (resolved by its own conflict rule, §0)

| Topic | Conflict | Binding value |
|---|---|---|
| Rule count | §16.6 Q4 says "~35–40 rules" | **10 verified** in P0 (§0, §2.4) |
| Dataset size | §16.6 Q8 says "300 labels / ~600 faults" as if done | P0 minimum ≥120 labels / ≥160 faults; 300/600 is a target (§7.2) |
| AI timing | §0 mentions an "AI shadow-mode" in P0 | AI is P1 after G1; the P0 demo must work without it (§0 conflict rule) |
| Tech | §16.5 C14 lists WeasyPrint/Playwright/Streamlit/Python predicates | Superseded by §4.1 (noted inline) |

## 8. Open questions for the user

1. ~~M-9~~ Resolved: Option B (ADR-015); Claude writes the answer key pre-compiler, user spot-checks later.
2. ~~M-10 reviewers~~ Resolved: the user.
3. ~~Hosted deployment option~~ Resolved: no hosting; local run + recorded video (ADR-010, user, 22 Nov).
4. ~~Git~~ Resolved: yes, commit after each verified phase; public GitHub repo created by the user (ADR-014).
5. ~~Team~~ Resolved: solo developer + Claude (ADR-013).
