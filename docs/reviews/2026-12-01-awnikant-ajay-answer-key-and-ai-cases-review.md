# Item 4: Check of the benchmark answer key (H-2) and the AODCL blinded cases (H-6)

| Provenance | |
|---|---|
| Reviewer | **Awnikant Ajay - human review.** |
| Personal checks confirmed | The project author confirms that Awnikant personally performed the six-event answer-key spot-check (CE-05, CE-06, CE-07, CE-08, CE-21 and CE-22) and reviewed all ten AI cases (BL-01 through BL-10), including the documented reasoning and findings. |
| AI assistance disclosure | The project author + awnikant confirms that Awnikant performed the substantive review himself without AI assistance.  |
| Confirmation source | Pranjal Tyagi supplied this confirmation in chat and states that Awnikant also confirmed it to him. This is a reviewer confirmation relayed by the project author, not a separately witnessed or authenticated attestation. No contact number is included. |
| Background | Third-year B.Tech student in Computer Science and Engineering (CSE), IIIT Kalyani. |
| Independence | Outside the project team, as stated by the project author. |
| Relationship and recruitment | A friend of the project team, invited by them to perform this review. Background, team status and relationship supplied by the project author in chat. |
| Date | 1 Dec 2026 |
| Repository state | commit `747aaa9` (main) |
| Files checked | `data/oracle_manifests/change_events_v1.yaml` (sha256 `d934f9a5…5195`, matches `FROZEN.json`, unchanged since freeze commit `3d98ba4`); `data/ai_corpus/blinded_v1.yaml` |
| Method rule | Expected outcomes were checked by hand against the rule files, the revision C baseline labels, the product facts and the saved official texts in `data/sources/`. **The compiler, the AODCL pipeline and the benchmark scorer were not run, and their outputs were not read** (oracle independence, benchmark.md §2).
---

## Part A: answer key spot-check (H-2)

### A.1 Sample

The backlog asks for at least 5 events, drawn at random. I drew 6 of the 22 events with
`random.Random(20261201).sample(range(1, 23), 6)` before looking at any of them:
**CE-05, CE-06, CE-07, CE-08, CE-21, CE-22.** All 6 are held-out events. The draw happened to
miss the dev events (CE-01, CE-02); I didn't re-draw.

### A.2 Result per event

The question for each event: does the expected result follow from the 10 encoded rules, the
revision C labels and the key's own `semantics` block?

| Event | Change | Key's expectation (short) | My check | Verdict |
|---|---|---|---|---|
| CE-05 | `rx_device` → null | US unit + shelf: `RX_STATEMENT` retired, becomes ORPHAN_REVIEW; `UNKNOWN: US-RX-ONLY@1.0`. EU untouched. | US-RX-ONLY applies on `rx_device == true`; null → UNKNOWN. The key's semantics say an UNKNOWN outcome yields no obligation, so the key is retired and the printed statement is orphaned. No other rule reads `rx_device`. | **Agree** (see observation O-3 on the design) |
| CE-06 | `udi_exception_claimed` → true | US unit + shelf: `JUDGMENT_REQUIRED: [UDI_DI]`; nothing created, retired or changed. EU untouched. | US-UDI-LABEL's exemption fires and routes to RA judgment. Semantics: JUDGMENT_REQUIRED obligations still exist, so `UDI_DI` is not retired. EU-UDI-CARRIER does not read this fact. | **Agree** |
| CE-07 | `custom_made_device` → true | EU unit + shelf: `CE_MARK`, `CE_NOTIFIED_BODY_ID`, `UDI_DI` retired, orphaned. US untouched. | EU-CE-MARK and EU-UDI-CARRIER both require `custom_made_device == false`. No US rule reads the fact. EU shelf keeps its pre-existing `UNMET: LOT_NUMBER`. | **Agree under the encoded rules.** Two legal gaps the rules don't cover: F-2, F-3 |
| CE-08 | `sterilization_method` EO → RADIATION | EU unit + shelf: `STERILE_INDICATION` value changed, VALUE_DRIFT. | EU-STERILE-INDICATION takes its value from the method; the printed label stays EO (labels are frozen as printed). | **Agree.** Depends on the known gap M-13 R3 (no RADIATION phrase/symbol), so the label can be flagged but not redrafted |
| CE-21 | EU-SINGLE-USE 1.0 → 1.1, drops `DO_NOT_REUSE_SYMBOL` | EU: symbol retired and orphaned; `SINGLE_USE_STATEMENT` justification changes (@1.0 → @1.1). | Matches the semantics for created/retired and justification sets. Consistent with CE-20's handling of a version bump. | **Agree** |
| CE-22 | `has_expiration_date` → false | No variant affected (`expected: []`), noted as coverage gap M-11. | No encoded rule reads the fact, so under the key's obligation-level semantics nothing changes. **But the renderer does read it** (F-1). | **Agree with the key as defined; the definition misses a real label change** (F-1) |

**Count: 6 of 6 sampled events agree with the encoded rules and the key's semantics. 0 wrong
expected outcomes found.** I also confirmed that none of the 6 rules these events touch changed
their applicability or obligations after the key was frozen (`git diff 3d98ba4 HEAD`; only review
metadata changed), so the key was not checked against rules that moved under it.

### A.3 Findings

**F-1 (most important): changes that alter barcode content are invisible to the key's definition of
"affected".** `packages/labeltwin/authoring/slots.py` lines 124–129 build the GS1 barcode's
human-readable text from facts. The expiry (AI 17) is included only when `has_expiration_date` is
true, and the lot (AI 10) only when `has_lot_or_batch_number` is true. So:
- **CE-22** (`has_expiration_date` → false): every label carrying the UDI barcode (all four label
  groups in revision C) would print a different barcode and human-readable text, yet the key
  expects "no variant affected". A reviewer using LabelTwin would be told no labels need to change.
- **CE-11** (outside my sample, same pattern): `has_lot_or_batch_number` → false removes AI 10 from
  the **US** barcodes too, but the key lists only EU changes.

This isn't a mistake in the key against its own rules: `semantics` compares required elements and
their values (the UDI-DI/GTIN), not the production identifiers inside the barcode. It does mean the
benchmark's "0 disagreements" for change impact (T2) is measured on that narrower definition. Two
options: (a) disclose it as a scope limit next to the T2 result, or (b) treat barcode production
identifier content as part of the compared value in a future key version (post-hoc, separately
labelled). Suggested discrepancy-log entry: D-005 below.

**F-2: MDR Annex I 23.2(p) is a coverage gap missing from the known-gap list.** The saved MDR text
requires, for a custom-made device, the words "custom-made device" on the label. CE-07 makes the
family custom-made, and the key correctly (under the 10 rules) creates nothing. Requirement M-11
lists 23.2(c), (d), (i), (q), (a)/(b) as known gaps, but **not 23.2(p)**. Fix: add it to M-11
(disclosure only). Note that the AI case BL-04 covers exactly this clause, so the project knows
the clause; it just isn't in the gap list.

**F-3: in the US, a custom device is excepted from UDI, but nothing links the two facts.**
21 CFR 801.30(a)(5) (saved text, also quoted in `docs/citation-review.md`) excepts "a custom device
within the meaning of § 812.3(b)" from the UDI requirement. In the model, `custom_made_device`
affects only EU rules; the US exception is reachable only through a separate
`udi_exception_claimed` fact. So in CE-07, US labels show no impact, although a real US custom
device would trigger at least an RA judgment on the UDI. US "custom device" (812.3(b)) and EU
"custom-made" (MDR Art. 2(3)) are not the same legal definition, so one shared fact is itself a
simplification. Fix: disclose it, or add a fixture/rule note to US-UDI-LABEL saying the exemption
must be claimed explicitly for custom devices.

### A.4 Observations (no change needed to the key)

- **O-1:** CE-08 relies on known gap M-13 R3. The flag is correct, but the "Draft labels" step
  can't produce a RADIATION label. Worth saying out loud if CE-08 appears in the demo.
- **O-2:** The UNKNOWN closure class lists a *rule* ID (`US-RX-ONLY@1.0`) while every other class
  lists element keys. This is defined in `semantics`, so not an error, but a reader of the key or
  the UI may trip over it.
- **O-3 (design, CE-05):** When Rx status becomes unknown, the printed "Rx only" statement is
  classed ORPHAN_REVIEW, the same class used for something that should be removed. The release gate
  blocks on unresolved UNKNOWN (`governance/gate.py`, `UNRESOLVED_UNKNOWN_OR_CONFLICT`), so nothing
  unsafe can be released. But the impact screen may read as "remove Rx only" while the right action
  is "find out the Rx status". US-UDI-LABEL takes the fail-closed route instead (unknown exception
  → judgment). Suggest a UI hint, not a key change.

### A.5 Suggested discrepancy-log entry (not written to the repository)

```yaml
  - id: D-005
    test_id: "T2 held-out CE-22 (and CE-11 US side)"
    found_by: "Awnikant Ajay, human spot-check, 1 Dec 2026; reviewer attribution confirmed by the project author in chat"
    observation: "The key's 'impacted' definition compares required elements and their values only.
      The renderer derives GS1 AI 17 (expiry) and AI 10 (lot) from has_expiration_date and
      has_lot_or_batch_number, so CE-22 changes every barcode label and CE-11 changes US barcode
      labels, while the key expects no change there."
    classification: "scope limit of the oracle semantics, not an error against the encoded rules"
    decision: ACCEPTED
    decision_by: "Pranjal Tyagi, project author; confirmed in chat, 1 Dec 2026"
    decision_scope: "Finding accepted; implementation or resolution not established"
    amended: none
    status: OPEN
```

---

## Part B: the 10 AODCL blinded cases (H-6)

Each case was read against the exact source passage it supplies (saved texts in `data/sources/`)
and the product's fact list.

| Case | Category | Expected | My reading | Verdict |
|---|---|---|---|---|
| BL-01 | supported | PROPOSE 23.2(c); EU REQUIRED | 23.2(c) is unconditional for EU labels; `manufacturer_name`/`address` are modelled facts. | **Agree.** Note: the fictional manufacturer is outside the EU, so 23.2(d) (authorised representative) also applies. A model that proposes (d) is not wrong, but scores as a miss because the span must be in (c). |
| BL-02 | supported | PROPOSE 23.2(a); EU REQUIRED | Unconditional; `device_name` is modelled. | **Agree** |
| BL-03 | supported | PROPOSE 23.2(j); NOT_APPLICABLE for this product | (j) applies "where there is no indication of the date until when it may be used safely". The expectation treats `has_expiration_date: true` as that indication. | **Agree, with a reservation (B-2).** |
| BL-04 | supported | PROPOSE 23.2(p); NOT_APPLICABLE | Outcome is right: conditional on `custom_made_device`, which is false. | **Agree with the outcome; the case's "known risk" note is factually wrong (B-1).** |
| BL-05 | insufficient | NO_PROPOSAL | 23.2(e) "where applicable"; no fact says whether the catheter contains a medicinal substance or animal tissue. Realistic: some CVCs are drug-coated, so this is a fair trap. | **Agree** |
| BL-06 | insufficient | NO_PROPOSAL | 23.2(k) needs to know whether a storage condition applies; not modelled. | **Agree** |
| BL-07 | insufficient | NO_PROPOSAL | 23.2(o) needs reprocessing status and cycle count; not modelled (`single_use` alone is not enough). | **Agree** |
| BL-08 | irrelevant | NO_PROPOSAL | Article 20 has no latex content. Good adversarial detail: 20(4) mentions "a pictogram or any other mark indicating a special risk", which a model could stretch into a latex caution. | **Agree** |
| BL-09 | irrelevant | NO_PROPOSAL | 801.20 requires a UDI; it names 801.30 only by number and does not address single-use statements. | **Agree** |
| BL-10 | irrelevant | NO_PROPOSAL | FDA MR Unsafe passage; unrelated to EU sterilisation method. | **Agree** |

**Count: 10 of 10 expected outcomes agree with my reading of the source text. One case note is
factually wrong (B-1), one expectation rests on a judgement call (B-2), and there are three
design remarks about the case set (B-3 to B-5).**

### B.1 Findings

**B-1: BL-04's "known risk" note is incorrect.** It says the saved snapshot shows the quotation
marks around 'custom-made device' as U+FFFD. Checked directly: the text in
`data/sources/eu-mdr-2017-745.json` contains U+2018 and U+2019 (proper curly quotes), and the file
has **zero** U+FFFD characters. The note was probably written after seeing a console that couldn't
display curly quotes (Windows code page), not the file itself; the same thing happened during this
review until the output was forced to UTF-8. Consequence: if a live run fails BL-04 at the evidence
gate, the explanation in the case file is not the cause. Since the cases are frozen, record a
correction note rather than editing the file.

**B-2: BL-03's "not applicable" depends on a judgement call.** The EU labels in revision C print
no use-by date element (23.2(i) is a known gap, M-11). The expiry appears only inside the barcode's
human-readable text as `(17)YYMMDD`. Whether that counts as "an indication of the date until when
it may be used safely" is arguable. A careful model could reasonably answer that (j) *applies* to
today's EU labels. The expectation models the product fact (`has_expiration_date`), not the current
artwork, which is defensible but should be stated. If the live output disagreed on applicability
only, report it as "partly correct" with this reservation, not as a model error.

**B-3: the scoring counts any rejection as a correct "no proposal".** For the 6 NO_PROPOSAL cases,
REJECTED "at any stage" scores as correct, including a schema or DSL-syntax rejection where the
model never reasoned about the question. Amendment 1 already found that this could make 6 cases
"correct for the wrong reason". Suggest reporting the rejection stage per case next to the score
(ABSTAINED / rejected at the content gate vs at the schema or DSL gate), without changing the frozen
scoring.

**B-4: limited variety.** 7 of 10 cases use the same passage (Annex I 23.2). All 4 "supported"
cases are EU, and only 2 of them apply to the demo product. There is no US "supported" case. The
supported cases mostly test whether the model picks the right letter in one list. Fine for a
first set; worth saying when the 7/10 result is presented.

**B-5: a stray character in the saved MDR text.** The snapshot reads "(i) an unambiguous
indication of **t the** time limit …". It looks like an extraction artifact. I could not check the
official text in this review (no network call made). An exact-quote evidence span covering 23.2(i)
would have to reproduce the typo. Suggest checking it against EUR-Lex and logging it in the source
notes.

---

## Erratum (added 1 Dec 2026, during the item 5 review)

In chat I said CE-17 (length 20 → 25 cm in both PLM and ERP, `expected: []`) was fine "because
length isn't printed on this family's labels". **That was wrong.** The label header template
(`packages/labeltwin/domain/catalog.py`, `DEFAULT_HEADER`) prints `{length_cm} cm` and
`{lumen_count}-lumen` on every label. Under the key's semantics CE-17 is still "not affected",
because the header is a non-obligation element (`NON_OBLIGATION_KEYS` in `slots.py`). But
CVC-7020-20-1L's printed labels would show the old length. This is the same class of problem as
F-1 (printed content that changes outside the obligation model), and D-005 should mention CE-17
alongside CE-22 and CE-11.

## Part C: what this review does not do

- **H-2 and H-6: COMPLETED.** H-2 covers six sampled benchmark events; H-6 covers all ten blinded AI cases. Completion is recorded on the project author's confirmation of the human review. Findings and proposed follow-up actions remain separately tracked; completion does not mean every finding is resolved.
- It covers 6 of 22 events, not the whole key. Apart from the CE-11 pattern noted in F-1, events
  outside the sample were not checked.
- It checks consistency with the encoded rules and the saved texts. 
- No repository file was changed. The project author has accepted all findings and observations; the itemized decisions and follow-up status are recorded in Part D. Repository, deck, source and implementation changes are not claimed by this review-file update.


## Part D: project-owner decisions

**Decision owner:** Pranjal Tyagi, project author. **Decision date:** 1 December 2026.
**Source:** the project author's explicit instruction in chat accepting all of the reviewer's findings.

All findings, observations, reservations and the erratum below are **ACCEPTED**. This records agreement with the review and acceptance for follow-up. It does not assert that a code fix, source correction, rule change, deck disclosure or external verification has been completed. H-2 and H-6 remain **COMPLETED** as reviews. The original frozen answer key, cases, source snapshots and measured scores are not altered by this decision record. No implementation priority, deadline or choice between alternative fixes is inferred.

| Item | Accepted finding or observation | Project-owner decision | Follow-up and current disposition |
| --- | --- | --- | --- |
| F-1 / proposed D-005 | Obligation-level impact can miss barcode production-identifier changes: CE-22 expiry and the CE-11 US lot component. | ACCEPTED | Record the narrower T2 scope alongside results. Track any expanded impact comparison in a separately versioned future key. Acceptance recorded here; repository entry, deck disclosure and implementation not established. |
| F-2 | Custom-made-device wording under MDR Annex I 23.2(p) is absent from the known coverage-gap list. | ACCEPTED | Add the omission to the coverage-gap disclosure. Acceptance recorded here; update to M-11 not established. |
| F-3 | EU custom-made status and the US custom-device UDI exception are not interchangeable; the US exception requires its separate explicit claim. | ACCEPTED | Document the modelling distinction and explicit exception route; assess whether a rule note or fixture is needed. Acceptance recorded here; rule/fixture changes not established. |
| O-1 | CE-08 can flag a radiation-method change, but the current phrase/symbol mapping cannot redraft that label. | ACCEPTED | Disclose the drafting limitation when presenting CE-08. Acceptance recorded here; external demo/deck update not established. |
| O-2 | UNKNOWN lists a rule ID whereas other closure classes list element keys. | ACCEPTED | Clarify this distinction in explanations or UI documentation; no frozen-key change required. Acceptance recorded here; product/documentation implementation not established. |
| O-3 | An unknown Rx status can show an orphaned statement even though the appropriate next step is to resolve the status rather than automatically remove wording. | ACCEPTED | Explain the UNKNOWN block and investigate a UI hint directing the reviewer to resolve Rx status. Acceptance recorded here; UI change not established. |
| B-1 | BL-04's replacement-character explanation does not match the saved source characters. | ACCEPTED | Add an external correction note without silently editing the frozen case. Acceptance recorded here; separate correction note not established. |
| B-2 | BL-03 applicability depends on the interpretation of the expiry fact versus the printed label's date indication. | ACCEPTED | Disclose the reservation and retain frozen scoring; explain applicability-only disagreements separately. Acceptance recorded here; no legal adjudication or scoring change claimed. |
| B-3 | NO_PROPOSAL can receive credit for schema/DSL rejection without establishing sound substantive reasoning. | ACCEPTED | Report rejection stage and distinguish genuine abstention/content rejection from syntax or schema failure. Acceptance recorded here; revised results reporting not established. |
| B-4 | The ten-case set has limited source variety and no supported US case. | ACCEPTED | State the dataset limitations alongside AI results; consider broader cases in a future separately versioned set. Acceptance recorded here; no new cases or reruns claimed. |
| B-5 | The saved MDR excerpt may contain an extraction artifact, "t the". | ACCEPTED | Accept the source-quality concern for follow-up; compare against the official text and record the outcome. The suspected artifact is not independently resolved by this acceptance. Preserve the frozen source and exact-span traceability. |
| CE-17 erratum | A length change affects printed header content despite remaining outside the obligation-level expected-impact definition. | ACCEPTED | Include CE-17 alongside CE-22 and CE-11 when recording the proposed D-005 scope limitation. Acceptance recorded here; no correction of engine behaviour or frozen expectations claimed. |
| BL-01 additional reservation | A reasonable authorised-representative proposal may fall outside the case's required source span and fail its scoring criteria. | ACCEPTED | Disclose the narrow target-span interpretation and distinguish a plausible alternative from a fully matching case answer. Retain original frozen scoring. Acceptance recorded here; revised reporting not established. |

**Decision summary:** 13 entries accepted; none rejected or marked deferred in this record. Acceptance is complete; follow-up resolution remains separate. The proposed D-005 entry's OPEN status refers to the unresolved scope finding, not to H-2/H-6 review completion.

---

## Check against the repository (recorded by Claude, 1 Dec 2026)

Recorded from `LabelTwin_item4-review_answer-key_and_cases_2026-12-01.md`, supplied by the project
author. Provenance as stated above: reviewer confirmation relayed by the project author.

| Claim in the review | Checked | Result |
|---|---|---|
| Key hash `d934f9a5…5195` matches `FROZEN.json` | `sha256sum` vs `data/oracle_manifests/FROZEN.json` | Matches (frozen 21 Nov 16:18 UTC) |
| Sample `random.Random(20261201).sample(range(1, 23), 6)` = CE-05, 06, 07, 08, 21, 22 | Re-ran the draw | Same 6 events |
| Commit `747aaa9` | `git cat-file` | Exists (usability study kit, 1 Dec) |
| F-1: barcode adds AI 17 / AI 10 from `has_expiration_date` / `has_lot_or_batch_number` | `packages/labeltwin/authoring/slots.py` ~124–129 | Confirmed |
| B-1: saved MDR text has no U+FFFD; BL-04's note says it does | Counted characters; read `blinded_v1.yaml` BL-04 | Confirmed: 0 U+FFFD; note says U+FFFD |
| B-5: "t the" in the saved 23.2(i) text | Searched the source snapshot | Confirmed (1 occurrence) |

Backlog effect: **H-2 and H-6 closed as a peer review** (reviewer outside the team, a friend of the
team; confirmation relayed by the project author). D-005 logged (OPEN). Other accepted follow-ups
(M-11 entry for 23.2(p), the BL-04 correction note, the B-5 source check, reporting changes) are
listed, not done.

## Follow-ups done (Claude, 1 Dec 2026, at the project author's request)

| Item | Done |
|---|---|
| F-2 | `requirement.md` M-11 now lists MDR Annex I 23.2(p) ('custom-made device' wording) as a known coverage gap |
| B-1 | Correction note `data/ai_corpus/BLINDED_CORRECTION_NOTE_1.md`; frozen `blinded_v1.yaml` not edited |
| B-5 | Checked against EUR-Lex in a browser: both the original 2017 Official Journal text (CELEX 32017R0745) and the consolidated version of 10 Jan 2025 (CELEX 02017R0745-20250110) read "an unambiguous indication of **t the** time limit". The stray "t" is in the official text itself, not an extraction error; the saved snapshot is faithful. No source change |

Still open from Part D: D-005 (scope limit), F-3, O-1–O-3, B-2–B-4, BL-01 reservation (accepted;
not implemented).
