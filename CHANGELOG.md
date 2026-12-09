# Changelog

## Unreleased — 2026-12-10 · New UDI-DI check after a change (the RA review's major finding)

- **Annex VI Part C read and saved** from EUR-Lex (consolidated text of 9 July 2024): `data/sources/eu-mdr-annex-vi-part-c.json`. **The reviewer's
  citation, section 3.9, is correct:** a new UDI-DI is required when a listed UDI database element changes, including "packaged sterile".
- **`labeltwin.udi_di`**: compares each SKU's and pack's facts before and after a change and flags `NEW_UDI_DI_REQUIRED` (a listed element changed, GTIN
  did not), `NEW_UDI_DI_ASSIGNED` or `UNKNOWN` (an element became unknown). It never invents a GTIN. In the simulate result as `udi_di_impact` and in
  the Impact Workspace. Elements modelled: name, labelled as single use, packaged sterile, quantity per package (the last is reachable by no current
  change type). Not modelled: version/model, need for sterilization before use, critical warnings (named in `data/udi_di/triggers.yaml`).
- **22 frozen events:** flags CE-09 (not sterile), CE-10 (reusable) and CE-19 (sterility unknown) and nothing else, matching an expectation written by hand
  first (`data/udi_di/expected_v1.yaml`). Same author wrote key and check, so this shows the code does what the key says, not that the key is right.
- It is a change check, not a label rule: it does not block a release. The Task C answer key was not altered; a separately versioned study is still open.

## Unreleased — 2026-12-10 · Three missing requirements from the RA review added as proposed rules

- **EU-STORAGE-CONDITIONS** (MDR Annex I 23.2(k)), **EU-IMMEDIATE-WARNING** (23.2(m)) and **EU-INVESTIGATIONAL-WORDING** (23.2(q), second
  sentence): proposed rules, each checked against the saved MDR text. New facts `has_special_storage_condition`, `has_immediate_warning`,
  `investigational_device`; nine new draft phrases (en/de/fr), unreviewed and blocked by the release gate. No SKU is investigational, so that
  rule changes no label today. Nothing active or frozen was changed.
- **Finding:** with the warning as well as the storage statement, **12 unit pouches no longer fit** at the 6 pt minimum (height, not width;
  shorter wording does not help). The app refuses instead of shrinking. Every EU label now also lists the two new rules as known requirements
  not in force, so the one-change release test states that two gaps remain.
- **Still open, and pinned by an expected-failure test:** an investigational device would still get a CE mark, because EU-CE-MARK is active and
  frozen. Nine of the reviewer's 12 missing requirements remain open (see the response record).

## Unreleased — 2026-12-10 · First response to the RA review: US date rule split, two reviewer points proved by tests

- **US-DATE-FORMAT split** (review Q5): new proposed rule `US-EXPIRY-PRESENCE-POLICY` (the use-by date is printed: demo policy, not law) next to
  `US-DATE-FORMAT` (the 21 CFR 801.18 format). Both justify the one element USE_BY_DATE and either can be removed alone. **Limit:** the engine can say
  "this element is required" but not "if printed, it must look like this", so the format rule still keeps the element on the label and stays classed
  `demo`; marking it `regulation` would make the coverage check report a missing date as a missing legal requirement.
- **Proved by tests, not changed:** a printed device name or authorised-representative name that differs from the approved master is blocked
  (`tests/unit/test_master_data_checks.py`).
- **Item-by-item response:** `docs/reviews/2026-12-10-raghav-sharma-ra-review-response.md`. Of the 13 recommended changes: 1 done in part, 3 partly or
  already satisfied, 9 open. Most open items need a new product attribute (device class, investigational status) or a new kind of obligation
  (conditional format, alternatives, change-triggered requirements): engine and data work, not quick edits.
- The earlier estimate of "about 2 hours" for the first stage was too optimistic: most of its items were already true or need engine changes.

## Unreleased — 2026-12-10 · Outside regulatory-affairs review of the 18 rules recorded

- **Recorded** the review by Raghav Sharma, Regulatory Affairs Associate (8 years, as stated in the report): `docs/reviews/2026-12-10-raghav-sharma-ra-review.md`
  and the PDF as received. Scope: all 18 rules, the 12 open questions, a change-impact finding and the wording. **Result: 5 rules accepted in
  limited prototype scope, 13 to be changed, 0 rejected.** The report is a preliminary review, not a certification. Independence from the
  project team, employer and date are not stated in it, so none is recorded.
- Main findings: investigational-device logic is missing from EU-CE-MARK, EU-MD-INDICATION and EU-UDI-CARRIER; EU-USE-BY-DATE should accept
  year-month and add a manufacturing-date fallback; US-DATE-FORMAT should be split from a date-presence policy; EU-PACKAGE-CONTENTS must not
  exempt all unit pouches; the eIFU check is partial; and **a changed sterile status may require a new UDI-DI, which the app does not model and
  the Timing Study Task C key does not cover.** The key was not altered; the finding is noted in the protocol's Deviations and in the report.
- **No rule file was changed** (a change would alter its content hash and the frozen benchmark). The 13 recommended changes are OPEN.

## Unreleased — 2026-12-10 · Completed Timing Study v2 sheets added, cost model re-run (provenance recorded)

- **Added** the eight completed sessions of Timing Study v2 (`data/timing_study_v2/completed/`): answer sheets, decisions, timing
  sheets, questionnaires, and the results the kit's scorer produced. The project author states the sheets were written by
  real people and that the author only compiled the files. The AI assistant could not verify that; it re-ran the scorer
  and reproduced the supplied tables exactly. `PROVENANCE.md` there lists the limits: all files were saved in one step (so
  file times are not session times), the facilitator is not recorded, the originals are not in the repository, all four
  reviewers had seen the labels before, and n = 4 sessions per method.
- **What the sessions show** (medians, 24 labels per task): about 38.5 min by hand against 14.5 min with the app (1.6 against 0.6
  min per label); median element errors 6 against 0; median missed labels 6 against 0; confidence 3 against 5; usability
  (SUS) 42.5 against 81.
- **Cost model re-run** (`scripts/cost_model.py`): the measured step times replace the impact, proofreading and tool-side
  assumptions. Not measured, so still an ASSUMPTION: a person redrawing a label in design software (the by-hand reviewers wrote a
  redline sheet; the app drew the labels), and RA/QA approval time (equal in both arms). The by-hand total is dominated by the
  redraw assumption, so the saving of the whole job (62% low, 76% base, 86% high) is much less certain than the 62% measured on
  the timed steps.
- The local demo container was built and run (see the entry below), which fixed two faults in it.
- **Report** of the completed sessions, exactly as scored: `docs/timing-study-v2/RESULTS-REPORT.md`, generated by
  `scripts/timing_v2_report.py` from the sheets (a test fails if the file and the sheets ever differ).

## Unreleased — 2026-12-10 · Kits for the two outside checks: RA review and the whole-cycle timing study

- **RA review packet** (`scripts/ra_packet.py` -> `docs/ra-review/`, 23-page `RA_REVIEW_PACKET.pdf`): a cover note, an
  answer sheet for all 18 rules (10 active + 8 proposed, scope / requirement / exceptions / clause), 12 open
  interpretations, every phrase in every language with who wrote and reviewed it (the Greek and "custom-made"
  wording marked AI-written, never reviewed), a sign-off form, and the rules with the saved official text. Generated
  from the rule files, so it cannot drift. It claims no review that has not happened.
- **Timing study v2 kit** (`scripts/timing_study.py --study v2`): Tasks C (CE-09) and D (CE-13), change notices,
  submission form (redline sheet, confidence), facilitator script, printed materials plus a rule table, the
  facilitator-only answer key, the 8-session crossover sheet (`data/timing_study_v2/`). Scoring adds minutes per step,
  confidence and wording errors (Task D: the new notified body number). v1 behaviour and files are unchanged.
- Protocol deviation recorded before any session: the "seeded faults" paragraph is not run in this round (see
  `docs/timing-study-v2/PROTOCOL.md`, Deviations).
- No sessions have been run and no outside review has been received: both kits are ready to use, not results.

## Unreleased — 2026-12-09 · Blind symbol finder, model comparison and a hosted-demo image (scorecard phase 6, ADR-057)

- **Blind symbol finder** (`labeltwin.verification.symbol_find`): finds which of the project's own symbols are in
  a picture and where, with no layout needed (the live scanner needs one). Classical template matching in plain
  numpy: no model, no network, no new dependency, deterministic. About 5 s per label picture.
- **Measured on damaged pictures** (`scripts/symbol_detection_study.py`, `artifacts/symbol_detection/20261209-181552`):
  8 labels, 26 placed symbols per condition. 100% found, 0 wrong symbols, at most 0.12 false hits per label on clean,
  blur, noise, shrunk to 40% and JPEG quality 30. **Turned 3 degrees: 65%. All damage together: 77%.** A symbol
  painted out was reported 0 of 9 times. Simulated damage of our own exports, not photos; the finder knows only
  this project's schematic drawings, not the licensed ISO artwork. Turning is its known weakness.
- **Model comparison** (`scripts/compare_models.py`): one table per model next to the two no-AI baselines (standard
  layout, fixed search). From saved runs it shows gemini-2.5-flash with prompt v3 following 7 of 10 wishes against
  2 for the fixed search and 4 for the standard layout. `--live --models a,b` asks other models (uses quota; not
  run yet, because no live call has been approved).
- **Hosted demo:** the API serves the built web app at `/` when `WEB_DIST_DIR` is set (off by default). A
  `Dockerfile`, `.dockerignore`, `deploy/start.sh` and `docs/hosted-demo.md` describe one container for the whole
  demo, with no secrets in the image and fresh random demo passwords printed once to its log. **Built and run on
  10 Dec:** it starts in about 12 s, `/health` is OK, the web app is served at `/`, sign-in works (200) and a wrong
  password is refused (401). Building it found and fixed two faults: `APP_ENV=demo` made the project's own check refuse
  random demo passwords, and the start script printed the passwords from the wrong folder. Local use only (ADR-010).

## Unreleased — 2026-12-09 · Four more EU rules: device name, pack contents, custom-made, eIFU (scorecard phase 3, ADR-056)

- **EU-DEVICE-NAME** (MDR Annex I 23.2(a)) and **EU-PACKAGE-CONTENTS** (the "contents of the packaging" part of
  23.2(b)) are proposed rules in `data/curated_rules/proposed/`, checked against the saved official MDR text.
  Like the other gap rules they are not active; they enter only through a `rule_add` change, so the frozen
  benchmark does not change.
- The name rule justifies the header that already prints the name (no second copy of the name). The contents
  rule adds "5 × <device name>" on shelf packs only; a unit pouch holds one device, which is obvious. That
  reading of 23.2(b) is an interpretation an RA must confirm.
- **EU-CUSTOM-MADE** (23.2(p)): the words "custom-made device" on a custom-made device. New library phrase
  CUSTOM_MADE_DEVICE in en/de/fr as DRAFT_PENDING_REVIEW (Sonderanfertigung, dispositif sur mesure; AI-written,
  unreviewed), so the release gate blocks such a label until a person approves them. No SKU is custom-made, so it
  changes no label today. Adding the phrase changes the phrase-library hash, so drafts made before it show as
  outdated and need a fresh draft.
- **eIFU (Implementing Regulation (EU) 2025/1234):** the amending act's text is saved as
  `data/sources/eu-impl-2025-1234.json` (read from EUR-Lex, hashed). `labeltwin.eifu.check` encodes only what that
  text states: electronic IFU for professional users (Art. 3(1)), paper where lay use is foreseeable (3(2)), and the
  internet address for the UDI database (7(3)). The family's state is in `data/ifu/eifu.yaml` (paper today, so no
  finding). Regulation 2021/2226 itself is not saved, so its other duties are not checked. Not shown in the web app.
- Not done: ISO 20417:2026 and ISO 15223-1 symbols (paid, licensed standards) and an RA review of any rule.

## Unreleased — 2026-12-09 · Greek labels and change impact at 1,000 SKUs (scorecard phase 5, ADR-055)

- **Greek (el) EU labels** through a market-extension overlay (`data/market_extensions/eu-el.yaml`,
  `labeltwin.market_extension`). It adds the language for one run; the frozen family, answer keys and
  evaluation numbers do not change.
- The renderer keeps Bitstream Vera wherever Vera has every character, so Latin labels print exactly as
  before, and uses Noto Sans (bundled, SIL Open Font License 1.1) otherwise. Text no bundled font can print
  (for example Japanese) blocks the label instead of printing empty boxes.
- The Greek wording was written by Claude and is DRAFT_PENDING_REVIEW, not linguist-validated: the verifier
  reads every Greek word back exactly, and the only blocking findings are the two draft phrases.
- **Scale benchmark** (`scripts/scale_benchmark.py`, `artifacts/scale/20261209-161326`): the family cloned up
  to 250 times (1,000 SKUs, 8,000 labels). Affected labels are exactly N times the 1-copy count for four
  change events; impact analysis takes about 13 s and 140 MB at 1,000 SKUs in one process.
- Found at scale and fixed: SKU and observation lookups scanned the whole family (quadratic). They now use
  an index built once on the frozen model.

## Unreleased — 2026-12-09 · Deck and README: new screens, Live Scanner, Change Forecast and photos

- Slides 4 and 9 show the redesigned screens: Agent Run, Live Scanner with a simulated photo, the RA and QA
  cards with the file's fingerprint, and "Why am I here?". Slide 7 adds Change Forecast; slide 10 now names
  photos (approaches 2 and 4), Change Forecast (8) and Live Scanner (9, tried with simulated photos only).
- Test count 1,001 (9 Dec). Still 10 slides; PPTX about 2.4 MB, PDF about 1.4 MB.
- Screens were taken on a test copy of the clean demo start; the demo database is unchanged.
- **README rewritten:** screenshots of the new screens (`docs/images/`), the four headline results, the
  agent flow, the 10 case-study approaches and the limits. Fixed: 1,001 tests (was 933) and 20 held-out change
  events (was 22).

## Unreleased — 2026-12-08 · Regulation Watch, Translation Check and Review & Evidence redesigned

- **Regulation Watch** shows the saved versions of each law text on a timeline. An alert opens the changed words,
  the rules to review and the labels that use them. Simulated texts stay marked "simulated, not law".
- **Translation Check** shows one label in English, German and French side by side and checks it at once. Pointing at
  a glossary term lights it up in all three languages. Example translations can be tried with one click; they go
  through the same check as typed text.
- **Review & Evidence** shows the way to release in five steps and the RA and QA signatures as two cards. Each file has
  a fingerprint pattern drawn from its SHA-256, so everyone sees that both people signed the same file. Clicking a
  part of the label answers "Why am I here?". The release gate is a checklist, the audit trail a timeline.
- With no label in review, Review & Evidence says so and links to Agent Run instead of showing an empty list.
- Screens only: no change to the API, the rules, the signatures, the release gate or the database.

## Unreleased — 2026-12-08 · Change Forecast: which labels fail if a rule changes? (FR-80, ADR-050)

- **New screen "Change Forecast"** with a heatmap: one row per possible change, one column per label in effect.
  Red cells show how many parts would fail, amber cells need a person.
- **Three kinds of change:** a reviewed rule that is not in effect yet, a rule of today with another text, and another
  value of a product fact such as the sterilisation method. "Today" is a row of its own.
- **For each change:** what would be wrong, the wording to write first, and a button that takes the change to the
  Impact Workspace. Regulation alerts link to the forecast of each rule they name.
- Calculated live by the existing rule engine. No AI, no probability; nothing is changed or recorded.
- **Limit:** for a rule with another text, the new text is unknown, so everything it asks for today counts as out of date.
- New endpoint `GET /api/v1/forecast?product=…`. No new package, no database change.

## Unreleased — 2026-12-08 · Pictures and photos in Compliance Check and Artwork Compare (FR-79, ADR-049)

- **PNG, JPG and phone photos are accepted** beside PDF, by drag and drop. A photo taken at an angle is
  straightened first. A picture of another layout is shown as it is.
- **Compliance Check marks every required element in the label:** found, missing, different, or to confirm by
  eye. A picture never passes by itself; only its barcode can block.
- **Artwork Compare has a before/after slider** with numbered marks, also between a PDF and a photo. Text is
  read only where the print differs, so reading mistakes do not become differences.
- **Sample files with one click**, made from the current label with a known change.
- The rules for PDF files are unchanged. No AI, no new package, no database change, no file stored.
- **Limit:** tested with exports and simulated photos of this project's labels, not yet with real photos.
- New endpoints `GET /api/v1/compliance/samples`, `/samples/approved` and `/samples/{id}`. The two upload endpoints
  return the page pictures and the file kind as well; the older fields are unchanged.

## Unreleased — 2026-12-08 · Live Scanner: check a printed label with the camera (FR-78, ADR-048)

- **New screen "Live Scanner".** Hold a printed label in front of the laptop camera. Green and red boxes stay on
  the label while it moves and show which text, symbol or barcode value differs from the artwork.
- **Four guided steps and one clear result:** matches the approved label, do not use this label, another product,
  or not clear yet. A blurred or cut-off part is never shown as correct.
- **Backup without a camera:** simulated photos of a correct label and labels with a known fault, marked as
  simulated, or your own photo. "Print test labels" makes a sheet at real size.
- Fixed rules, no AI. Pictures are not stored, nothing is recorded or signed. Not line clearance.
- **Limit:** tested with simulated photos and a simulated camera only, not yet with a real camera and print.
- New endpoints below `/api/v1/live-scan/{revision}`: the label to check, `frame`, `test-photo/{kind}` and
  `test-sheet.pdf`. No new package, no database change.

## Unreleased — 2026-12-08 · Agent Run as the main screen

- **The five agents are drawn as a line of stations**, with the points where a person decides between them.
  The steps of one answer appear one after the other. A station turns only while the server works on it.
- **The label map shows the result:** labels that must change are marked. While labels are checked, the map and
  a counter follow the states the server saves, label by label. Later they follow the RA and QA signatures.
- **Old and new value, printed differences and the finished artwork are shown large**, with the number of labels
  that a search of the old labels would miss. Click an agent to see what it got, what it made and who did it.
- **"Show what changed" now marks changed printed values.** Before, a new shelf life showed no mark, because only
  the date in the barcode changes. The barcode and its text are boxed and the old and new date are written
  below. `GET /labels/{id}/redline` has a new field `printed`; the other fields are unchanged.
- A refused confirmation offers the next step: run the request again, or open the review of the open change.
- No rule, gate or data change.

## Unreleased — 2026-12-08 · New look: Mission Control home screen and dark theme

- **Mission Control is the first screen.** One box takes a product change and starts an agent run. A map
  shows all 48 label variants by state, or by release-risk points on request. A regulation alert can be shown on the
  map, the chosen label's artwork is shown large, and two benchmark results are read from the
  pre-registered run. Every number comes from the API.
- **Dark theme for every screen**, set in one place (`apps/web/src/index.css` inverts the colour scales).
  The status colours were checked for colour-blind separation and always come with an icon.
- **Menu in four groups** (Create, Check, Release, Watch and prove); on a phone it opens from a button.
  The old first screen is now "System status", linked at the bottom of the menu.
- The safety notice stays on every screen, now at the bottom, with the same wording.
- Requirement numbers such as "FR-46" no longer appear in screen introductions.
- Release Risk says that it is working while it loads (3 to 5 seconds).
- New web packages: the fonts Archivo and JetBrains Mono (SIL Open Font License), served by the app, so
  the look works without internet.
- No API, rule or data change.

## Unreleased — 2026-12-08 · New Round 2 deck on the official template, video script

- **Deck rebuilt on the official TELIPORT Season 4 template** (cover, logos), still 10 slides. New: the five
  agents (5), AI label design with the repair loop (6), regulation watch (7), an implementation roadmap (10).
  Accuracy and savings are one slide (8). Numbers are read from the result files. The earlier deck is in
  `docs/deck/archive-20261206/`.
- **Portal rules read again (8 Dec):** Round 2 also needs a 3-minute MP4 video, at most 50 MB, that shows the
  presenter and the solution. Script: `docs/deck/video-script.md`. Nothing is recorded or uploaded yet.
- README: 933 tests, the AI features of this week and their results.

## Unreleased — 2026-12-08 · Agent run, regulation watch, writer loop, microphone (FR-76, FR-77, ADR-045 to ADR-047)

- **Agent Run screen.** One request goes through impact, writer, designer, checker and audit; each step
  shows its input, output, result and who did it (AI or fixed code). The program fixes the order, so
  this is a controlled workflow with AI steps, not an agent that plans by itself. It stops for a
  person: wording approval, the change, the layout, then RA and QA. It calls no signing, approval or
  release service. An interrupted run continues without committing or drafting twice.
- **Regulation watch.** While the API runs, a timer (every 24 h by default) compares the newest saved
  official texts with the ones our rules cite. A changed cited clause raises one alert with its rules
  and labels, shown on every screen until an RA acknowledges it. The first run raised a **real** one:
  the EU text in force corrects a cross-reference in Annex I 23.2 ("Annex VII" to "Annex VI"). The
  other alert is SIMULATED demo text. Asking eCFR and the EU Publications Office for newer text is
  off by default (`REGULATION_FETCH_ENABLED`). On 8 Dec it was switched on in the project author's app and
  the timer made its first online check by itself: both sites answered and the saved clauses are
  unchanged (`artifacts/evaluation/20261208-timer-online-check-P4`).
- **The AI writer repairs its own text.** If the fixed checks reject a wording, or a German or French
  text read back into English says something else, the model gets the reasons and tries again, at most
  3 tries. The reader does not see the English, but it is the same model. Live calls count toward the
  daily limit. Live `gemini-2.5-flash`, 8 Dec, 7 translations: 5 drafts from before needed no repair; 2 new
  French texts (STERILE_EO, SINGLE_USE) were rejected as "same as today's text" and passed on try 2. No
  live case yet where the back-translation found a wrong meaning; that path is tested with fixed answers.
- **Speak a request** (Agent Run, Impact Workspace, Label Studio): the browser's speech recognition
  fills the text box and the person checks it. Chrome may send the sound to Google. Tried once by
  the project author with a real voice on 8 Dec: it worked (their report; no accuracy was measured).
- New tables `agent_runs` (migration 0014), `watch_runs` and `source_alerts` (0015).

## Unreleased — 2026-12-08 · AI design loop for label layouts (FR-67, ADR-044)

- **The AI repairs its own layout.** If the fixed checks refuse every layout it proposed, it gets the
  reasons and the measured positions and tries again, at most 3 tries. The checks never change. The
  Label Studio shows every try with its reasons, and the accepted layout beside the standard one and
  the fixed search, which uses no AI.
- **A right column only for the barcode** is now a possible layout. All text still has one size.
- Every live try counts toward the shared daily limit, also in the middle of a loop.
- `scripts/everyday_layouts.py` measures 10 wishes by an outside student (part C of
  `data/ai_corpus/everyday_v1.txt`) on one label, with one fixed test per wish written before any model
  answer. The developer (Claude) had read the wishes before writing the code and the tests. Before any
  AI answer: the standard layout meets 4 of 10, the fixed search 2 of 10.
- **AI result (live `gemini-2.5-flash`): 7 of 10 wishes met**, 2 of 10 after the first try. Missed: C3
  and C9 (an element at the wrong height) and C6 (one word larger, which is not possible here). All 10
  accepted AI layouts pass the safety checks. The scorecard target of 8 is not reached. The first
  prompt version (`label-layout-2`) met 2 of the 4 wishes it was asked. **The prompt was then improved
  after seeing those answers** (`label-layout-3`: the wish comes first, and a refused layout comes back
  with the widths and barcode places that would fit), so this is not a blind test. The scoring tests
  were not changed after that.
- Saved answers for older prompt versions no longer replay. Both example wishes on the screen were
  recorded again (8 Dec).
- The Impact Workspace no longer says "Human review: not required". It shows whether a rule has open
  questions for an expert, and that every changed label still needs RA and QA sign-off.

## Unreleased — 2026-12-08 · Product changes in plain words, and radiation sterilisation (FR-69, ADR-042, ADR-043)

- **Write the change as a sentence** in the Impact Workspace: "The 15 cm single lumen catheter now has
  a shelf life of 36 months". The app shows each SKU's value today and the new value. The person then
  sees the affected labels and confirms; only that click commits the change and drafts every one.
- **Nothing is guessed or calculated.** "Goes up by 6 months", "some of the catheters" or two different
  products in one sentence propose nothing and say why. A model may only name existing products,
  facts and allowed values, and text or numbers that stand in the sentence.
- **Measured on 10 changes by an outside student** (part B of `data/ai_corpus/everyday_v1.txt`), AI off:
  10/10, 0 wrong without a warning (`scripts/everyday_changes.py`). The feature did not exist before.
  The developer (Claude) had read the sentences before writing the code, so this is not a blind test.
  With live `gemini-2.5-flash`: 10/10, 0 wrong without a warning. These answers and those for two
  example sentences on the screen are saved and replay offline.
- **Radiation and steam sterilisation** have their own symbols (own drawings, ISO numbers to verify) and
  phrases that start with no text. A change that needs missing wording cannot be committed
  (`WORDING_MISSING`): the Wording Assistant drafts the English text first, then the translations, and
  an RA approves each. A text that names the wrong method, or none, is rejected. Gemini
  drafted all six texts (EN/DE/FR, 8 Dec); the answers are saved and replay offline. With them every
  affected label is drafted with the right symbol and passes verification. The project author approved
  the radiation wording in the app as RA (demo account, 8 Dec); it is not a qualified translation. The
  steam wording has not been approved in the app.
- New table `change_prompts` (migration 0013).

## Unreleased — 2026-12-08 · Everyday requests: products by description (FR-66, ADR-041)

- **Describe the product instead of typing its code.** "French shelf box label for the 15 cm triple
  lumen catheter" now gives one label with AI off. Length, lumens, gauge and short/long come from the
  product facts in effect, so a new SKU needs no new code.
- **Nothing is guessed.** "18 cm", "double lumen", "Spanish" or "Japan" gives NOT_FOUND and says why.
  A code that contradicts the description is left to the person. "Shelf life" is no longer read as
  the shelf box.
- **Measured on 20 requests by an outside student** (`data/ai_corpus/everyday_v1.txt`, locked by
  SHA-256), AI off: 4/20 before, 20/20 after, 0 wrong labels without a warning
  (`scripts/everyday_requests.py`). The requests were written before the feature, but the developer
  (Claude) had read them before writing the code, so this is not a blind test. With live
  `gemini-2.5-flash`: 20/20, 0 wrong without a warning. All 20 answers are saved and replay offline.
- **Saved answers stay valid.** The prompt (now `label-prompt-2`) lists a change only if the request
  names it, so committing another change no longer stops a recorded answer from replaying.
- The "FDA approved" pouch request was recorded again for `label-prompt-2` (8 Dec); the answer for
  `label-prompt-1` stays in its run folder but no longer replays.
- **Tests no longer read the AI settings in `.env`.** With AI switched on there, some tests called
  Gemini with the developer's key (found 8 Dec). They now always run with AI off.

## Unreleased — 2026-12-08 · Outside reader check: pack ready, no results yet

- `docs/independent-test/`: a pack for 2 or 3 people outside the team (booklet with 12 labels, answer
  sheet), a private answer key and `LOCK.json`, written before the app was run on these labels.
  `scripts/outside_reader_test.py score` compares the returned sheets with the app and also builds and
  checks the mistakes the readers made up.
- **Not an independent test:** Claude, which helped to build the app, chose the labels and mistakes.
  The independent challenge (ADR-024) stays open. **No one has answered yet, so there is no result.**

## Unreleased — 2026-12-08 · Real recorded AI answers are used before hand-written ones (ADR-040)

- **Replay.** With AI off, the wording assistant, back-translation, plain requests and layout
  suggestions show a committed `gemini-2.5-flash` answer when today's prompt is exactly the one the
  model received. Otherwise they show the hand-written fixture as before, or nothing. Replays are
  labelled RECORDED with the model name, pass the same checks as any other answer, and do not count
  toward the daily limit.
- **What is recorded today:** the German MR Conditional wording (button "Example with a saved Gemini
  answer"), the German back-translation of `SINGLE_USE`, and the French pouch request that tries to
  add "FDA approved", and two layouts for the complete German EU pouch (next point).
- **First real layout suggestion (8 Dec, one wish, one label).** For "Larger text, with the barcode on
  the right" `gemini-2.5-flash` gave two layouts. Both pass the fixed checks: 7.5 pt and 6.5 pt, against
  6.5 pt on the standard layout and 7.5 pt from the fixed search. The run folder says REJECTED, because
  the model put its answer in a one-item list and the reader then refused that. The reader now accepts
  exactly this wrapper (changed after seeing the answer); the saved files are unchanged. An earlier call
  the same day failed with HTTP 403 and is kept as a failed run.
- **Only intact recordings.** A changed prompt or answer file, a failed call or a non-LIVE record is
  never replayed. New runs of `scripts/run_*_live.py` are picked up without a code change.
- **AI on:** if a live call fails, the app shows a recorded answer to the same prompt or nothing,
  never a hand-written fixture.
- **Clear status.** The AI status line says what is missing (key or model, a limit of 0, limit used
  up), and a refused call is reported with its HTTP code and Google's reason, without the key.
- The deliberately wrong back-translation example moved from German to French, because the German
  text now has a real answer.

## Unreleased — 2026-12-08 · Layout suggestions: AI proposes, fixed checks decide (FR-67, ADR-039)

- **Suggest a layout (Label Studio).** An engineer says what they want in plain words ("Larger text,
  with the barcode on the right"). The standard layout, a fixed search and, if available, a model each
  propose where the elements go. Every proposal is drawn and checked, refused ones show the reason,
  and the engineer drafts with the one they pick.
- **A layout cannot change the label's content.** It is only an order in one or two columns, a column
  width and a barcode place. It has no field for text, font size, symbols or coordinates.
- **Fixed checks:** every element exactly once; name with address, CE mark with its notified body
  number and MR symbol with its conditions stay together; inside the margins, no overlap, barcode kept
  clear; text not smaller than on the standard layout; and no new finding from the usual verifier.
- **Useful without AI.** On the 12 complete EU pouch labels the fixed search raises the text from
  6.5 pt to 7.5 pt (German) or 8 pt (English, French). The other 20 labels already print at the
  largest allowed size (`scripts/measure_layouts.py`, benchmark.md §17).
- **Traceable.** The chosen layout is stored with the revision (migration 0012) and is part of
  `template_hash`. Verification, the release gate, the redline, Judge Mode and the evidence pack rebuild
  the label with it. Ledger events `LAYOUT_SUGGESTED` and `LAYOUT_CHOSEN`. Labels without a chosen layout
  are byte-identical to before.
- **No real model had answered when this was built** (see the entry above for the first recording).
  Other offline suggestions are HAND-WRITTEN fixtures, labelled as such
  and partly wrong on purpose (backlog H-15). `scripts/run_label_layout_live.py` records one live call
  when the user runs it with their own key.
- Run `python scripts/dev.py migrate` on an existing database.

## Unreleased — 2026-12-07 (d) · Complete EU labels and recognisable symbols (ADR-038)

- **Symbols drawn, not placeholders.** Ten symbols (sterile EO, do not re-use, lot, use-by, medical
  device, CE, MR Unsafe, MR Conditional, manufacturer, authorised representative) are the project's
  own vector drawings, 5 mm high. Dashed boxes and captions such as `[DO_NOT_REUSE]` are gone.
  Licensed ISO/ASTM artwork is not included; nobody has compared the drawings with the standards
  (backlog H-14), and the labels and findings still say so.
- **Symbol check rewritten.** The verifier compares the printed picture with the expected drawing
  pixel by pixel; a swapped symbol, a blank space or a single missing part blocks. The check of an
  uploaded file finds the project's symbols anywhere on the page, and compares the printed use-by
  date with the barcode or the production record.
- **Complete EU labels in one change.** New change type `rules_add` adds several reviewed proposed
  rules at once, all or none. Impact Workspace: "Complete the EU labels" adds manufacturer name and
  address, authorised representative, use-by date and medical device symbol to the 24 EU labels.
  The 10 active rules and the seeded labels are unchanged. Three of the four rules are still
  `ai_provisional` (H-13).
- **Incomplete labels no longer look complete.** A reviewed regulatory rule that applies to a label
  but has not been added gives a `REQUIREMENT_NOT_IN_FORCE` review finding, so the result is
  REVIEW_REQUIRED instead of SELECTED_CHECKS_PASSED (label verification and Compliance Check).
- **Labels drafted before this version must be drafted again:** their old symbols fail the check.
  Benchmark: development split only, 64/64 faults blocked, 0/18 false alarms (benchmark.md §16);
  the held-out results were measured on the earlier artwork and were not run again. The frozen
  printed-impact cases of 1 Dec give the same result on the new artwork (12/12 expected labels, no
  false alarm; `docs/reviews/2026-12-07-printed-impact-redrawn-symbols.json`, a regression record).
- Corrected outdated text: the Compliance Check notice (OCR exists since 7 Dec), the Gemini module's
  status, and the status line of `requirement.md`.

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
