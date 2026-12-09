"""The AI writer and translator loop for one phrase, recorded (FR-64, ADR-034, ADR-047).
Network: run only with the user's OK; at most 6 Gemini calls (3 tries; translations are read back).

Usage:  uv run python scripts/run_phrase_draft_live.py PHRASE_KEY LANG
            [--note TEXT] [--english TEXT]

--english gives the approved English text of a phrase whose English is not in the library file (it
was drafted and approved in the app), so that a translation of it can be drafted.

Runs the same loop as the app with the key and model from .env (AI is enabled for this command
only). Each call is saved in artifacts/ai_runs/<time>-<commit>-live-<model>-<task>/ (never
overwritten), which is what the app replays offline. A prompt that already has a saved answer is not
sent again. It does not touch the database or the phrase library. The key is never printed or
written. Only public regulation excerpts and demo phrase text are sent.
"""

import argparse
import sys
from dataclasses import replace
from datetime import UTC, datetime

if __package__:
    from scripts.run_label_layout_live import RecordingGemini
else:
    from run_label_layout_live import RecordingGemini

from labeltwin.ai.phrase_draft import PROMPT_VERSION
from labeltwin.ai.phrase_loop import MAX_ROUNDS, best, run_loop
from labeltwin.authoring.phrase_overlay import OverlayEntry, apply_overlay
from labeltwin.domain.catalog import PhraseText
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.translation import load_glossary
from labeltwin_api.ai_gemini import GeminiUnavailable
from labeltwin_api.services.phrase_drafts import draft_request
from labeltwin_api.services.workflow import WorkflowError


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("phrase_key")
    ap.add_argument("language")
    ap.add_argument("--note", default="")
    ap.add_argument("--english", help="approved English text, if the library file has none")
    args = ap.parse_args()

    try:
        ds = load_dataset()
        if args.english:
            # In memory, to build the prompt: nothing is approved or saved here.
            text = PhraseText(
                text=args.english,
                status="APPROVED_FOR_DEMO",
                reviewed_by="given with --english",
                reviewed_at=datetime.now(UTC).date(),
            )
            entry = OverlayEntry(args.phrase_key, "en", text)
            ds = replace(ds, library=apply_overlay(ds.library, [entry]))
        req = draft_request(ds, args.phrase_key, args.language, args.note)
        # Each try is one text and, for a translation, one back-translation.
        provider = RecordingGemini(
            2 * MAX_ROUNDS,
            PROMPT_VERSION,
            lambda _: {"phrase": f"{args.phrase_key}-{args.language}"},
        )
    except (WorkflowError, GeminiUnavailable) as exc:
        print(f"cannot run: {exc}")
        return 2
    try:
        tries = run_loop(req, load_glossary(), provider.propose)
    except GeminiUnavailable as exc:
        print(f"call failed: {exc}")
        return 1
    for t in tries:
        print(f"try {t.no}: {t.result.kind} {t.check.decision}: {t.check.text}")
        if t.back and t.back.answer:
            print(f"  read back: {t.back.answer.text}")
        for code, detail in t.problems:
            print(f"  problem: {code}: {detail}")
    print(f"shown: try {best(tries).no}; live calls: {provider.calls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
