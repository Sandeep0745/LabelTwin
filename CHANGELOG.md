# Changelog

## Unreleased — 2026-12-07 (e) · Line-check acceptance semantics

- **Line check (ADR-025, three outcomes):** `decide()` now returns ACCEPT only when every identity
  check passes **and** the artwork comparison is MATCH. An UNCONFIRMED comparison (photo-like,
  rotated or cropped capture, or a small ambiguous difference) gives `REVIEW_REQUIRED` with
  `ARTWORK_UNCONFIRMED`; a scan whose artwork was never compared gives `REVIEW_REQUIRED` with
  `ARTWORK_NOT_COMPARED`. Blocking reasons (wrong barcode data, wrong or superseded revision,
  `ARTWORK_MISMATCH`, stale work order) take precedence: HOLD, with review reasons still listed.
  Previously an unconfirmed or missing comparison was ACCEPT. Reasons carry `severity`
  (`blocking` / `review`); the ledger records `PACK_REVIEW_REQUIRED`; the Line Check screen shows
  the amber outcome and the artwork status. Pair scans (pouch + carton barcodes) are unchanged.
- **Tests:** 15 new (`tests/unit/test_line_decision.py`, `tests/integration/test_line_decision.py`):
  exact match, incorrect artwork, photo-like, rotated and cropped captures, ambiguous difference,
  unconfirmed artwork with correct barcode and revision, missing comparison, wrong revision and wrong
  production data with correct artwork, and combined blocking + review findings. Full suite: 781
  passed, 1 opt-in skipped.
- **README:** test count, OCR before/after figures, held-out reproduction command.

## Unreleased — 2026-12-07 (d) · Engineering improvement pass (phases 1–6)

- **Impact categories (D-004/D-005):** every impacted variant now carries structured
  `impact_categories` (OBLIGATION_CHANGE, VALUE_CHANGE, JUSTIFICATION_CHANGE, CLOSURE_ISSUE,
  HEADER_CHANGE, BARCODE_CONTENT_CHANGE, PRINTED_FIELD_CHANGE) and `explanations`; the impact hash
  is unchanged (derived fields are excluded). New change type `catalog_no`. The Impact Workspace
  shows the categories. `scripts/d005_adjudication.py` lists the 48 flags beyond frozen key v1
  (CE-11 8, CE-17 8, CE-22 32; all printed-only, none obligation-level) for an independent
  reviewer; the frozen key is read, never written. Adjudication itself is NOT done.
- **Uploaded-label check `upload-check-0.3.0`:** German and French Tesseract models (tessdata_fast,
  pinned sha256, Apache-2.0); rendered-visibility check (`TEXT_NOT_VISIBLE`,
  `TEXT_OUTSIDE_PRINT_AREA`: covered, white-on-white, invisible-mode and cropped text no longer
  pass on the text layer); token-sequence OCR matching; page-count and page-size limits; GS1
  verification reported at three levels (barcode / printed content / production record).
  `scripts/measure_upload_ocr.py` fixed (it compared against "PASS") and extended with degraded
  conditions; DEV_SELF_TEST runs in `artifacts/evaluation/20261207-upload-ocr-*` (the matcher was
  tuned on these renders: development data, not held-out).
- **Line check:** the printed artwork is compared with the approved PDF (`ARTWORK_MISMATCH` holds
  a pack whose revision code is genuine but whose artwork is not); photo-like captures are
  UNCONFIRMED, never judged. The manufacturing challenge harness accepts capture-condition columns
  and reports results by condition.
- **Concurrency:** parallel-thread tests for releases (fresh keys and one key), signatures and
  conflicting decisions (`tests/integration/test_concurrency.py`).
- **Source monitoring intake** (`labeltwin.rules.source_monitor`): schedule, integrity and
  source-id checks, de-duplication by excerpts hash, review queue naming the rules citing changed
  clauses; never activates a rule.
- **PLM/ERP adapter** (`labeltwin.compiler.source_adapter`): schema checks, re-delivery
  de-duplication, record-id reuse and same-system conflicts refused; cross-system disagreement is
  passed to the compiler as CONFLICT.
- **AI boundary contract test:** AI modules import nothing that signs, releases or commits; no AI
  route activates, signs or releases. The existing AODCL "no activate route" assertion inspected
  `app.routes`, which hides included routers, so it checked nothing; it now uses the OpenAPI paths.
- **Scalability benchmark** `scripts/scale_bench.py` (32 to 10,000 synthetic variants).

## Unreleased — 2026-12-07 (c) · Repository presentation and browser test

- README rewritten as the project's front page: problem, pipeline, results, stack, quickstart,
  layout and limitations.
- Browser end-to-end test: the reference 7 Fr pouch is now a print job carrying its revision code
  (ADR-037), and the 9 Fr case expects `POUCH_REVISION_NOT_CURRENT`. The test had not been updated
  when ADR-037 added the pairing check; CI found it on its first run.
- `docs/your-pending-tasks.md` renamed `docs/open-evidence-items.md`; internal tester packs and an
  empty `tests/e2e/` placeholder removed from the repository.

## Unreleased — 2026-12-07 (b) · Ledger anchors, OCR fallback, CI, second AI-run kit

- **Ledger anchoring (tamper evidence beyond the chain):** every release appends the ledger head
  (seq, event_hash) to `ARTIFACT_DIR/ledger/anchors.jsonl`, outside the database; every evidence
  pack carries `audit/ledger_head.json`. `/audit/verify-chain` and the pack's chain check now fail
  when anchored events were deleted ("truncated or replaced") or rewritten, which the hash chain
  alone cannot see (deleting the newest events leaves a valid chain). `/audit/verify-chain` also
  accepts a head from an exported pack. Tests: unit + `test_t4_deleting_the_latest_events_...`.
- **OCR fallback for image-only uploads** (`upload-check-0.2.0`): a page with no text layer is
  read by the bundled Tesseract English model. OCR can only confirm text (UNKNOWN -> FOUND); what it
  cannot read stays UNKNOWN for review, so it never passes a missing element and never blocks on a
  misread; a scan is always REVIEW_REQUIRED. New report field `text_source`
  (text_layer | ocr | none). DEV measurement over all 32 variants rasterised at 300 dpi
  (`scripts/measure_upload_ocr.py`, benchmark.md §15): 64/104 text elements confirmed (en 40/56,
  de 16/24, fr 8/24); 72 removed-element scans: 0 false passes, 0 blocks.
- **CI** (`.github/workflows/ci.yml`): ruff (code dirs only), mypy, pytest, offline demo rehearsal,
  web lint + build, and the opt-in Chromium end-to-end release test (`LABELTWIN_BROWSER_TEST=1`,
  playwright-core installed only in the CI job). Not yet run: needs a push.
- **Second pre-registered AI run, kit only** (`docs/ai-run-v2/README.md`): empty case template
  `data/ai_corpus/blinded_v2_TEMPLATE.yaml` for an outside preparer, `scripts/freeze_blinded_cases.py`
  (refuses placeholders, unknown sources, re-freezing), `run_blinded_ai.py --cases`. No case or
  expected outcome was written by the system builder; v1 runs are unchanged.

## Unreleased — 2026-12-07 · Coverage gaps as governed rules; reproducible setup and benchmark labels

- **Four reviewed gap rules (M-11, backlog H-13, `reviewer_kind: ai_provisional`)** in
  `data/curated_rules/proposed/`: EU-USE-BY-DATE (MDR Annex I 23.2(i)), US-DATE-FORMAT
  (21 CFR 801.18(a): the printed date's format; printing it on US labels is demo policy),
  EU-AUTHORISED-REP (23.2(d): the fictional manufacturer is in India) and EU-MD-INDICATION
  (23.2(q)). Not active: each enters through a `rule_add` change (simulate, commit, draft, verify,
  RA + QA, release), so the 10 active rules and the frozen Phase 7 benchmark are unchanged.
- Supporting data: new saved source `data/sources/ecfr-21-801-18.json` (eCFR as of 2026-12-03,
  fetched 7 Dec; the snapshot cited by the active rules is untouched); facts
  `manufacturer_outside_eu`, `authorised_rep_name`, `authorised_rep_address` (FICTIONAL); symbols
  USE_BY and MEDICAL_DEVICE (schematic placeholders, ISO references unverified, H-4); template
  slots for the new elements. The use-by date prints as YYYY-MM-DD from the same expiry as GS1 AI (17).
- Tests: `tests/integration/test_regulatory_gap_rules.py` (10): each rule loads with passing
  fixtures and stays provisional; each rule_add names every affected variant (24 EU or 8 US) and
  the new elements, which where-used cannot find; EU use-by date drafted, printed ISO, verified,
  signed, released and traced.
- **Setup:** `[tool.uv] default-groups = ["dev", "analysis"]`, so `uv sync` / `dev.py setup`
  installs pandas and the full suite collects on a clean checkout (it stopped at
  `tests/integration/test_stage9.py` before).
- **Benchmark labels:** an untagged held-out run is PRE_REGISTERED only if clean, from a git commit
  and its frozen data hash matches `PREREGISTRATION_phase7.json`; otherwise the new kind LATER_RUN.
- **Later held-out run** `20261206-e680a43-20261122-heldout` on current code: recall 262/262,
  precision 262/310 against key v1 (D-005, benchmark.md §14). v2 key template for an outside
  preparer: `data/oracle_manifests/change_events_v2_TEMPLATE.yaml`, `docs/answer-key-v2/README.md`.

## Unreleased — 2026-12-06 · Pack levels must agree (ADR-037) and the two-halves deck story

- **Release set (ADR-037 a):** when one change drafts more than one pack level of a SKU, market
  and language, those revisions release together. Releasing one requires every member to be
  verified and RA + QA signed on its own hash, then all go out in one transaction; otherwise
  `CROSS_LEVEL_NOT_READY` names the members still pending (ledger `RELEASE_REFUSED`). A level
  the change affects but nobody drafted blocks too (`NOT_DRAFTED`). The gate
  preview lists the set (`release_set`), the Review page shows it, and the release reply lists
  `released_with`.
- **Pair check reads each pack's revision (ADR-037 b):** `scan_pair` now holds a pouch or carton
  that is not the artwork revision in effect (`*_REVISION_CODE_MISSING`, `*_REVISION_SUPERSEDED`,
  `*_REVISION_NOT_CURRENT`, `*_HASH_MISMATCH`, `POUCH_REVISION_UNAVAILABLE`). The carton part was
  added while building: the pair check did not read the carton's revision code either.
- **Cause of the E8 finding** (MR Unsafe pouch accepted beside an MR Conditional carton):
  `scripts/demo_pair_check.py` released Demo A for the carton only and rendered the pouches from
  the pre-change facts. The script now prints the released pouch from its own work order; the old
  pre-change pouch is a new held case and the challenge has a `stale_pouch_revision` class.
- Tests: new `tests/integration/test_release_set.py` (3) and
  `test_pair_check_holds_a_pack_level_that_is_not_in_effect`; helpers and 10 existing tests now
  sign both pack levels before releasing. Scripts updated the same way: demo-check, BL-01 demo,
  line-check demo, perf probe (its happy path now covers two labels), browser release check.
- **openFDA re-check** (network calls approved by the user): recall and MAUDE counts from the
  21 Nov research file reproduce (+4 records); the 542-event keyword pool does not (407 with a
  rebuilt regex), so the 50-case coding stays PRELIMINARY
  (`docs/reviews/2026-12-06-openfda-recheck.md`).
- **Deck:** slide 1 subtitle tells both halves (right content, right variant); slide 2 FMEA gains
  'Pouch and carton disagree'; slide 3 is now 'Two Ways a Variant Goes Wrong, Both Closed' with
  the FDA evidence band (PRELIMINARY coding labelled) and the closure vs identity halves (WR-83
  moved to the notes and slide 7 limits); slide 4 strip updated. Screen 4 is still the 22 Nov capture.

## Unreleased — 2026-12-06 · Fixes before the judges run the prototype

- **Line Check on a fresh demo:** the pack list shows only labels with released LabelTwin
  artwork; with none, the screen explains how to release one instead of failing with
  NO_RELEASED_ARTWORK. New `python scripts/dev.py demo-release` (run on purpose, after seed):
  releases CVC-7020-20-1L US unit and shelf through the normal gate (draft, verify, RA and QA
  sign-offs, release, all in the ledger) with the demo accounts; every sign-off reason says the
  script made it. Skips a label already released; stops before signing if verification fails;
  Demo A still affects 8 labels. 5 tests (`tests/integration/test_demo_release.py`).
- **Draft buttons:** "Draft label" (Label Studio) and "Draft labels for affected variants"
  (Impact Workspace) are greyed out for anyone but an engineer, matching the API.
- **Translation Check:** the French header finding now says what it means: English 'lumen' is
  printed on the French label because the header comes from product data and is not localised in
  this prototype (still a review finding; phrase findings keep their wording). 2 tests.
- **Status page:** the views heading counts the views ("Views (13)").

## Unreleased — 2026-12-06 · Demo re-seed and deck slide 10

- Demo database re-seeded (48 labels, 10 active rules, no work items) and every screen clicked
  through with no console or server errors; no approve, sign or release step was taken.
- Deck slide 10: the Built column now lists the advisory checks (label upload, artwork compare,
  translation, source re-check, risk order) and the AI helpers (wording, back-translation, prompt
  to label); the Roadmap column names the AI-written lists H-8 to H-12 as provisional; the speaker
  notes give the FR numbers, the open items H-8 to H-12 and the 6 Dec source re-check result.
  Cards made taller so the text fits. `VariantSafe_Round2.pptx` and `.pdf` rebuilt.

## Unreleased — 2026-12-06 · Source re-check: live fetch as a new version (FR-48, ADR-032 g)

- `scripts/fetch_sources.py` now saves fetched official text only as a NEW version,
  `data/sources/versions/<name>/<as_of>-FETCHED.json` (provenance PUBLIC_FETCHED: fetched, not
  reviewed). It never writes the cited snapshots the rules point to (before, it overwrote them).
- `--ecfr` fetches the same 21 CFR 801 sections at the date eCFR reports for title 21
  (`--ecfr-date` to choose one); `--mdr-celex <id>` fetches the same three EU MDR provisions for
  an explicit CELEX id (consolidated-version markers removed).
- Safe by construction: the same text again is left alone; different text under an existing name
  is refused; a version of another document is refused; a missing clause means nothing is saved.
  The Source Re-check screen lists the new version like any other.
- 11 new offline tests with a fake fetcher (`tests/integration/test_fetch_sources.py`).
- First live run (user-approved, 6 Dec): eCFR as of 2026-12-03, all five cited 21 CFR 801
  sections unchanged; EU MDR consolidated version 2026-01-01 (CELEX 02017R0745-20260101), Article
  20 and 27 unchanged, **Annex I 23.2(h) changed: 'Part C of Annex VII' -> 'Part C of Annex VI'**
  (review required for the rules citing 23.2; nothing was changed automatically).

## Unreleased — 2026-12-06 · Prompt to label (FR-66, ADR-036)

- New **Describe the label** box at the top of Label Studio, and API `POST /api/v1/label-prompts`
  (engineer) and `GET /api/v1/label-prompts` (anyone signed in).
- A plain-language request ("Make a German unit label for CVC-7020-20-3L") fills in the form only:
  SKU, pack level, market, language and an optional committed change. A fixed keyword reading
  always runs; a model reading may name catalogue values only. Where they disagree nothing is
  chosen. Result RESOLVED, AMBIGUOUS (pick one of the listed labels), NOT_FOUND or UNCLEAR.
- It never writes label text: quoted text, claim words, edits, layout wishes, approval or release
  requests and instruction overrides are listed and ignored. The person presses Draft; the normal
  rules, slot plan, verification and release gate apply. A draft made from the request records it
  (`prompt_id` on `POST /api/v1/labels/draft`; must match a listed label and change; once only).
- Stored in new table `label_prompts` (migration 0011, cleared by a demo reset). Ledger events
  LABEL_PROMPT_READ and LABEL_PROMPT_USED.
- Offline: hand-written fixtures labelled FIXTURE (`data/ai_corpus/label_prompt_fixtures/`; one
  invents a SKU, one gives the wrong language), else the fixed reading alone. LIVE Gemini only when
  AI requests are enabled, under the one daily cap now shared by all four AI features. Word lists
  and fixtures: backlog H-12.
- 51 new tests (`tests/unit/test_label_prompt.py`, `tests/integration/test_label_prompts_api.py`).
- One recorded live call (user-approved) with the injection request:
  `artifacts/ai_runs/20261206-052547-…-prompt-lp-8a4fa1fde30c7361/`: gemini-2.5-flash chose
  CVC-7020-15-3L unit EU-fr and listed the instruction and the text as ignored (RESOLVED).
- Browser-checked on 6 Dec (resolved, ambiguous, injection, no-fixture and auditor paths; draft
  linked to its request); three display fixes.

## Unreleased — 2026-12-06 · AI back-translation of DE/FR phrase text (FR-65, ADR-035)

- New section **4 · AI back-translation** in the Translation Check view, and API
  `POST /api/v1/translations/back-translate` (engineer or RA) and
  `GET /api/v1/translations/back-translations` (anyone signed in).
- The model sees **only** the German or French text in effect, never the reviewed English, and
  translates it back literally. Fixed checks compare its English with the reviewed English:
  numbers and units, codes, glossary terms and negations (a lost or extra "not"). All findings
  are `review`; a word diff is shown. "No difference found" does not prove the translation right.
- Stored in new table `back_translations` (migration 0010, cleared by a demo reset) with the
  source text's hash: a result for a text that later changed is marked STALE. One ledger event
  per request. Never changes the library, a label or the gate.
- Offline: hand-written fixtures labelled FIXTURE (`data/ai_corpus/back_translation_fixtures/`;
  one deliberately drops a negation). LIVE Gemini only when AI requests are enabled, under the one
  daily cap now shared by all three AI features. Negation words and fixtures: backlog H-11.
- One recorded live call (user-approved): `scripts/run_back_translation_live.py SINGLE_USE de` ->
  `artifacts/ai_runs/20261205-194401-…-back-SINGLE_USE-de/`: gemini-2.5-flash read "Nur zum
  Einmalgebrauch. Nicht wiederverwenden." as "For single use only. Do not reuse." (no difference
  found by the checks).
- 17 new tests (`tests/unit/test_back_translation.py`, `tests/integration/test_back_translation_api.py`).
- Browser-checked on 6 Dec (good, flagged, no-fixture, no-text and auditor paths); two display fixes.

## Unreleased — 2026-12-05 · Wording assistant: AI-drafted phrase wording, human-approved (FR-64, ADR-034)

- New **Wording Assistant** view and API under `/api/v1/phrase-drafts`: AI drafts one phrase
  wording or translation, grounded on the saved official clause its rules cite, the reviewed
  English text and the glossary.
- Fixed checks on every answer (`packages/labeltwin/ai/phrase_draft.py`): exact JSON, at most 200
  characters, no certification / approval / conformity / guarantee claims (EN/DE/FR; list written
  by Claude, backlog H-10), a quoted source must really be in the saved excerpt, and the text must
  change and be translated. The translation consistency check (FR-47) is attached as advice.
- People decide: an engineer or RA **adopts** a passing text (or an edit, re-checked) into the
  library as a **DRAFT**, so every label using it fails verification and the release gate until an
  **RA who did not adopt it approves the exact text** (bound by its SHA-256). An RA can withdraw it;
  the reviewed file text then applies again. Every step is a ledger event.
- The library file is never written: adopted wording is an overlay (new table `phrase_drafts`,
  migration 0009) applied through one dependency to every route that drafts, verifies, gates or
  checks labels. A demo reset returns to the file.
- Offline it replays hand-written fixtures labelled FIXTURE (`data/ai_corpus/phrase_fixtures/`).
  LIVE Gemini only when AI requests are enabled, under one daily cap now shared with the AI lab.
- One recorded live call (user-approved): `scripts/run_phrase_draft_live.py`, output in
  `artifacts/ai_runs/20261205-165056-…-phrase-MR_CONDITIONAL_STATEMENT-de/`. gemini-2.5-flash
  proposed a German wording that passed the fixed checks but dropped the term "MR Conditional"
  that the cited FDA guidance asks for: the checks cannot judge meaning, so a person reviews.
- 25 new tests (`tests/unit/test_phrase_draft.py`, `tests/integration/test_phrase_drafts_api.py`).
- Browser-checked on 6 Dec (request, adopt, approve, withdraw, reject, dismiss); four display fixes from it.

## Unreleased — 2026-12-05 · Rule-based release risk ranking (FR-49, ADR-033)

- New **Release Risk** view and read-only `GET /api/v1/release-risk`: every label variant ranked
  before release by a transparent points score, with each reason and item listed, and a per-SKU
  roll-up. Signals: missing or wrong required content against the label in effect, content whose
  rules changed, elements no rule needs, unknowns and conflicts, judgment items, unapproved
  wording, authoring issues, rules added or re-versioned by a recent governed change, rules flagged
  by the latest source re-check (FR-48), look-alike sibling packs (one identity fact different)
  and the latest verifier findings.
- Weights in `data/risk/release_risk_policy.yaml`, written by Claude, `ai_provisional` (backlog
  H-9). **Not machine learning and not a probability**: no outcome data exists, so nothing is
  fitted or calibrated. The release gate does not read the score.
- No AI, no new dependency, nothing stored, no ledger event.
- 15 new tests (`tests/unit/test_release_risk.py`, `tests/integration/test_release_risk_api.py`).

## Unreleased — 2026-12-05 · Source re-check of saved regulation text (FR-48, ADR-032)

- New **Source Re-check** view and API under `/api/v1/regulatory-sources`: on request, compare the
  official text the rules cite (eCFR 21 CFR 801, EU MDR, FDA MR guidance excerpts) with a newer
  saved version, clause by clause:
  - each clause UNCHANGED, FORMAT_ONLY (quotes, dashes, spacing), CHANGED, ADDED or REMOVED, with
    the added and removed words highlighted;
  - the rules citing a changed or removed clause (from `evidence_ref`, active and proposed) go to
    review, with the label variants those rules shape today (compiled, not read from old labels);
  - damaged snapshots (hash mismatch) or a version of another document are never compared.
- Newer versions live in `data/sources/versions/<name>/`; the cited snapshots are never changed.
- Offline demo version `data/sources/versions/ecfr-21-801/2026-12-05-SIMULATED.json`, written by
  Claude: one invented edit to 801.109(b)(1). It is **SIMULATED, not law**, and says so in the file,
  the API answer and the view.
- Not continuous monitoring and no live fetch (that needs network approval; `fetch_sources.py`
  would first have to stop overwriting the cited files). One SOURCE_RECHECKED ledger event per
  re-check. No AI, no new dependency.
- 19 new tests (`tests/unit/test_source_recheck.py`, `tests/integration/test_source_recheck_api.py`).

## Unreleased — 2026-12-05 · Translation check of EN/DE/FR label text (FR-47, ADR-031)

- New **Translation Check** view and read-only API under `/api/v1/translations`:
  - **label set:** one SKU's labels for a market (EU: en, de, fr), as required today or after a
    change, side by side. Every element must be in every language; numbers with units (decimal
    comma read as decimal; Fr = Ch), codes (REF, notified body, lot, barcode data) must match;
    glossary terms must be used; phrase text identical to English is flagged as untranslated;
    unapproved wording blocks.
  - **proposed translation:** a new DE/FR wording for a library phrase is checked against its
    English text before anyone approves it; the library is never changed.
  - **library coverage:** every phrase x language, with the languages each phrase needs worked out
    by planning all label variants; a needed but missing or unapproved translation blocks.
- New `data/translations/glossary.yaml` (6 terms, written by Claude, `ai_provisional`, backlog H-8):
  its findings go to review, never block.
- First real finding: the French catheter labels print the English header ('1-lumen'; glossary:
  'lumière'), so they need review. German 'Lumen' matches.
- Consistency only, never "translation validated": a fluent but wrong translation with the right
  terms and figures passes. No AI back-translation (it would need Gemini and network approval). No
  new dependency; nothing stored; no ledger event.
- The compliance-check service's planning steps were moved into a shared `required_content` helper,
  which the translation check also uses (no behaviour change; its API tests still pass).
- 28 new tests (`tests/unit/test_translation.py`, `tests/integration/test_translation_api.py`).

## Unreleased — 2026-12-05 · Artwork comparison: approved vs revised (FR-46, ADR-030)

- New **Artwork Compare** view and `POST /api/v1/compliance/compare-artwork`: upload revised
  artwork and compare it with the approved version, given as a second upload or as a released (or
  superseded) LabelTwin revision.
- Reports four kinds of difference, each numbered and highlighted on both pages: **text** added,
  removed or changed (capitalisation-only changes say so); **layout** shifts over 0.5 mm, with the
  shift in mm (a block moved elsewhere is one move, not a delete and an add); **barcode** changes
  by GS1 application identifier (GTIN, expiry, lot), GS1 lost, added, moved or no longer decodable;
  **graphic** changes outside the text and the barcode (for example a swapped symbol picture).
- Pages of different size, pages without a text layer and multi-page files limit what is compared
  and say so (verdict INCOMPLETE), never "no differences". Descriptive and advisory: it does not
  judge whether a change is acceptable; uploads are not stored; each comparison writes one
  `ARTWORK_COMPARED` ledger event. No AI, no new dependency.
- Shared code: the barcode decoder now also returns where the symbol is in the image; the PDF opener
  and upload decoder from the compliance check are public (`open_pdf`, `decode_upload`).
- 25 new tests (`tests/unit/test_artwork_compare.py`, `tests/integration/test_artwork_compare_api.py`),
  one added after the browser check found a re-typeset line split into one move per word.

## Unreleased — 2026-12-05 · Compliance check of an uploaded label PDF (FR-45, ADR-029)

- New **Compliance Check** view and `POST /api/v1/compliance/check-upload`: upload any label PDF,
  choose its variant (and optionally a change, lot and expiry). Each element the approved rules
  require is looked for in the file, with the rule and clause behind it: FOUND, MISSING, MISMATCH
  (what was printed instead), NOT_APPROVED or UNKNOWN.
- The GS1 DataMatrix is decoded from the page image: GS1, check digit, device identifier, required
  lot/expiry, printed UDI text equal to the barcode, and the lot/expiry entered by the user.
- This project's schematic symbols are read from pixels; other symbol artwork, pages without a text
  layer and multi-page files go to review, never pass. Approved phrases or symbols printed but no
  longer required are flagged for review.
- Advisory only: verdict BLOCKED / REVIEW_REQUIRED / SELECTED_CHECKS_PASSED, never "compliant"; the
  file is not stored; each check writes one `UPLOAD_CHECKED` ledger event. No AI, no new dependency.
- 34 new tests (`tests/unit/test_upload_check.py`, `tests/integration/test_upload_check_api.py`).

## Unreleased — 2026-12-04 · E3 screening hand-review sheet

- `scripts/eligibility_review.py`: `sheet` turns a recall/MAUDE `frame.json` and its
  `eligibility-review.json` into a CSV (opens in Excel) with narrative excerpts, full-text files and
  a binding file; `apply` reads the filled CSV, refuses blank, inconsistent or edited rows and a
  sheet made from other inputs, and writes a new reviewed frame, the filled form and a summary that
  runs the existing sampler's quota check. Received files are never changed. 8 new tests
  (`test_eligibility_review.py`).

## Unreleased — 2026-12-04 · Ledger hashes numbers as PostgreSQL stores them

- Bug (PostgreSQL only): a fitted confusion model containing `-0.0` broke the audit hash chain.
  JSONB has no negative zero, so the re-read payload no longer matched its hash and every later
  `/perception-risk/decisions` call returned `409 LEDGER_INVALID`. SQLite kept the text, so the
  SQLite suite passed.
- `labeltwin.domain.hashing.storable()` returns a value as JSON columns read it back (`-0.0` →
  `0.0`; floats ≥ 1e16, written as `1e+16`, → the exact integer). `ledger.append` hashes and stores
  that form; `verify` is unchanged, so existing events verify as before.
- `scripts/confusion_model.fit` applies it to the parameters before `parameters_hash`, so a model
  read back from the ledger or a JSON column still matches its own hash. Models fitted before this
  change carry `-0.0` in their hash and must be refitted.
- 2 new tests (`test_ledger_numbers.py`, `test_fitted_parameters_hash_their_stored_form`), each
  shown to fail on the old code.

## 0.30.0 — 2026-12-01 · H-2/H-6 review follow-ups

- M-11 lists MDR Annex I 23.2(p) as a known gap; BL-04 correction note added (frozen cases unchanged);
  the 't the' in MDR 23.2(i) confirmed as in the official EUR-Lex text (2017 OJ and 2025 consolidation).

## 0.29.0 — 2026-12-01 · Answer key and AI cases peer-reviewed (H-2, H-6 closed)

- `docs/reviews/2026-12-01-awnikant-ajay-answer-key-and-ai-cases-review.md`: 6 random answer-key events (6/6 agree) and all 10 AI blinded cases (10/10 agree), by a
  CSE student outside the team; frozen key and cases unchanged.
- `discrepancies.yaml` D-005 (OPEN): T2 impact compares required elements only; barcode lot/expiry
  and header text changes (CE-22, CE-11 US, CE-17) are outside it. Deck slide 10 notes updated.

## 0.28.0 — 2026-12-01 · WR-83 second-family exercise recorded; CN03 miss logged

- `docs/reviews/2026-11-28-wr83-second-family-reviewer-variation.md` (+ the 64-row table): reviewers 19/20, LabelTwin 12/20 on a second device family; expected
  answers written by the project author without seeing LabelTwin's output (not frozen).
- `discrepancies.yaml` D-004 (disclosed as a known gap, user decision): LabelTwin missed the CN03 printed device-name change on all 8
  long-ruler labels; likely the disclosed MDR 23.2(a)/(b) coverage gap (M-11). No code changed.

## 0.27.0 — 2026-12-01 · Timing study scored (2 reviewers, 4 sessions)

- `data/timing_study/timing_sheet.csv` and `submissions/R1-A, R1-B, R2-A, R2-B.yaml` filled from the project
  author's files for the sessions of 23 Nov; scored as run `20261201-103831`: all 8/8, HOLD; by hand 12.0/12.0 min,
  LabelTwin 11.0/13.0 min (no time saving observed, n=2). Facilitator: Pranjal Tyagi (project author);
  pauses and paper forms not recorded.
- Deck slide 9 'Observed reviewer time' panel now shows these minutes (was PENDING); PDF re-exported.

## 0.26.0 — 2026-12-01 · Language and symbol review recorded (H-3 closed as peer review)

- `docs/reviews/2026-12-01-salil-jha-language-symbol-review.md`: Salil Jha's review, recorded on the project author's confirmation. All 9 phrase rows OK;
  phrase library now `reviewer_kind: human` with the reviewer's limits in each note (not independent,
  French via Google Translate, DE/FR not linguist-validated).
- H-4 stays open for the ISO/ASTM rows (no standard opened); CE mark row confirmed against public EU text.
- Deck slide 10: "Phrases peer-reviewed; DE/FR not linguist-validated"; notes updated.

## 0.25.1 — 2026-12-01 · Independent challenge: "nothing is affected" cases allowed

- `independent.check` accepted no way to write a no-impact probe: `expected: []` was refused as
  missing, and listing a variant with no changes scores it as impacted. Now `expected` must be a
  list and may be empty; a missing key is still refused ("use [] if no label is affected"). Found
  in an AI-prepared dry run of the kit on a second family (not committed; not independent
  evidence). Template note added. 2 new tests (fail on the old code).

## 0.25.0 — 2026-12-01 · Outside clause review recorded; findings disclosed on slide 10

- `docs/reviews/2026-12-01-Dinesh Saini-AI Data Labeler-Annotator-clause-review.md`: an outside reviewer, Dinesh Saini (AI data
  labeler/annotator, 2 years; not an RA) reviewed 3 of 11 rules. Findings R1-R3 checked against the saved sources and rule
  files; user decision: disclose as known gaps (requirement.md M-13). No rule changed.
- Deck slide 10 Roadmap: "More rules (MDR 23.2 d, i, q gaps)" is now "Rule gaps: 23.2 d/i/q, Rx,
  serial, EO only"; speaker notes give each gap in full. PPTX rebuilt, PDF re-exported by
  PowerPoint; only slide 10 text and notes changed.

## 0.24.0 — 2026-11-23 · Timing-study scorer: rehearsal, status, label-by-label disagreements

- `scripts/timing_study.py status` names every missing reviewer/task/field; `score` scores the
  sessions that exist and lists the rest as "not collected"; each report shows every
  disagreement with the key label by label (submitted vs expected).
- `rehearsal --csv ... --minutes ...` turns a dry-run CSV into R1/R2 sessions (names removed) and
  scores them under the git-ignored `artifacts/rehearsals/`, labelled REHEARSAL with invented
  minutes; the deck never reads it. Dry run of 23 Nov: all four sessions represented.
- Fixed: two runs in the same second no longer collide; a blank timing-sheet cell no longer
  erases a reviewer's role. No genuine sessions collected yet; slide 9 stays PENDING. 363 tests.

## 0.23.0 — 2026-11-23 · Family header template and header check (FieldScale WR-83 review, ADR-026)

- A visual review of two German unit-pouch proofs of the FieldScale WR-83 wound ruler held both:
  the header printed 'None Fr', 'None cm', 'None-lumen' (catheter text), and proof Y showed the
  do-not-reuse picture beside the lot code. LabelTwin had **missed the header** (it was hard-coded);
  the symbol was already caught (ADR-022).
- Families may now state their approved header (`label_header`); drafting refuses a header field
  with no value; the verifier blocks `HEADER_MISSING_VALUE` / `HEADER_MISMATCH` (`verify-0.3.0`).
  CVC-7020 keeps its header: artwork and benchmark verdicts unchanged (held-out rerun checked).
- Review recorded with Salil Jha's wording verbatim and the (absent) disagreements:
  `docs/reviews/2026-11-23-fieldscale-wr83-proof-review.md`. Neither review was blind; it is not an
  independent-challenge result. Regression: `tests/integration/test_wr83_header.py`. 362 tests.

## 0.22.0 — 2026-11-23 · Deck and docs updated with the review fixes (review fix 8)

- Deck (still 10 slides): slide 2 allocation (step 17 simulated demo, 18 roadmap); slide 4
  re-rendered redline and callouts for the rolling baseline and the simulated line check; slide 5
  AI boundary (ADR-023) and test count; slide 6 rebuilt around the live model runs (7/10
  pre-registered, 10/10 post-hoc, labelled) and the BL-01 artwork change; slide 7 limits;
  slide 8 source sign-off and audit scope; slide 9 observed-reviewer-time panel (PENDING until the
  study runs); slide 10 built/simulated/roadmap and pilot plan. Every figure is read from its
  evidence file; PDF re-exported by PowerPoint.
- `docs/deck/make_assets.py` re-renders the deck's label images offline with the current renderer.
- README status, deck README sources and checks updated. App screenshots still predate the new
  symbol patterns (recapture needs the running app; on the pending list).

## 0.21.0 — 2026-11-23 · Simulated line-side check (review fix 7, ADR-025)

- Work orders (`POST /api/v1/work-orders`, engineer/QA) name SKU, pack, market, language, lot and
  effective date and pin the released revision in effect on that date; refused when only seeded
  revision C exists.
- Print job (`GET .../print-job.pdf`): the released artwork unchanged plus a strip with a QR
  revision code, because two revisions share one GS1 barcode.
- Operator scan (`POST .../scan`, PDF or PNG): both codes read from pixels; ACCEPT, or HOLD with
  reasons (superseded revision, wrong revision, stale work order, wrong lot or GTIN, no codes).
  Work orders and scans are hash-chained audit events: no table, migration or package.
- Line Check view; offline evidence `artifacts/line_check/line-check-20261123-045410/`: current
  packs accepted, the old pack held for the new work order although its GS1 barcode matches,
  accepted for its own earlier date, stale work order held. Never described as line clearance.

## 0.20.0 — 2026-11-23 · Reviewer timing study materials (review fix 6)

- `docs/timing-study/`: protocol (2 reviewers x 2 tasks, crossover; timer from change notice to
  submitted answer; 45-minute cap; nothing excluded), facilitator script, change notices for
  Task A (CE-04, no longer a prescription device) and Task B (CE-12, manufacturer address), the
  submission form, and shared materials generated from the hand-written baseline labels
  (`label_register.csv`, `product_facts.csv`). Both tasks affect 8 US labels and no EU label.
- Facilitator-only answer key generated from the frozen answer key (never from LabelTwin output).
- `scripts/timing_study.py score`: minutes, labels found/missed/flagged by mistake, corrections
  required and release decision per session; writes all four sessions to
  `artifacts/timing_study/`. Extrapolated savings stay labelled ASSUMPTION. 11 tests.

## 0.19.0 — 2026-11-23 · Independent challenge tooling (review fix 5, ADR-024)

- `data/independent_challenge/`: instructions, four commented templates (preparer, second family,
  today's labels, cases) and a generated `GLOSSARY.md` of facts, rules, elements, phrases,
  symbols, closure classes, change forms and artwork faults.
- `scripts/independent_challenge.py` (init / check / freeze / run): `check` validates structure only
  and never compiles a case; `freeze` hashes the files; `run` refuses changed files and writes a
  one-page table (who prepared, expected, found, agree, differences) to `artifacts/independent/`.
  Change cases use the frozen benchmark's own comparison code; artwork cases include the wrong
  symbol picture.
- `docs/independent-clause-review.md`: form for an outside clause review (role, scope, per-rule
  verdicts and corrections). Tooling tested on a labelled tooling-only fixture; no independent
  result exists yet (it needs the preparer).

## 0.18.0 — 2026-11-23 · Human sign-off of the rule citations (H-1, H-7)

- The project author (Pranjal Tyagi, not an independent RA) signed off all 10 active rules and the
  AI-originated proposed rule EU-MFR-NAME-ADDRESS after reading each cited clause. Review blocks
  are now `reviewer_kind: human`; rule meaning (content hashes) is unchanged, so the benchmark and
  the BL-01 evidence are unaffected. Citation checks remain the AI assistant's.
- `docs/citation-review.md` now shows each cited lettered clause in full (it used to cut excerpts
  at 700 characters, hiding most EU clauses) plus every full excerpt, folded; it includes the
  proposed rule.
- H-4 request sheet for someone with access to ISO 15223-1 / ASTM F2503:
  `docs/h4-symbol-reference-request.md`.

## 0.17.0 — 2026-11-23 · An AI proposal changes the artwork, through governance (ADR-023)

- AI Lab replays BL-01's recorded Gemini response (labelled RECORDED; refused if the file or the
  prompt differs). An RA accepts it; the draft is finished as a reviewed rule in
  `data/curated_rules/proposed/` (not active; rule review ai_provisional, H-7).
- New change type `rule_add` brings a reviewed proposed rule in through simulate → commit → draft →
  verify → sign → release. `GET /api/v1/rules/proposed`; a button per rule in the Impact view.
- BL-01: 24 EU labels gain the manufacturer name and address; the redline shows both added.
  Evidence folder `artifacts/ai_runs/bl01-demo-20261122-192133/` (`scripts/demo_bl01.py`, offline). The rules folder, seeded labels and
  frozen benchmark are untouched. 328 tests on SQLite and PostgreSQL; demo check still passes.
  Closes review fix 3.

## 0.16.0 — 2026-11-23 · First live AI run on frozen blinded cases (review fix 3)

- 10 blinded cases frozen before any call (`43fab90`); runner, prompt `aodcl-prompt-2` and protocol
  amendment 1 committed before any call (`c171902`).
- Live run `20261122-190517-c171902-live-gemini-2.5-flash-blinded_v1` (Gemini 2.5 Flash, one call per case): **7/10 correct**. Supported 1/4,
  insufficient evidence 3/3, irrelevant source 3/3, **0 unsupported proposals passed**. Two
  supported misses were a DSL shape error caught by the gate; one was a model abstention.
  Details in benchmark.md §12. Cases are Claude-written (H-6), not independent.
- POST-HOC rerun (`aodcl-prompt-3`: DSL examples and a scope note, amendment 2), all 10 cases:
  10/10, 0 unsupported proposals. BL-01 now proposes the EU manufacturer name and address (new on
  24 EU variants). Reported beside the pre-registered 7/10 (benchmark.md §12.1), never instead.

## 0.15.0 — 2026-11-22 · Wrong symbol picture under the right caption is caught (ADR-022)

- Every symbol used to be drawn with the same placeholder mark, so only its caption could be checked.
  Each symbol now has its own schematic pattern (a 4 x 4 grid of filled cells derived from the
  symbol key; shapes only, no text; still a placeholder, not ISO/ASTM artwork). `render-0.2.0`.
- The verifier reads every symbol box from the rendered pixels and blocks a picture that differs
  from the expected symbol (`SYMBOL_IMAGE_MISMATCH`, naming what it looks like). `verify-0.2.0`.
- New judge-mode fault `WRONG_SYMBOL_IMAGE` (another symbol's picture, caption untouched). It is not
  added to the frozen T1 generator.
- Held-out rerun (scratchpad, POST-HOC check, not committed): every metric unchanged; in 51 of 246
  T1 rows the new check adds a second blocking finding where a caption fault also erased the
  symbol box. The frozen run stays reproducible from its frozen commit ccbe61b, not from this code.
- Labels stored with the old mark now fail re-verification; re-draft them. 316 tests pass on SQLite and PostgreSQL (6 new).

## 0.14.0 — 2026-11-22 · Released labels are the next change's starting point (ADR-021)

- Fixes a judge's finding: after all eight labels of a change were released, submitting the same
  change again reported all eight as affected. A change now starts from the state in effect on its
  date: the seeded files plus earlier committed changes (re-applied in memory; files and stored
  snapshots never change) and each variant's latest released revision.
- Simulate, commit, draft, verify, gate, ECO close, redline, trace and evidence all use that
  starting point; the redline compares against the label actually in effect. The simulate reply
  adds `starting_point`, per-variant `base_revision` and `outstanding` (variants still awaiting an
  open change). Drafted elements record their facts so where-used (B2) keeps its links.
- Commit refuses `CHANGE_IN_FLIGHT` (one open change per product) and
  `EFFECTIVE_BEFORE_PRIOR_CHANGE`; a dry-run replay of an earlier date still works.
- The frozen benchmark path is unchanged: a held-out rerun matches the committed
  `…-POSTHOC-extras2` run file for file. 310 tests on SQLite and PostgreSQL (6 new, 1 from a split; two existing tests adjusted
  because they committed a second change while the first was open).

## 0.13.0 — 2026-11-22 · Benchmark API and dashboard (ADR-020)

- `GET /api/v1/benchmarks` and `GET /api/v1/benchmarks/{run_id}`: read-only views of the committed
  run folders, each labelled by kind (pre-registered, rerun, POST-HOC, dev self-test), with the
  manifest re-checked on every request.
- Benchmark Dashboard view (FR-75, P1): raw x/n, F vs B2 vs B3, ablations, Wilson and clustered
  intervals, governance and determinism results.
- ADR-020 records the rest: no rule-approval or product-import API (rules and data stay
  version-controlled files), OCR/symbol matching dropped (cut list), and the remaining P1 items as
  roadmap. Deck slide 10 updated. 303 tests (6 new).

## 0.12.1 — 2026-11-22 · Corrected cluster intervals; deck slides 3 and 7

- Cluster-aware intervals are now the wider of the cluster bootstrap and Wilson with each cluster
  as one unit: the bootstrap alone gave one rare miss (191/192) a narrower interval than a perfect
  score. Rerun `20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2` (only `cluster_ci.json`
  differs); benchmark.md §11 corrected with the superseded figures kept.
- Deck: slide 3 adds the post-hoc B3 check; slide 7 adds B3 bars (labelled post-hoc) and clustered
  95% intervals next to the pre-registered results.

## 0.12.0 — 2026-11-22 · Benchmark extras (POST-HOC)

- Baseline B3 "rules on present fields" scored in T2 beside F and B2
  (`predictions_rules_present.csv`); a contract test proves it never compiles or runs closure.
- `cluster_ci.json` in every run: seeded cluster bootstrap (T1 by base label, T2 by event), effective
  n instead of an interval below 5 clusters, Wilson over clusters for all-or-none results.
- `representative_failures/` and `screenshots/` folders in every run (benchmark.md §7).
- Held-out run `20261122-786d1ea-20261122-heldout-POSTHOC-extras`: earlier outputs byte-identical;
  results in benchmark.md §11. Not pre-registered; the Phase 7 headline is unchanged.

## 0.11.0 — 2026-11-22 · Security hardening (ADR-019)

- Required `Idempotency-Key` header on `POST /approvals/{rev}/decision`, `POST /labels/{rev}/release`
  and `POST /changes/{id}/commit` (PROJECT.md §6.1): a retry replays the stored result
  (`Idempotent-Replayed: true`) and never signs, releases or commits twice; a reused key with a
  different request gets 422; failed actions store no key. New table `idempotency_keys`
  (migration 0008), cleared by a demo reset.
- Failed-password limiter shared by sign-in and signing password re-entry: 5 failures per user in
  15 minutes → 429 `TOO_MANY_ATTEMPTS` with `Retry-After` (configurable; in memory per process).
- Not built: general rate limits on mutations (no hosting, ADR-010).
- Web client, `dev.py demo-check` and the API perf probe send idempotency keys. 287 tests
  (11 new in `tests/integration/test_hardening.py`), also green on PostgreSQL 16.

## 0.10.1 — 2026-11-22 · Redline legend fix

- Redline overlay (FR-32): the legend ("added", "changed") and the "removed: …" list are drawn in a
  band above the artwork and wrap when long; they no longer cover the label's first line. Change
  boxes move down with the artwork. Regression tests in `tests/unit/test_redline.py`.
- Deck slide 4 uses the re-rendered redline of `rev-59dd0f48bf`; PPTX rebuilt and PDF re-exported.
- No benchmark result changes (redline images are not stored or scored).

## 0.10.0 — 2026-11-22 · Phase 9: Round 2 deck (built; submission steps open)

- `docs/deck/LabelTwin_Round2.pptx` (10 slides, editable) and a PowerPoint-exported PDF, generated
  by `docs/deck/build_deck.py` from the logged run files (no retyped numbers).
- Real screens of a fresh end-to-end flow and the judge sandbox; economics as a labelled scenario
  with every input shown; RESEARCH DEMO ONLY banner on the AI slide; one miss (D-003) on the
  benchmark slide; safety notice and data labels on every slide.
- Dev-only dependency `python-pptx` (user-approved).
- Open: team names, video link, portal filename/slide-count check, upload by the team leader.

## 0.9.0 — 2026-11-22 · Phase 8: hardening (done except the demo video)

- No hosted deployment (user decision, ADR-010 accepted): local run + recorded video.
- PostgreSQL path tested: `dev.py test-pg` runs migrations and all 272 tests on PostgreSQL 16 from
  the dev-only pip package `pgserver` (user-approved); no application change was needed.
- `dev.py demo-check`: offline rehearsal on throwaway databases, 2 clean storyboard runs (identical
  artifact hash) + 1 deliberate failure (draft phrases block release).
- Measured: peak memory 218 MB (target < 400), 1,000-variant full recompute 1.77 s (target < 30,
  informational).
- UX: revision pickers grouped by change (finished revisions hidden), audit steps numbered with the
  global ledger number explained, signature confirmation stays visible.
- `run_evaluation.py --tag` for deliberate reruns of the same commit.

## 0.8.0 — 2026-11-22 · Phase 7: freeze + measured held-out run (verified; G3 passed)

- Pre-registration `data/oracle_manifests/PREREGISTRATION_phase7.json` (hashed, contract test) and
  freeze commit ccbe61b before any held-out item was scored; pre-declared T2 ablations and T4
  governance suites recorded inside the run.
- Held-out run `20261122-ccbe61b-20261122-heldout` from the clean commit, reproduced byte-for-byte (`-rerun2`).
- Results (benchmark.md §10): T2 0 disagreements with the frozen key over 20 events; newly unmet
  F 4/4 vs where-used 0/4 (one event); impacted variants F 262/262 vs 226/262; T1 verifier 191/192
  faults blocked, 0/54 false alarms; artwork diff misses 30/30 stale artworks and flags 30/54
  correct labels; T4 58/58.
- Discrepancy D-003: the verifier downgraded a removed LOT_NUMBER to "misplaced" because the lot
  code also appears in the barcode text. Fixed after the run by user decision (verify-0.1.1,
  commit 88b8692); POST-HOC run `20261122-88b8692-20261122-heldout-POSTHOC`: 192/192, exactly one prediction changed. The
  pre-registered 191/192 remains the measured result.

## 0.7.0 — 2026-11-22 · Phase 6: AODCL, RESEARCH DEMO ONLY (verified offline)

- Curated, hashed corpus (`data/ai_corpus/`) read from the saved MDR Annex I 23.2 snapshot, plus
  one synthetic prompt-injection probe document; BM25 retrieval with exact offsets.
- Strict `CandidateObligation` schema (a model can never emit an approval); gated pipeline:
  schema, abstention, evidence (exact quote, eligible source, current hash), typed DSL, scope,
  known facts, counterexample lab with metamorphic market moves; diff against today's rules.
- 13 tasks: 3 demo (23.2(q), 23.2(i), and a deliberately broad candidate caught by the lab) and
  10 probes. Responses are HAND-WRITTEN FIXTURES, labelled everywhere; no model was called.
- API `/ai/*` (RA review never activates; acceptance stores an incomplete draft text), table
  `ai_candidates` (migration 0007), Gemini adapter built but off and never run, AI Obligation Lab
  view. ADR-018 (Proposed). 269 tests.

## 0.6.0 — 2026-11-22 · Phase 5: evaluation harness + second scenario (verified; G2 passed on dev)

- Demo B answer key (US-UDI-LABEL 1.0 -> 1.1, justification drift, artwork unchanged) written by
  hand and frozen in commit c6c4eb6 before any code ran on it.
- T1 defects (`evaluation/t1_defects.py`): 3 label contexts, 328 artifacts (72 clean), 256 seeded
  faults over 14 classes; new mutations HRI_MISMATCH, REPLACE_TEXT, DAMAGE_BARCODE; per-label
  seeded sampling; B1 artwork diff (text layer + pixels vs last approved artwork); ablation
  without barcode decoding.
- T2 change impact (`evaluation/t2_impact.py`): LabelTwin vs where-used against the frozen key;
  primary metric = newly unmet pairs; variant- and existing-element-level comparison where B2 can
  compete.
- Run writer (`evaluation/run.py`, `scripts/run_evaluation.py`, `dev.py eval`): never overwrites,
  stable manifest hashes, Wilson 95% CIs, 3/n bound at zero events, full error analysis; refuses
  the held-out split (reserved for Phase 7).
- Discrepancy log `data/oracle_manifests/discrepancies.yaml`: D-001 (resolved: the user kept the
  generous B2, which follows recorded rule links), D-002 (resolved: Demo B key miscounted US variants as 16; correct is 8).
- Dev self-test run `20261122-c6c4eb6+dirty.045040-20261122-dev`: harness numbers only, not a result (see benchmark.md §8). 244 tests.

## 0.5.0 — 2026-11-22 · Phase 4: governance, evidence, P0 UI (verified; G1 passed)

- Demo phrases approved **provisionally** by Claude (user-confirmed, backlog H-3), each checked
  against the saved official excerpt; `reviewer_kind: ai_provisional`; DE/FR not linguist-validated.
- Auth: argon2id hashes (new dependency `argon2-cffi`, user-approved), HMAC-signed httpOnly cookie
  with a server-side session row, CSRF header guard on every mutation, five roles,
  `dev.py users` (no public registration).
- Governance core (`governance/`): change + revision state machines, pure release gate with one
  reason code per condition, hash-chained ledger + verifier. Signatures need password re-entry and
  bind artifact, rules, facts, phrases and the validation run ("Part 11-style demonstration
  control", never "compliant").
- Commit step with ECO records; verification blocks if inputs changed since drafting; release
  supersedes the previous release and closes the change/ECO when all affected variants are released.
- Evidence (`evidence/`): deterministic zip with SHA-256 manifest and offline verifier;
  "Why am I here?" trace with completeness check.
- Judge sandbox: 8 bounded faults on a sandbox copy that can never be signed or released.
- Operator demo reset (`POST /demo/seed`); the audit ledger is append-only and records the reset.
- Migration 0006 (auth_sessions, approvals, eco_records, audit_events, artifact_manifests,
  sandbox flag, optimistic-lock row versions, phrase review kind; status data migration).
- Web: sign-in box, commit step in Impact, judge panel in Validation, Review & Evidence view.
- Fixed: `seed --reset` failed once changes/drafts existed (pre-existing); sign form carried one
  signer's reason into the next signature (found in the manual walk).
- Latency (n=5): happy path p50 2.5 s, evidence pack p50 0.29 s. 233 tests.

## 0.4.0 — 2026-11-21 · Phase 3: authoring + verification (verified)

- Authoring (`authoring/`): slots from compiled obligations, facts and the phrase library (phrase
  status carried through); template layout that steps the font down but never below the template
  minimum (blocks instead); ReportLab PDF in invariant mode + 300 dpi PNG preview (byte-identical
  across runs); GS1 DataMatrix with GTIN, expiry (17) and lot (10); language-neutral symbol
  captions; element redline against the baseline label + PNG overlay.
- Verifier (`verification/verify.py`): reads the rendered PDF text layer by position and decodes the
  barcode from pixels; checks missing/altered/misplaced text, unapproved phrases, overflow, GS1
  content type, DI, production identifier, HRI vs barcode, artifact hash. Verdict wording is
  "selected checks passed", never "compliant".
- Fault injector (`evaluation/mutations.py`): post-render REMOVE_ELEMENT, CORRUPT_GTIN, WRONG_DI,
  DROP_PI, PLAIN_DATAMATRIX; input UNKNOWN_FACT, CONFLICT_FACT. All detected by content checks.
- Content-addressed artifact store with integrity check on read; migration 0005 (rendered label
  columns, validation_runs, validation_findings); Alembic env now safe on populated SQLite DBs.
- API: draft for a change or one variant, list, detail, artwork (pdf/png), redline (+ png),
  verify, findings. Web: Label Studio and Validation views; Impact Workspace drafts labels.
- Fonts: Bitstream Vera from ReportLab (ADR-016, Proposed). Dev dependency added: `types-reportlab`
  (installed without prior approval; the user chose to keep it, 22 Nov).
- Latency probe: render p95 66 ms, verify p95 87 ms. 174 tests.

## 0.3.0 — 2026-11-21 · Phase 2: compiler + change impact (verified)

- **Answer key first:** 22 change events (1 demo, 1 dev, 20 held-out) written by hand and frozen
  (sha256:d934f9a5…) in commit 3d98ba4, when the compiler package held only an empty stub.
- Compiler (`compiler/compile.py`): facts × ACTIVE rules → obligations with explicit
  (rule, citation) justifications; compatible rules merge, incompatible ones become CONFLICT; source
  conflicts block every variant of a SKU; UNKNOWN / JUDGMENT_REQUIRED carried as unresolved. Takes
  no label input (I-1).
- Closure (`compiler/closure.py`): UNMET, ORPHAN_REVIEW, VALUE_DRIFT, JUSTIFICATION_DRIFT plus
  unresolved classes. Simulator (`compiler/simulate.py`): full recompute of all 32 variants;
  created/retired/changed, new vs pre-existing vs resolved issues; deterministic impact hash.
- Change specs: facts, pack GTIN, source observations, rule version (re-validated, never mutating).
- Where-used baseline B2 (`evaluation/baselines.py`) and answer-key comparator (`evaluation/oracle.py`).
- DB migration 0004 (change_requests, obligation_runs, obligations, obligation_justifications,
  impact_items); `POST /api/v1/changes/simulate`, `GET /api/v1/changes/{id}/impact`; refuses to
  run if the DB drifted from the data files (409).
- Web: Impact Workspace (Demo A preset + custom fact change; LabelTwin vs where-used side by side).
- Results so far: CE-01 and CE-02 match the answer key with 0 disagreements; held-out events not yet
  scored. Latency probe: compile p95 0.81 ms, full simulation p95 89 ms. 149 tests.

## 0.2.1 — 2026-11-21 · Gate G0 closed provisionally (ADR-015, Option B)

- Official text snapshotted with hashes: 21 CFR 801.1/.20/.30/.40/.109 (eCFR API, dated
  2026-11-19), MDR Art. 20, Art. 27(1)-(4), Annex I 23.2 (EU Publications Office), FDA MR
  guidance Oct 2023 excerpts (official PDF; fda.gov blocks scripts). `scripts/fetch_sources.py`.
- All 10 citations checked by Claude and approved **provisionally** (`reviewer_kind:
  ai_provisional`); rules are ACTIVE_FOR_DEMO. Human sign-off = `docs/humanisation-backlog.md` H-1.
- Rule fixes from the check: US-UDI-LABEL and EU-UDI-CARRIER now require the production identifier
  (21 CFR 801.40(b); MDR Art. 27(1)(a)); US UDI exemption lists 801.30, 801.45, 801.128(f)(2),
  801.55; MR Conditional phrase points to the "MRI Safety Information" section; stricter-than-law
  obligations (manufacturer vs packer/distributor; DO_NOT_REUSE symbol) labelled as policy.
- Schema: `evidence_ref`, `verification_notes`, `reviewer_kind`; an AI approval can never be stored
  as human. Loader: evidence pointers must resolve; **duplicate YAML keys are rejected** (an
  appended `review:` block could otherwise fake an approval). Migration 0003. 120 tests.
- Coverage gaps found (requirement.md M-11), e.g. MDR 23.2(d) EU authorised representative.

## 0.2.0 — 2026-11-21 · Phase 1: data, rules, seed (code verified; G0 citation review pending)

Built
- Domain: enums, canonical hashing, shared value representation (`domain/values.py`), catalog
  schemas with multi-source fact observations and CONFLICT detection (ADR-009), label templates
  (M-3), hand-authored baseline labels (ADR-012).
- Rules: typed DSL with Kleene logic; rule schema with lifecycle, contrastive fixtures, rule-backed
  exemptions that route to RA judgment (FR-14/M-5); strict cross-file loader; trace function.
- Data: synthetic CVC-7020 (4 SKUs, 8 GS1-example-prefix GTINs, PLM/ERP observations), public
  openFDA GUDID sample (8 records, hash-verified), draft EN/DE/FR phrases, 6 symbol references,
  source register, 2 templates, 10 starter rules (5 US, 5 EU) with 27 fixtures, baseline revision C
  with a documented pre-existing gap and an orphan candidate.
- DB: migration 0002 (16 tables); transactional seed with `--reset`; read-only API: products,
  product detail, snapshots (with provenance and observations), rules (filters), sources; typed errors.
- Tools: `dev.py seed|trace|checklist`, `scripts/citation_checklist.py` -> `docs/citation-review.md`.
- Tests: 113 (DSL incl. a Hypothesis property, rule schema + exemptions, catalog + conflicts,
  dataset contracts, adversarial rule input, seed/API, G0 trace, migration hygiene, boundaries).

Known limits
- **No rule is ACTIVE_FOR_DEMO**: citations await human verification (G0). All phrases are drafts.
- Regulation texts are not snapshotted locally. PostgreSQL path still unexercised.
- Encoded coverage is 10 rules; e.g. EU manufacturer name/address, use-by date and the US symbol
  glossary are not encoded, so "required" always means "required by our listed rules".

## 0.1.0 — 2026-11-21 · Phase 0: foundation + GS1 spike (verified)

Built
- Repository: git (`main`, LF line endings), `pyproject.toml` + `uv.lock`, `.env.example`,
  `scripts/dev.py` task runner (setup, migrate, api, web, test, lint, check, gs1-sample).
- API: FastAPI `GET /health` (DB status, schema revision, AI-off flag, safety notice); settings;
  SQLAlchemy base with naming convention; SQLite FK enforcement; Alembic with empty baseline `0001`.
- Core packages under `packages/labeltwin/` (ADR-008) with planned modules stubbed.
- GS1: our own AI parser/validator (`domain/gs1.py`), Zint square GS1 DataMatrix encoder
  (`authoring/barcode.py`), zxing-cpp decoder that checks real GS1 content (`verification/barcode.py`).
- Web: Vite + React + TypeScript strict + Tailwind shell: safety banner, live API status, four P0
  views marked PLANNED.
- Tests (33): health, settings, migrations up/down, GS1 parsing, GS1 round trip (incl. square
  symbol, FNC1 separator, bad check digit rejected/detected, plain-DataMatrix trap, determinism),
  core import boundaries, safety-notice consistency across spec/API/UI.

Decisions
- ADR-004 accepted by test: Zint encoder + zxing-cpp decoder (see architecture.md §7).
- ADR-008/009/011/012/013/014 accepted by the user.

Known limits
- No product features yet. PostgreSQL path not exercised. Phone-scanner check of the sample
  barcode is optional and not yet done.
