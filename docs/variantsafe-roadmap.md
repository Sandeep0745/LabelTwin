# VariantSafe conversion roadmap

## Phase 1 · Engineering baseline and design brief

Baseline on 2 December 2026. Git revision `ce019ed04a70482f4f1f413ae103ee23079b34b4` identifies the committed LabelTwin reference. The [clean-checkout record](reviews/2026-12-02-clean-checkout-verification.md) describes the 388-test run on implementation revision `1e04ae4`. The development workspace also contains edits to the independent-challenge validator, tests, template, changelog and deck. Use the committed reference when publishing before/after comparisons and identify the candidate revision separately.

The [catheter seed](../data/synthetic_products/cvc-7020.yaml) at this revision has four SKUs, all 7 Fr. The primary comparison is the approved revision C of `CVC-7020-20-1L` against a proposed synthetic 9 Fr × 20 cm single-lumen catheter. Use the US-English unit pouch for the first selection task. The existing shelf carton contains five units. Record same-shelf placement as an assumption of this exercise. Supply unique synthetic identifiers for each new packaging level. Introduce 9 Fr on the new SKU only. Replaying the original seed must still reproduce the historical benchmark.

**Independent designer brief.** Given the two original pouch proofs at actual size, design a layout that helps someone pick the requested size accurately and quickly. You may vary numeral prominence, contrast and identity-field position within the printable area. Preserve required content, identifier legibility, reserved barcode space and pack dimensions. You may change just the new label or both labels. Return printable proofs and identify any existing approvals that must reopen. The project team will give the designer the same inputs and constraints as the software and collect the design before showing its suggestions.

**Primary outcome.** Wrong first picks divided by completed selection trials for each condition. Record time, incomplete trials and participant-level results alongside it. Baselines are the current layout and the independent designer's layout. Include an easily distinguished control. Freeze artwork, task order allocation, timing rules and analysis before the evaluation. Reserve fresh participants or a held-out family for confirmation. Record ties and worse outcomes. Participant recruitment, independent artwork and physical scans require collaborators.

## Implementation phases

| Phase | Deliverable | Exit check |
|---|---|---|
| 2 · Add a sibling variant | Add a proposed SKU through the product-change workflow. Show same-shelf pairs in Impact Workspace, including an existing label with no content change. Display printed values and the reasons for the ranking. | Both 7 Fr and 9 Fr render correctly. Existing released files keep their hashes. Changing the new size updates the comparison, and a distinct control ranks lower on the predefined comparison. |
| 3 · Generate and review redesigns | Render original, new-label-only and both-label alternatives in Label Studio. Compare checked layouts and the count of existing approvals reopened. Persist the reviewer's choice and reason. | A rejected candidate is recoverable from the trace. The selected PDF passes existing checks and travels through RA and QA approval. Verify its hash in the exported pack. Record whether each recommendation used deterministic rules or a learned model. |
| 4 · Measure human selection | Compare frozen proofs with the independent design using counterbalanced tasks. Pilot the protocol, then evaluate on fresh observations. | Report participants, trials, errors, decision times and uncertainty by condition. Record participant experience, repeated measures and limitations. Reserve a learned confusion model for a dataset with enough independent observations to test its predictions. |
| 5 · Verify pouch and carton together | Extend the work-order check to compare the scanned inner SKU with the outer carton's expected contents. Evaluate real printed captures of a correct pair, two valid but mismatched packs, and an unreadable scan. | Correct pair accepted, wrong pair held, unreadable scan requests a rescan or hold. Save the decoded inputs, expected relationship, reason and audit event. |
| 6 · Integrate the submission | Carry the new-SKU scenario through design review, release, physical scan and evidence download. Update product naming and case-study slides. | Reproduce the story from a clean checkout. Report original artwork benchmarks, human selection results and physical scan outcomes with their own denominators. |
| 7 · Independently challenge the result | Have an outside preparer set a new family challenge and an experienced labeling or human-factors reviewer inspect the output. Where feasible, repeat the selection task with intended users. | Publish frozen expectations, all misses, reviewer role and scope. Compare against the simple new-label-only design and state which claims transfer. |

Recruitment can start during Phase 2. Physical-scan engineering can proceed while awaiting participant sessions. Any missing human result stays open in the scorecard.

## Phase 2 implementation

In Impact Workspace, select CVC-7020, sign in as Engineer or RA and choose **Compare sibling pouches**. The default 9 Fr × 20 cm single-lumen proposal is compared with four existing US-English unit pouches. The review order counts matching printed gauge, length and lumen fields, followed by matching header type size, origin, ink colour and grayscale range. SKU breaks any remaining tie. Human selection testing belongs to Phase 4.

Each comparison saves its SKU specification, unit and shelf identifiers, artwork hashes and results in a proposal audit event. The API can retrieve the record at `GET /api/v1/changes/sku-proposals/{proposal_id}`. The comparison reads the current released PDF when available. A seed revision with no stored artwork is identified as a reconstructed revision C proof. A proposal has no production release status.

## Phase 3 implementation

Choose an existing pouch in the Phase 2 comparison and open **Compare designs in Label Studio**. Studio renders three options for that pair. It shows both pouches, the printed header size, verification verdict and number of existing approvals to reopen. Each proof opens as a printable PDF. In the default 9 Fr case the prominent header measures 13 pt and the original measures 10 pt.

An engineer records a reason and selects one option. The selection opens a change order and creates a draft for the new US-English unit pouch and for any existing pouch whose artwork changes. Open **Verify artwork**, then use **Review and evidence** for the separate RA and QA decisions and release. A two-pouch change closes after both releases.

The design directory inside the evidence ZIP contains the selection reason, chosen hashes, rejected alternatives, comparison record and alternative PDFs. The renderer uses deterministic layout rules. Phase 4 compares participants' selections across the layouts.

## Phase 4 collection readiness

The [collection kit guide](selection-study/START-HERE.md) covers the two original printable pouch proofs, the independent designer handoff and six rehearsal booklets. The [study protocol](selection-study/PROTOCOL.md) defines allocation, prompts, timing, incomplete trials and participant-level scoring. The VariantSafe arm emphasizes the 9 Fr header and preserves the 7 Fr layout. The three-design comparison awaits the independent designer's return and observed first picks.

## Phase 5 pouch-to-carton check

In Line Check, an engineer or QA planner issues a new shelf work order for a released carton. Its audit record pins the unit GTIN, shelf GTIN, SKU, lot and units per carton. An operator selects that order, uploads separate pouch and carton captures, records their source, and selects **Check pair**. The decision covers the identity and lot of the single sampled pouch and carton. Use the existing single-pack revision scan for artwork revision checks. Physical quantity requires a separate count.

Run the generated-capture demonstration from the repository root with:

```powershell
.\.venv\Scripts\python.exe scripts/demo_pair_check.py
```

Each run uses a temporary database and writes printable PDFs, synthetic PNG captures and audited results under `artifacts/pair_check`. The three cases use a matching 7 Fr pouch, a readable 9 Fr sibling, and an obscured pouch, each with the same 7 Fr carton. To collect physical evidence, print the supplied proofs, photograph each pack separately, export as PNG and repeat on a corresponding shelf work order using the physical-print source option.

## Phase 6 submission replay

In Impact Workspace compare the proposed 9 Fr pouch with the 7 Fr, 20 cm, single-lumen sibling. Select the new-pouch-only layout in Label Studio and record a reason. Verify the artwork and use separate RA and QA accounts to approve and release it. In Line Check issue a unit work order for the new SKU and the printed lot, then scan its print job. For the mismatch check, use a released 7 Fr shelf carton work order with the same lot. Upload the exact previously accepted pouch capture beside the carton capture. Download the 9 Fr release evidence after the checks. The manufacturing directory contains the work-order events and the carton decision linked by the accepted pouch capture's SHA-256 hash.

Run the replay from the repository root. Optionally set VARIANTSAFE_REPLAY_OUTPUT to a new folder to save the verified ZIP and scanned PDF.

```powershell
.\.venv\Scripts\python.exe -m pytest -o addopts= -q tests/integration/test_submission_replay.py
```

The replay exercises public API endpoints using simulated approval accounts and a temporary database. Generated scans cover three Phase 5 decisions. Physical captures and human first-pick observations each have zero completed cases.

## Upgrade 1 · Family-wide design recommendation

In Label Studio, open **Family-wide design recommendation** for a new US-English CVC unit pouch. The shelf contains the proposed pouch and every existing US-English unit pouch with an effective revision in the proposal. A changed shelf membership or revision requires a fresh proposal.

The deterministic policy `us-unit-gauge-header-v1` flags equal-length, equal-lumen pairs whose gauges differ by at most 2 Fr when their printed header sizes differ by less than 2 pt. These are prototype design thresholds. Human first-pick evidence is still pending. The search covers keeping or emphasizing the header on each pouch. Each proof is rendered and verified, and the header size and identity are read from the PDF. Different length/lumen groups are independent under this rule, so enumerating each group gives an exact minimum across the searched assignments. Among feasible assignments, prefer fewer existing PDF hashes changed, then fewer emphasis choices, then stable proof-key order.

Select **Use family recommendation** to draft the new pouch and every existing pouch whose PDF changes. A conflicting manual alternative is blocked at selection. If no complete assignment passes, Studio displays an escalation. The release ZIP records the evaluated alternatives, conflicts, chosen hashes and proof PDFs in its design directory.

The integration regression first releases a 10 Fr pouch with a prominent header, then proposes an 8 Fr pouch beside the original 7 Fr. Enlarging 8 Fr would conflict with the 10 Fr pouch. The search instead keeps 8 Fr at its original size and changes the 7 Fr header, reopening one approval. Adding a 9 Fr pouch to that shelf exercises escalation.

## Upgrade 2 · Generate the collection kit from released artwork

Download the completed Studio design change's evidence ZIP from Review & Evidence. From the project root, generate a fresh organizer archive. The output path must be new.

```powershell
.\.venv\Scripts\python.exe scripts/selection_study.py kit --release "path/to/evidence.zip" --out "artifacts/study-kit.zip"
```

The archive contains the imported evidence ZIP, an organizer binding listing each available family member's chosen proof, a blind designer handoff, six rehearsal booklets, facilitator sheets, recording CSVs and a frozen scorer. Open `START-HERE.md` after extraction. The default study compares the decision's reviewed sibling with the proposed pouch. To study another existing member represented in that evidence, supply `--sibling SKU` before involving participants. That creates a different study pair.

Original and VariantSafe stimuli come directly from the evidence ZIP. Preparation checks the manifest, completed change, revision and accepted artwork hashes. Freezing reopens the release ZIP and checks the actual source PDFs and mappings again. The frozen allocations identify the target SKU, side and exact stimulus filename. The stimulus table maps each file to its SHA-256 digest. The run also pins the protocol, scorer and participant booklets. Returned designer PDFs retain their own hashes and are checked against the original input pair.

For a new designer pilot, use the extracted `materials` directory and the returned files with the existing `freeze` command. A historical two-pouch release that contains no distinct control artwork uses a side-pointing orientation trial; its control results should be interpreted separately. Existing frozen runs can still be scored with their archived scorer. The original synthetic example is available via `prepare --legacy-demo`. The new release-based path does not invoke the label renderer.

## Upgrade 3 · Product, printed gauge and expiry verification

In Line Check select a newly issued shelf work order. As Operator, use **Product token, printed pouch gauge and pack barcodes** and supply three separate PNG or PDF captures. Scan the token attached to the mock product independently of its packaging. A token identifies a simulated SKU. Inspecting the physical contents of a sealed package remains outside this prototype.

The work order records expected expiry AI (17) from the fixed synthetic production batch and effective SKU shelf life. The checker compares pouch and carton expiry individually with the pinned date and with one another. A legacy shelf order without an expiry profile requires reissue. For English catheter pouches it rasterizes the capture, reads the upper half with the bundled offline English OCR model, and checks the printed Fr value against the expected SKU profile. Supply one upright pouch per capture. Missing or ambiguous text requires a rescan. The separately selectable barcode-only mode records its narrower scope.

Run `scripts/demo_pair_check.py` with the project's Python for the isolated replay. Its output directory includes independent 7 Fr and 9 Fr mock tokens, generated pouch/carton scans, injected faults, results and the shelf revision's downloadable evidence ZIP. Inside the evidence ZIP, `manufacturing/work_orders.json` records the expected profile, decoded values, input hashes and reasons. The nine full-identity cases include a correct control, dates that disagree, dates that agree but are both wrong, missing or invalid expiry, a wrong product, an incorrect or absent printed gauge, and an unreadable token. The original three barcode-pair cases run separately.
## Upgrade 4 · Frozen browser acceptance run

With the frontend built, run the opt-in Chromium integration test in tests/integration/test_browser_release.py against a temporary database. Set LABELTWIN_BROWSER_TEST=1 and optionally VARIANTSAFE_BROWSER_OUTPUT to a new output directory. The fixture establishes released 7 Fr reference packaging. The browser adds the 9 Fr variant, selects its design, obtains separate demo approvals, issues work orders and scans generated captures. The matching control and the wrong-token case use identical 7 Fr packaging. A third scan links the released 9 Fr pouch to the wrong carton. The test compares the browser results with the downloaded evidence and generates a blank, release-bound study kit.

## Stage 6 · Family redesign and rendered verification

In Label Studio, compare the existing identity header with an enlarged header and a larger centered header. The renderer may reduce the body size to fit the pouch. Studio reads the resulting font size and measures the printed gauge from the PDF pixels. For nearby gauges with equal length and lumen count, this prototype requires a 2 pt header-size difference and a 1 pt visible-ink-height difference. Both thresholds are design heuristics.

The search ranks assignments by the number of existing artworks changed, then by the selected header styles. A blocking proof excludes that proof. A measured pair conflict excludes that pair of proofs. Studio records each tested assignment, measurements and exclusions in the design comparison. Search stops with a verified assignment or escalation. The limits are 4,096 possible assignments and 128 tested candidates per search group.

To require Stage 5 decisions, enter the frozen family hash and choose **Apply risk scope** before selecting a design. This mode requires current ACCEPT decisions for all 30 directional pairs on the exact six-pouch shelf. Stage 5 evidence is checked again at release. The default design-heuristic workflow supports shelves without a fitted model. Download the release evidence to inspect the decision, comparison and PDFs together.

## Stage 8 · Manufacturing challenge

For a local rehearsal, run `.venv\Scripts\python.exe scripts/demo_pair_check.py --challenge` from the repository root. The script uses a temporary database and prints the output directory. Open `comparison.json` for both methods' decisions and `carton-release-evidence.zip` for the audited work order.

For an independent run, issue a work order in the app. Give its expected packaging profile to the person preparing the cases. In Line Check, an operator can open the camera on localhost or HTTPS, capture each of the pouch, carton and mock product token, and save the frames. Choose `printed_capture` for photographs of actual prints and `digital` for rendered files or screen captures. Keep the case labels with the injector until the challenge is frozen.

Prepare a UTF-8 CSV with the following columns. Each capture path points to a PNG or single-page PDF within the CSV's folder, at most 8 MiB per file. Each case needs a distinct ID and a distinct three-file combination.

```csv
case_id,fault_class,source,pouch,carton,mock_product
A01,correct,printed_capture,A01-pouch.png,A01-carton.png,A01-token.png
```

Supported fault classes are `correct`, `wrong_size`, `wrong_outer`, `wrong_product`, `lot_mismatch`, `expiry_mismatch` and `unreadable`. Include clean controls to measure false rejects. Record who supplied the cases. The origin field is a declaration by the injector.

```powershell
.venv\Scripts\python.exe scripts/manufacturing_challenge.py freeze cases.csv challenge.zip --work-order <wo-id> --injector <injector-id> --origin independent
.venv\Scripts\python.exe scripts/manufacturing_challenge.py replay challenge.zip --pin <printed-sha256>
.venv\Scripts\python.exe scripts/manufacturing_challenge.py score challenge.zip release-evidence.zip --pin <printed-sha256>
```

Replace the angle-bracketed values with the actual IDs and hash. Save the freeze hash before replay. The local replay prompts for the operator password and sends the three files, capture source and an opaque case identifier. After replay, download the shelf revision's evidence ZIP as QA and use it for scoring. A retry skips previously recorded matching cases. Scoring uses the earliest tagged event with the correct source and file hashes. Missing cases suppress aggregate results.

The OCR comparator checks visible English gauge text and human-readable GTIN, lot and required expiry on both packaging levels. It checks product SKU text when present. The demo token carries its identity only in a QR code. The report includes OCR text, per-case reasons, capture hashes, detection and false-reject counts, and Wilson 95% intervals. Digital and printed results are reported separately.

## Stage 9 · Governance and evaluation

In Label Studio's risk-scoped design comparison, inspect each evaluated shelf's risk record. Its approval_records list ties each directional pair to the fitted model, forecast, policy, both approval events and the decision event. Release rechecks approval currency.

Run the following from the repository root using the project Python. The family benchmark emits JSON with a suite hash, per-case input measurements, expected and actual selections, conflicts, exclusions and escalation reasons.

```powershell
.venv/Scripts/python.exe -m scripts.family_benchmark
.venv/Scripts/python.exe -m scripts.recall_review form cases.json R1 --out r1.json
.venv/Scripts/python.exe -m scripts.recall_review form cases.json R2 --out r2.json
.venv/Scripts/python.exe -m scripts.recall_review compare cases.json r1.json r2.json --out comparison.json
.venv/Scripts/python.exe -m scripts.recall_review compare cases.json r1.json r2.json --decisions decisions.json --out final.json
```

Supply a JSON array of objects containing event_id, source and narrative. Use a consistent source name for each sampling frame. Send each reviewer only their own blank form. Each fills in category, visual_cause and rationale. Category A means contents disagree with the label, B means packaging levels disagree, C means a wrong data value, D means wrong static content, E means visual similarity is explicitly identified as the cause, and indeterminate means the narrative is insufficient. Mark visual_cause confirmed for E, possible for evidence of picking or mixing without an explicit visual cause, and indeterminate when the visual cause cannot be established.

The comparison reports overall and per-class Cohen's kappa on the two original submissions. A null kappa means it could not be estimated. For disagreements on either field, a third reviewer creates decisions.json with reviewer, ratings_hash copied from comparison.json, and a resolutions array containing one object per disputed event with event_id, category, visual_cause and rationale. Final prevalence and Wilson intervals are stratified by source and describe the supplied sample. Reviewers' names are self-declared; the coordinator distributes and collects forms separately.

## Step 2.2 · Model-based change review

On a five-pouch shelf, propose the sixth SKU. In Label Studio select a design and use the fitted-model file input. The bright-light forecast download contains 30 directional forecasts, the layout and the risk family hash. The API also accepts dim and glare via POST /api/v1/changes/sku-proposals/{proposal_id}/designs/forecast?sibling={sku} with model, layout and lighting in the JSON body. The prototype supports five existing SKUs becoming six. The previous five-way choice probabilities extrapolate a six-choice training model. Both shelves share the same posterior draws and unseen participant/family effects.

Use existing perception-risk APIs to record RA policy approval, QA model-use approval and a decision for each direction. Policies must refer to the returned scope. Compare alternative layouts with the same model and lighting. Applying the scope in Studio recomputes forecasts from the rendered PDFs on each geometrically feasible layout considered by the bounded search and checks their exact hashes against approved forecasts. Pair review uses the approved severity, co-exposure, absolute threshold and delta. A paired increase exceeding delta on more than 90 percent of draws triggers review. Pairs involving the new SKU have no pre-change estimate. An unapproved candidate cannot pass the scoped release workflow.

Download the release ZIP and inspect design/comparison.json for candidate measurements, design/change-model.json for the registered model, design/release-risk.json for the release event and referenced approval/decision records, and artwork/label.pdf for the actual released revision. Synthetic model output carries simulation provenance.
