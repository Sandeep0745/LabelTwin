# LabelTwin — System Design (functional)

> **What this covers:** domain model, the five engines, algorithms, state machines, data model and
> API contracts. **How it is built** (layers, packages, tech, cross-cutting concerns, ADRs) is in
> [architecture.md](architecture.md). Requirement IDs (FR-xx) come from
> [requirement.md](../requirement.md). Section refs (§x) point to [PROJECT.md](../PROJECT.md).
>
> **Status:** design only. Nothing here is implemented (21 Nov 2026).

---

## 1. The one transaction everything serves

```text
CONNECT ──> DETECT ──> AUTHOR ──> VERIFY ──> GOVERN
facts+rules  compile    slots→     readback   RA/QA sign same hash
snapshots    + closure  PDF+GS1    + decode   → gate → ledger → evidence pack
```

Every module must contribute to this flow (§0.1). A feature that doesn't belongs in P1/P2.

## 2. Domain model (core types, pure Python)

| Type | Key fields | Notes |
|---|---|---|
| `FactSnapshot` | sku, revision, effective_at, facts{key→value}, hash | Immutable. Null value = UNKNOWN |
| `Context` | sku, pack_level, market, language, effective_at | One label variant |
| `Rule` | id, version, jurisdiction, effective_from/to, basis, source{citation, verified…}, applicability (Predicate), obligations[], exemptions[], fixtures[], judgment_required, review | Content hash excludes review metadata |
| `ObligationTemplate` | element_key, element_type, value source (fact / phrase / symbol), constraint, severity, judgment_required | Exactly one value source |
| `Obligation` | stable_key, element_key, required_value, severity, judgment_required, justifications[] | Output of the compiler |
| `Justification` | rule_id, rule_version, rule_hash, citation, citation_verified, fact_ids[] | Several per obligation allowed |
| `LabelState` | variant_id, revision, elements{stable_key→LabelElement} | The "actual" side of closure |
| `LabelElement` | stable_key, element_type, value, bbox?, justification_set, linked_fact_keys[], approved_exception_id? | From a baseline or a rendered revision. `linked_fact_keys` = attributes recorded on the old label; the **where-used baseline (B2)** may use them, the compiler may not |
| `ClosureReport` | unmet[], orphan_review[], value_drift[], justification_drift[], conflict[], unknown[], judgment_required[] | Per variant |
| `ImpactReport` | change_id, before/after snapshot hashes, per-variant {created, retired, closure, caused_by_change vs pre_existing}, unaffected[] | Read-only simulation result |

**Stable key** = `element_key` for single-instance elements (`UDI_DI`, `RX_STATEMENT`). Elements that
can repeat get a qualifier (`WARNING:H-07`). Language is part of the variant context, not the key.

## 3. Engine designs

### 3.1 Rule DSL and evaluation (FR-10…15)

Grammar (YAML → Pydantic, never `eval`):

```yaml
{all: [P, ...]} | {any: [P, ...]} | {not: P}
{fact: <lower_snake>, eq|ne: <scalar>} | {fact: k, in: [..]} | {fact: k, present: bool}
{context: market|pack_level|language|sku, eq|ne|in: ...}
```

- **Three-valued Kleene logic.** AND: any FALSE → FALSE, else any UNKNOWN → UNKNOWN. OR is the dual.
  NOT keeps UNKNOWN. Missing or null fact → UNKNOWN. `present` never yields UNKNOWN.
- **Strict comparison.** `True ≠ 1`, `"1" ≠ 1`; int/float compare numerically. String-enum
  values compare by value. (A bug from the deleted prototype: `PackLevel.UNIT` failed to match
  `"unit"`.)
- **Exemptions [PROPOSED, M-5]:**
  `exemptions: [{when: P, justification_required: true, reviewer_role: RA}]`. A matching exemption
  turns the obligation into a `JUDGMENT_REQUIRED` item carrying the exemption reference. It never
  silently drops it.
- **Fixtures:** each `{facts, context, expected: REQUIRED|NOT_APPLICABLE|UNKNOWN|JUDGMENT_REQUIRED}`.
  The loader rejects rules without at least one REQUIRED fixture and one NOT_APPLICABLE or
  JUDGMENT_REQUIRED fixture (FR-12), and fixtures whose market differs from the rule's jurisdiction.
- **Lifecycle:** status is computed at seed time. Fixtures fail → SCHEMA_VALIDATED; fixtures pass →
  FIXTURE_TESTED. `review.approved_by` (citation must be verified) → APPROVED_FOR_DEMO.
  `review.activated` → ACTIVE_FOR_DEMO. Only ACTIVE rules enter `RuleSet.active_for(ctx)` unless a
  test passes an explicit rule set.

### 3.2 Engine 1: Obligation compiler (FR-20…26) — the intellectual centre

```python
def compile_obligations(facts, ctx, ruleset) -> CompiledSet:
    for rule in ruleset.active_for(ctx):           # jurisdiction == ctx.market, in effect at ctx.effective_at
        tri = rule.applicability.evaluate(facts, ctx)
        if tri is UNKNOWN or rule.judgment_required:  -> unresolved (UNKNOWN / JUDGMENT_REQUIRED)
        elif tri is TRUE:
            for ob in rule.instantiate(facts, ctx):     # value from fact / phrase / symbol
                if ob.value is UNKNOWN:              -> unresolved (missing value)
                merge into required[ob.stable_key]:
                    same value          -> add justification
                    different mandatory -> CONFLICT (no winner)
    return CompiledSet(required, unresolved, ruleset_hash, snapshot_hash, ctx_hash)
```

- **Pure function.** No DB, clock or network. Input hashes go into the output, and the output is
  canonical JSON, so it can be hashed.
- **Never reads the old label** (invariant I-1).
- **CONFLICT sources:** (a) two rules demand different values; (b) a fact marked CONFLICT by
  normalization (§4.2). Both block release.

### 3.3 Closure diff and change simulation

```python
closure(required, actual, exemptions):
  UNMET               = required − actual
  ORPHAN_REVIEW       = actual − required − reviewed_exceptions      # review, not "illegal"
  VALUE_DRIFT         = k in both and not satisfies(actual[k], required[k])
  JUSTIFICATION_DRIFT = k in both and justification_set differs        # e.g. rule v1.0 → v1.1
  + CONFLICT / UNKNOWN / JUDGMENT_REQUIRED carried from compile

simulate_change(change):            # read-only
  for v in portfolio.in_scope_variants():          # FULL recompute (the oracle)
      before = compile(snapshot_before, v.ctx, rules_before)
      after  = compile(snapshot_after,  v.ctx, rules_after)
      created, retired = after − before, before − after
      closure_after = closure(after, v.approved_label, v.exceptions)
      pre_existing   = closure(before, v.approved_label, ...) issues still present after
      impacted = created or retired or value/justification changed or closure_after unsafe
```

`satisfies()` handles one constraint type per `constraint` name (`udi_di_matches_approved_and_pi_present`,
`sterile_phrase_and_symbol_match_method`, …). An unknown constraint name means fail closed (review).

**Demo A expected behaviour (design intent; the benchmark oracle is authored separately):** US
variants gain `MR_CONDITIONAL_SYMBOL` + `MR_CONDITIONS_STATEMENT` (UNMET) and keep
`MR_UNSAFE_SYMBOL` as ORPHAN_REVIEW. EU variants are unaffected, because the MR rules are US-only
in the starter set. The where-used baseline flags the labels carrying `MR_UNSAFE_SYMBOL` but cannot
name the two new elements.

### 3.4 Engine 2: Controlled authoring (FR-30…35)

1. Take the compiled obligations for one variant.
2. Resolve each slot. Fact → formatted value. Phrase → `phrases[key][language]` and **its status**.
   Symbol → the project's own drawing plus reference ID (ADR-038). Method facts map via a table
   (`EO → STERILE_EO phrase + symbol`).
3. Lay out on the pack template (`templates/<pack>.yaml`: size in mm, slot order, font, min size).
   If text doesn't fit at the minimum size: **block**, never shrink further. A person may choose
   another checked arrangement of the same elements (FR-67, ADR-039); it is stored with the
   revision and is part of `template_hash`.
4. GS1 element string `(01)<GTIN>(17)<YYMMDD>(10)<LOT>`. The variable-length AI goes last, FNC1
   per GS1 rules. Encode a DataMatrix with the encoder chosen in Phase 0. Print HRI below it.
5. Render the PDF with ReportLab (deterministic mode; verify `rl_config.invariant` in Phase 3) and a
   PNG preview. Redline = element-level diff vs the previous revision, drawn as an overlay.
6. Record `{artifact_hash, ruleset_hash, snapshot_hash, phrase_lib_hash, renderer_version,
   template_hash}`. A draft phrase sets `unapproved_phrase_count > 0`, which the gate blocks.

AI (P1) may only suggest: missing phrase/rule mappings into an UNAPPROVED queue, and layouts for
step 3 that fixed checks accept or refuse and a person picks before drafting (ADR-039). It is never
called inside steps 1–6.

### 3.5 Engine 3: Verifier (FR-40…44)

| Layer | Check | Failure → |
|---|---|---|
| Structured | every required stable_key present with an allowed value; no CONFLICT/UNKNOWN; revision hashes fresh; language matches | blocking / review |
| UDI | decode the **rendered PNG** with zxing-cpp → parse AIs → GTIN check digit → DI == approved GTIN, lot/expiry == record; HRI text == decoded | blocking |
| Document | PyMuPDF text + bboxes → each slot's text found inside its slot box; no overflow/truncation | blocking |
| Language | phrase IDs approved for that language | blocking if safety phrase |
| Judgment | `judgment_required` / unknown applicability | always review |

Output: `ValidationRun{artifact_hash, …, findings[]}`. Each finding has `{stable_key, check_id,
severity, expected, actual, evidence}`. A pixel diff is supporting evidence only.

### 3.6 Engine 4: Governance (FR-50…57)

**Change state machine** (transitions enforced server-side; any other → `409 ILLEGAL_TRANSITION`):

```text
DRAFT → SIMULATED → IMPACT_CONFIRMED → AUTHORING → VALIDATING → PENDING_RA → PENDING_QA → APPROVED → RELEASED
  any active state → NEEDS_CORRECTION (back to AUTHORING) | REJECTED | ABSTAINED
  RELEASED → SUPERSEDED (when a newer revision releases)
```

**Release gate**: a pure function `release_allowed(snapshot) -> (bool, reasons[])` with every
condition from PROJECT.md §3.7, including both approvals bound to the current artifact hash and
unchanged rule-set, fact and phrase hashes. Each condition gets its own T4 negative test.

**Approval record:** `{actor_id, role, meaning, utc_ts, artifact_hash, ruleset_hash, snapshot_hash,
phrase_hash, verifier_version, reason}`. A later change to any of these hashes marks the approval
stale.

**Ledger:** `event_hash = sha256(previous_hash || canonical_json(event))`, genesis previous_hash =
64×"0". Each ledger write happens in the same DB transaction as the state change. `GET
/audit/verify-chain` recomputes the chain. Limitation stated in the UI: a DB admin can rewrite the
chain, so this is tamper-*evident* only.

**Evidence pack:** zip containing `manifest.json` (SHA-256 of every file), source snapshots, change
event, rule IDs/versions/citations (with verified flag), impacted and unaffected variants with
reasons, artwork, findings, approvals, ECO record, ledger excerpt, and a legend
(BUILT/SIMULATED/ROADMAP).

### 3.7 Engine 5: AODCL (P1, FR-60…63)

**As built (Phase 6, offline):** gate order retrieval → schema → model abstention → evidence (exact
quote, eligible source, current snapshot hash, inside a retrieved passage) → typed DSL → scope (some
market limit) → facts (known vocabulary only) → counterexample lab (the candidate's fixtures plus
metamorphic market moves it did not write). All pass → NEEDS_REVIEW; RA ACCEPT_FOR_DEMO stores an
incomplete draft text only. Code: `packages/labeltwin/ai/`, `apps/api/labeltwin_api/services/aodcl.py`.

The 8-step pipeline in PROJECT.md §3.8. Implementation notes:
- Source snapshot = curated excerpt text stored with its SHA-256. Spans are `(start, end)` offsets;
  the evidence gate checks `snapshot[start:end] == quoted_text`.
- Model output → Pydantic `CandidateObligation`. Any validation error → reject (never "repair and
  activate").
- The counterexample lab reuses the **same DSL interpreter** on the candidate's positive and
  negative fixtures, plus metamorphic variants (flip market, pack level, effective date).
- Candidates live in their own table. They can only become a rule *draft* file through human review,
  then follow the normal lifecycle.
- `NullProvider` (deterministic, returns ABSTAIN) and `CachedProvider` (replays a stored response
  labelled CACHED) make the pipeline testable offline.

## 4. Data model

### 4.1 Tables (PROJECT.md §5.1) and build order

| Phase | Tables |
|---|---|
| 1 | users, products, skus, pack_levels, market_configs, source_documents, product_snapshots, product_facts, **fact_observations [PROPOSED]**, rule_versions, rule_fixtures, phrases, symbol_refs, label_variants, **baseline label states → label_revisions + label_elements** |
| 2 | obligation_runs, obligations, obligation_justifications, change_requests, impact_items |
| 3 | label_revisions (rendered), validation_runs, validation_findings |
| 4 | approvals, eco_records, audit_events, artifact_manifests |
| 6 (P1) | **Built as one table `ai_candidates`** (report JSON holds spans, gates and lab cases; source snapshots stay in data/ as hashed files). ADR-018 |

### 4.2 Proposed addition for fact conflicts [PROPOSED, M-1]

```text
fact_observations(id, sku_id, revision, field_key, source_system[PLM|ERP|RIM|GUDID],
                  typed_value_json, observed_at, source_document_id, source_ref)
```

Normalization rule: all observations of a field agree → one `product_facts` row. If they disagree,
the `product_facts` row gets `typed_value_json = null` and `verification_status = CONFLICT`. The
compiler sees UNKNOWN and the verifier raises CONFLICT (blocking). This needs `CONFLICT` added to
the provenance/verification vocabulary.

### 4.3 Invariants (enforced by DB constraints and/or tests)

| ID | Invariant | Enforced by |
|---|---|---|
| I-1 | Compiler never reads existing label state | code review + test that compiles with an empty label store |
| I-2 | Snapshots and rule versions are immutable once stored | service layer rejects updates; unique (rule_key, version) |
| I-3 | Only ACTIVE_FOR_DEMO rules reach the compiler (outside explicit test rule sets) | `RuleSet` constructor |
| I-4 | No LLM output reaches a rule, phrase or release without human approval | separate candidate tables; T4/AI tests |
| I-5 | Approvals bind to hashes; any hash change → stale | gate function + tests |
| I-6 | Ledger write and state change are in one transaction | service pattern + test that forces a failure |
| I-7 | Unknown / judgment / conflict never yields PASS | verifier tests |
| I-8 | Same inputs → same content hashes | determinism test (T5) |
| I-9 | Synthetic GTINs use GS1's example prefix `0614141` | data contract test |

## 5. API contracts (PROJECT.md §6.1 is authoritative for the endpoint list)

Conventions: prefix `/api/v1`; Pydantic request/response models; UTC ISO-8601; typed errors
`{"error": {"code": "STALE_ARTIFACT", "message": "...", "details": {...}}}` with 400/403/404/409/422/429;
**required `Idempotency-Key` header on approval-decision, release and change-commit POSTs (built, ADR-019)**;
**`GET /benchmarks`, `GET /benchmarks/{run_id}` built; `POST /rules/{id}/approve`, `POST /products/import`, `POST /rules/{id}/fixtures/run` not built (ADR-020)**; pagination `?limit&offset` on list endpoints.

Endpoint build order by phase:

| Phase | Endpoints |
|---|---|
| 0 | `GET /health` |
| 1 | `GET /products`, `/products/{id}`, `/products/{id}/snapshots`, `/rules`, `/sources` (read-only); seeding is CLI only |
| 2 | `POST /changes/simulate`, `GET /changes/{id}/impact` (built; the where-used baseline is returned inside the simulate response instead of a separate endpoint) |
| 3 | `POST /changes/{id}/draft-labels`, `GET /labels/{rev}`, `/artwork?format=pdf\|png`, `/redline`, `POST /labels/{rev}/verify`, `GET /labels/{rev}/findings` (built). Additions: `POST /labels/draft` (one variant, optional change), `GET /labels?change_id=` (list), `GET /labels/{rev}/redline.png` (overlay), `GET /products/{id}/variants` |
| 4 | **Built:** `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /changes/{id}/commit`, `POST /approvals/{rev}/decision` (password re-entry + reviewed `artifact_hash`), `POST /labels/{rev}/release`, `GET /labels/{rev}/trace/{element}`, `GET /evidence/{rev}/download`, `GET /audit/{rev}`, `GET /audit/verify-chain`, `POST /demo/seed` (operator). Additions: `GET /labels/{rev}/gate` (preview, no state change), `GET /approvals/{rev}`, `POST /sandbox/inject` (§6). Not built: idempotency keys (repeat POSTs are refused by the state machine instead) |
| 5 | `GET /benchmarks/{run_id}` |
| 6 | **Built (P1, research demo):** `GET /ai/status`, `GET /ai/source-snapshots`, `GET /ai/tasks`, `POST /ai/candidates` (retrieval + proposal + all gates + counterexample lab in one call; the spec's separate `/challenge` is folded in), `GET /ai/candidates`, `GET /ai/candidates/{id}/evidence`, `POST /ai/candidates/{id}/review` (RA; never activates). Not built: `/rules/proposals` (review produces a draft text instead) |

The request/response shapes in PROJECT.md §6.1 are binding examples (`dry_run`, `simulation_only`,
`unaffected_variant_ids`, `why[]`).

## 6. Judge-mode fault injection [BUILT in Phase 4, M-8]

`POST /api/v1/sandbox/inject` with `{revision_id, fault: CORRUPT_GTIN|REMOVE_PHRASE|SWAP_FILE|
UNKNOWN_FACT|CONFLICT_FACT, value?}`. The server copies the revision into a `sandbox=true` revision,
applies the fault **after rendering** (same code as the benchmark mutation injector), runs the
verifier and attempts release. The response is the blocked gate with reasons. Sandbox revisions can
never be released and are purged on reset. Input is bounded: GTIN = 14 digits, phrase from a list.
