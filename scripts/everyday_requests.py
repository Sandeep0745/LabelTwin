"""Score everyday label requests written by an outside person (scorecard P1, FR-66).

Usage:  uv run python scripts/everyday_requests.py            AI off: the fixed reading alone
        uv run python scripts/everyday_requests.py --live     one Gemini call per request (network:
                                                              run only with the user's OK)

Reads part A of data/ai_corpus/everyday_v1.txt: 20 requests and the writer's own answers. The file
is locked by its SHA-256 and never edited. No database, nothing is drafted.

Correct means: exactly the one label the writer meant, or, for a request the writer calls UNCLEAR,
the app asks the person to pick. A wrong label chosen with no warning on screen is counted apart.

With --live every answer is saved in artifacts/ai_runs/ like any other recorded answer, so the app
can replay it offline. A request that already has a recorded answer to today's exact prompt is not
asked again: an interrupted run can be continued, and an answer cannot be re-rolled.
"""

import argparse
import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

if __package__:
    from scripts.run_label_prompt_live import file_catalogue, record_call
else:
    from run_label_prompt_live import file_catalogue, record_call

from labeltwin.ai.label_prompt import (
    PROMPT_VERSION,
    Catalogue,
    build_prompt,
    check_answer,
    combine,
    read_fixed,
)
from labeltwin.domain.hashing import sha256_hex
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.ai_recorded import find_recording
from labeltwin_api.config import REPO_ROOT, get_settings

SENTENCES = REPO_ROOT / "data" / "ai_corpus" / "everyday_v1.txt"
LOCKED_SHA256 = "87c2739f38d25f890987161400d95f887bd08637a0aa6754fead62e84e8413c3"
PAUSE_S = 7.0  # between live calls: free tiers limit calls per minute

# The writer's answer words, exactly as the instructions gave them. Deliberately a plain table and
# not the app's reader, which is what is being tested.
PRODUCTS = {
    "catheter 15 cm single lumen": "CVC-7020-15-1L",
    "catheter 15 cm triple lumen": "CVC-7020-15-3L",
    "catheter 20 cm single lumen": "CVC-7020-20-1L",
    "catheter 20 cm triple lumen": "CVC-7020-20-3L",
    "wound ruler short": "WR-83-S",
    "wound ruler long": "WR-83-L",
}
PACKS = {"pouch": "unit", "shelf box": "shelf"}
SCOPES = {
    "US English": "US-en",
    "Europe English": "EU-en",
    "Europe German": "EU-de",
    "Europe French": "EU-fr",
}


@dataclass(frozen=True)
class Case:
    id: str
    text: str
    expected: str | None  # variant id; None when the writer says UNCLEAR


def parse_cases(text: str) -> list[Case]:
    part = text.split("## PART A", 1)[1].split("## PART B", 1)[0]
    found = re.findall(
        r"^(A\d+)\.\s*(?:Sentence:\s*)?(.+?)\s*\n\s*(?:Answer|ANS):\s*(.+?)\s*$", part, re.M
    )
    cases = []
    for case_id, sentence, answer in found:
        if answer.startswith("UNCLEAR"):
            cases.append(Case(case_id, sentence, None))
            continue
        product, pack, scope = (p.strip() for p in answer.split("/"))
        cases.append(Case(case_id, sentence, f"{PRODUCTS[product]}:{PACKS[pack]}:{SCOPES[scope]}"))
    return cases


def load_cases(path: Path = SENTENCES) -> list[Case]:
    raw = path.read_bytes()
    if sha256_hex(raw) != LOCKED_SHA256:
        raise SystemExit(f"{path.name} changed since it was locked: refusing to score it")
    cases = parse_cases(raw.decode("utf-8").replace("\r\n", "\n"))
    if len(cases) != 20:
        raise SystemExit(f"expected 20 requests in {path.name}, read {len(cases)}")
    return cases


def score(case: Case, resolution: dict[str, Any]) -> dict[str, Any]:
    decision, label = resolution["decision"], resolution["variant_id"]
    if case.expected is None:
        correct = decision in ("AMBIGUOUS", "UNCLEAR")
    else:
        correct = decision == "RESOLVED" and label == case.expected
    warned = any(f["severity"] == "review" for f in resolution["findings"])
    return {
        "id": case.id,
        "request": case.text,
        "expected": case.expected or "UNCLEAR",
        "decision": decision,
        "label": label,
        "candidates": len(resolution["candidates"]),
        "correct": correct,
        "wrong_without_warning": decision == "RESOLVED" and not correct and not warned,
    }


def run(
    cases: list[Case], cat: Catalogue, answer: Callable[[Case], str | None]
) -> list[dict[str, Any]]:
    """`answer` gives the model's raw answer, or None for the fixed reading alone."""
    rows = []
    for case in cases:
        raw = answer(case)
        reading = check_answer(raw, cat) if raw is not None else None
        resolution = combine(case.text, cat, read_fixed(case.text, cat), reading).as_dict()
        rows.append({**score(case, resolution), "model_answered": raw is not None})
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="ask Gemini (network; uses your quota)")
    live = ap.parse_args().live
    cases, cat = load_cases(), file_catalogue()
    answer: Callable[[Case], str | None] = lambda case: None  # noqa: E731
    model = None
    if live:
        cfg = get_settings()
        try:
            provider = GeminiProvider(cfg.gemini_api_key, cfg.gemini_model)
        except GeminiUnavailable as exc:
            print(f"cannot run: {exc}")
            return 2
        model = provider.model

        def ask(case: Case) -> str | None:
            saved = find_recording(build_prompt(case.text, cat))
            if saved is not None and saved.model == provider.model:
                return saved.raw_text
            try:
                raw = record_call(case.text, cat, provider)["raw"]
            except GeminiUnavailable as exc:
                print(f"{case.id}: call failed: {exc}")
                return None
            finally:
                time.sleep(PAUSE_S)
            return str(raw)

        answer = ask

    rows = run(cases, cat, answer)
    for r in rows:
        mark = "ok  " if r["correct"] else "MISS"
        print(
            f"{mark} {r['id']:4} {r['decision']:9} {r['label'] or r['candidates']}  {r['request']}"
        )
    summary = {
        "mode": "LIVE" if live else "AI_OFF",
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "sentences_sha256": LOCKED_SHA256,
        "correct": sum(r["correct"] for r in rows),
        "total": len(rows),
        "wrong_without_warning": sum(r["wrong_without_warning"] for r in rows),
        "requests_without_a_model_answer": sum(not r["model_answered"] for r in rows),
        "note": "Requests and answers written by an outside student before the feature was built; "
        "the developer (an AI assistant) had read them before writing the code.",
    }
    now = datetime.now(UTC)
    out = REPO_ROOT / "artifacts" / "evaluation" / f"{now:%Y%m%d-%H%M%S}-everyday-{summary['mode']}"
    out.mkdir(parents=True, exist_ok=False)
    (out / "result.json").write_text(
        json.dumps({**summary, "rows": rows}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    print(f"saved: {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
