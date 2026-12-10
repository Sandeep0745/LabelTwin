# 60-second automated demonstration

One command drives the real VariantSafe application through Chrome and records a 60-second
walkthrough of its major capabilities, for the TELIPORT Season 4 competition video. It does not
redesign the application, change prototype functionality, or bypass any regulatory, verification or
release gate: every click goes through the same UI and API a person uses, and every result shown is
read back from the API before the walkthrough moves on.

## Run it

```
uv run python scripts/demo_60s/run.py
```

(`uv run` adds Playwright and an ffmpeg build for this command only — the project's own
dependencies are unchanged. Node.js with `apps/web` already `npm install`-ed is also needed, to
build the unchanged frontend once into the isolated demo folder.)

It prepares the demo (about 45 seconds, not recorded), then stops with **"Ready. Press Enter, then
start speaking."** Start your narration, press Enter, and the browser runs the 60-second sequence
by itself while you talk over it.

Flags:
- `--now` — skip the Enter prompt (for unattended runs).
- `--no-video` — run and check the walkthrough without recording.
- `--headless` — no visible browser window (for a headless machine; you lose the live preview).

## What it needs

- `uv` (already used by this repository), Node.js, and Google Chrome or Microsoft Edge.
- `apps/web` dependencies installed once: `npm install` inside `apps/web`.
- About 250 MB of free disk under `artifacts/demo_60s/` (git-ignored; safe to delete any time:
  `rm -rf artifacts/demo_60s`).
- No real credentials, API keys, or your own `.env`: the demo never reads them. It runs its own two
  servers on `127.0.0.1:8160` and `127.0.0.2:8161` (not your normal `8000`/`5173`), its own SQLite
  databases, its own random local-only passwords (held in memory, never written to disk or shown on
  screen), and `AI_REQUESTS_ENABLED=false` throughout — no live model call is made during setup or
  recording.

## What it shows, second by second

| Time | Screen | What happens |
|---|---|---|
| 0–4s | Mission Control | The real dashboard: product name, navigation, every label's state |
| 4–14s | Agent Run | Types "All catheters are sterilised by irradiation from now on"; the real impact engine returns 24 affected EU labels |
| 14–21s | Wording Assistant | Shows the recorded (replayed) Gemini wording for EN/DE/FR; FR is left waiting for an RA, so the approval gate is seen blocking, not skipped |
| 21–28s | Artwork Compare | Real generated before/after German artwork, side by side: STERILE EO → STERILE R, the new wording, the MDR clause |
| 28–38s | Label Studio | The verified wish "I'd rather see two columns…" (the committed C2 evaluation case): standard layout, the AI's first try refused for insufficient height, the repaired two-column layout accepted |
| 38–46s | Validation & Judge Mode | Injects `CORRUPT_GTIN` into a sandbox copy of the released label; shows `UDI_INVALID` and `RELEASE REFUSED`, and confirms the original released artwork is untouched |
| 46–55s | Review & Evidence | Separate RA and QA test-account signatures on the same artifact hash, then a real release through the gate and its change order |
| 55–60s | Review & Evidence (trace) | "Why am I here?" element trace, and the audit-chain verification (real event count) |

Every on-screen claim is checked against a fresh API call before the walkthrough advances (see
`walkthrough.py`); if a check fails, the run stops with `FAILED` rather than continuing past it.

## How the labels on screen work

A caption at the top of the screen names what is being shown and tags its kind:

- **LIVE** — a real operation run during this recording (the impact engine, the fault injection, the
  release, the audit-chain check).
- **RECORDED AI** — a genuine answer a Gemini model gave in an earlier, committed run, replayed
  byte-for-byte for this exact prompt (`labeltwin_api.ai_recorded`); never a hand-written fixture
  presented as a model output.
- **PREPARED** — content that setup produced through the real API before recording started (the
  before/after artwork, the already-signed second label), so the camera is not left waiting on a
  multi-step preparation that was already demonstrated live elsewhere in the sequence.

The Review & Evidence screen states outright, in the application's own existing text, that its
signatures are "Part 11-style demonstration controls on simulated accounts, not validated
e-signatures," and the release note calls the sign-offs "automated demo sign-off (test account), not
a human regulatory review." Nothing in the automation hides or overrides that wording.

## Repeatability

Each run starts by deleting and rebuilding `artifacts/demo_60s/state/`, so an earlier run (or a
failed one) never leaks into the next. `python scripts/dev.py seed`, your own `labeltwin.db`, and
`.env` are never touched.

## Deliverables (this folder)

| File | What it is |
|---|---|
| `run.py` | The one-command launcher |
| `environment.py` | Setup/reset: two isolated databases and servers, demo accounts, recorded AI responses, readiness checks |
| `walkthrough.py` | The Playwright sequence, with a check after every real operation |
| `recorder.py` | Screen capture (Chrome DevTools Protocol) and the MP4 encode, at the walkthrough's own real-time pace |
| `overlay.js` | The on-screen caption/highlight/pointer layer; reads the page, writes nothing to it |
| `narration.md` | A matching 60-second narration script, one line per beat with its start time |
| `README.md` | This file |

A run's own output goes to `artifacts/demo_60s/runs/<timestamp>/` (git-ignored):
`execution.log` (a timestamped log of every beat, check and operation), `report.json` (the same
information structured, plus which steps were prepared beforehand vs. run live, how many live AI
calls were made — zero — and whether any prototype file changed), `stills/` (one screenshot per
beat) and `variantsafe_demo_60s.mp4` (uncut, at the walkthrough's real duration; typically 59–60s).

## Verification (what was actually run)

The automation was executed and its report inspected; see `artifacts/demo_60s/runs/<timestamp>/report.json`
for the authoritative numbers of any given run. On the run used to validate this deliverable:

- **Result:** PASSED. Every check in `walkthrough.py` passed; no step was skipped.
- **Walkthrough duration:** 59.52 s (target 58–60 s). **Recorded video duration:** 59.53 s, 966
  frames, no cuts and no speed change — the video's length is the real walkthrough's length.
- **Run live, on camera:** the change-impact calculation, the fault injection and release refusal,
  the release through the gate, and the audit-chain verification.
- **Prepared beforehand (not filmed):** the two isolated databases and demo accounts; the German
  pouch drafted twice (before/after) for the artwork comparison; the 24-label change carried through
  to two already-checked, already-signed label sets (one released during setup, one released live on
  camera at 46–55s) — all through the same real API and governance gates a person would use, with
  test accounts, and all disclosed in the walkthrough as PREPARED.
- **AI responses replayed (RECORDED), not called live:** the English, German and French `STERILE_R`
  wording, and both tries of the layout wish "I'd rather see two columns…" (the committed C2 case).
  **Live AI calls made by this run: 0.**
- **Failed or skipped steps:** none in the verified run. (If a check ever fails, `run.py` exits
  non-zero and `report.json` names the failing step in `failed_step`; it does not report success.)
- **Core prototype files:** unchanged by running the demo (`report.json`'s
  `core_files_unchanged_by_this_run`, a `git status` diff over `apps/`, `packages/`, `data/`,
  `migrations/` and `tests/` taken before and after the run).
