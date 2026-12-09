"""Score product changes written in plain words by an outside person (scorecard D1, FR-69).

Usage:  uv run python scripts/everyday_changes.py            AI off: the fixed reading alone
        uv run python scripts/everyday_changes.py --live     one Gemini call per sentence (network:
                                                             run only with the user's OK)

Reads part B of data/ai_corpus/everyday_v1.txt: 10 changes and the writer's own answers (which fact,
which new value, which products). The file is locked by its SHA-256 and never edited. No database:
a proposal is only compared. That nothing is committed without a person is tested through the app
in tests/integration/test_change_prompts_api.py.

Correct means: the proposed change sets exactly that fact to exactly that value for exactly those
products, and nothing else. --live saves every answer in artifacts/ai_runs/ and never asks again for
a sentence that already has a recorded answer to today's exact prompt (as everyday_requests.py).
"""

import argparse
import json
import re
import sys
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

if __package__:
    from scripts.everyday_requests import LOCKED_SHA256, PAUSE_S, PRODUCTS, SENTENCES
    from scripts.run_label_prompt_live import commit_id
else:
    from everyday_requests import LOCKED_SHA256, PAUSE_S, PRODUCTS, SENTENCES
    from run_label_prompt_live import commit_id

from labeltwin.ai.change_prompt import (
    PROMPT_VERSION,
    FactCatalogue,
    build_prompt,
    check_answer,
    combine,
    product_facts,
    read_fixed,
    task_id,
)
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.ai_recorded import find_recording
from labeltwin_api.config import REPO_ROOT, get_settings
from labeltwin_api.deps import product_dataset

# The writer's answer words. A plain table, not the app's reader, which is what is being tested.
FACTS = {
    "MRI safety": "mri_safety",
    "Sterilisation method": "sterilization_method",
    "Shelf life": "shelf_life_months",
    "Single use": "single_use",
    "Manufacturer name": "manufacturer_name",
    "Manufacturer address": "manufacturer_address",
    "Prescription only": "rx_device",
}
VALUES: dict[str, Any] = {
    "Radiation": "RADIATION",
    "Steam": "STEAM",
    "36 months": 36,
    "18 months": 18,
    "No": False,
}
CATHETERS = sorted(s for name, s in PRODUCTS.items() if name.startswith("catheter"))


@dataclass(frozen=True)
class Case:
    id: str
    text: str
    fact: str
    value: Any
    skus: list[str]


def parse_cases(text: str) -> list[Case]:
    part = text.split("## PART B", 1)[1].split("## PART C", 1)[0]
    found = re.findall(
        r"^(B\d+)\. Sentence: (.+?)\s*\n\s*What changes: (.+?)\s*\n\s*New value: (.+?)\s*\n"
        r"\s*Which products: (.+?)\s*$",
        part,
        re.M,
    )
    return [
        Case(
            case_id,
            sentence,
            FACTS[fact],
            VALUES.get(value, value),
            CATHETERS
            if products == "all catheters"
            else [PRODUCTS[products.removesuffix(" only").strip()]],
        )
        for case_id, sentence, fact, value, products in found
    ]


def load_cases() -> list[Case]:
    raw = SENTENCES.read_bytes()
    if sha256_hex(raw) != LOCKED_SHA256:
        raise SystemExit(f"{SENTENCES.name} changed since it was locked: refusing to score it")
    cases = parse_cases(raw.decode("utf-8").replace("\r\n", "\n"))
    if len(cases) != 10:
        raise SystemExit(f"expected 10 changes in {SENTENCES.name}, read {len(cases)}")
    return cases


def file_facts() -> FactCatalogue:
    """Both demo families as the data files give them: the app's catalogue before any change."""
    base = load_dataset()
    sets = [product_dataset(base, p) for p in (base.family.product_id, "WR-83")]
    return FactCatalogue(tuple(product_facts(d.family, d.baseline.revision) for d in sets))


def score(case: Case, proposal: dict[str, Any]) -> dict[str, Any]:
    proposed = proposal["decision"] == "PROPOSED"
    new = proposal["change"]["set"] if proposed else {}
    value = new.get(case.fact)
    correct = (
        list(new) == [case.fact]
        and type(value) is type(case.value)
        and value == case.value
        and sorted(proposal["skus"]) == case.skus
    )
    warned = any(f["severity"] == "review" for f in proposal["findings"])
    return {
        "id": case.id,
        "sentence": case.text,
        "expected": {"set": {case.fact: case.value}, "skus": case.skus},
        "decision": proposal["decision"],
        "change": proposal["change"],
        "rows": proposal["rows"],
        "correct": correct,
        "wrong_without_warning": proposed and not correct and not warned,
    }


def record_call(text: str, cat: FactCatalogue, provider: GeminiProvider) -> str:
    """One live call, saved in a new run folder. Raises GeminiUnavailable (the folder says so)."""
    prompt, task = build_prompt(text, cat), task_id(text)
    now = datetime.now(UTC)
    model = provider.model.replace("/", "_")
    run_id = f"{now:%Y%m%d-%H%M%S}-{commit_id()}-live-{model}-change-{task}"
    out = REPO_ROOT / "artifacts" / "ai_runs" / run_id
    out.mkdir(parents=True, exist_ok=False)
    (out / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    try:
        result = provider.propose(task, prompt)
    except GeminiUnavailable as exc:
        (out / "summary.md").write_text(f"# {run_id}\n\nCall failed: {exc}\n", encoding="utf-8")
        raise
    raw = result.raw_text
    (out / "raw.txt").write_text(raw, encoding="utf-8", newline="\n")
    proposal = combine(cat, read_fixed(text, cat), check_answer(raw, text, cat)).as_dict()
    record = {
        "run_id": run_id,
        "kind": "LIVE",
        "model": result.model,
        "called_at": now.isoformat(),
        "prompt_version": PROMPT_VERSION,
        "prompt_hash": prompt_hash(prompt),
        "raw_sha256": "sha256:" + sha256_hex(raw.encode("utf-8")),
        "request": text,
        "proposal": proposal,
    }
    (out / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    (out / "summary.md").write_text(
        f"# Live reading of a product change {run_id}\n\n"
        f"LIVE output of {result.model} (one call, temperature 0). Nothing was changed.\n\n"
        f"- Sentence: {text}\n- Decision: **{proposal['decision']}**\n"
        f"- Proposed change: `{json.dumps(proposal['change'], ensure_ascii=False)}`\n",
        encoding="utf-8",
        newline="\n",
    )
    return raw


def run(
    cases: list[Case], cat: FactCatalogue, answer: Callable[[Case], str | None]
) -> list[dict[str, Any]]:
    """`answer` gives the model's raw answer, or None for the fixed reading alone."""
    rows = []
    for case in cases:
        raw = answer(case)
        ai = check_answer(raw, case.text, cat) if raw is not None else None
        proposal = combine(cat, read_fixed(case.text, cat), ai).as_dict()
        rows.append({**score(case, proposal), "model_answered": raw is not None})
    return rows


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="ask Gemini (network; uses your quota)")
    live = ap.parse_args().live
    cases, cat = load_cases(), file_facts()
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
                return record_call(case.text, cat, provider)
            except GeminiUnavailable as exc:
                print(f"{case.id}: call failed: {exc}")
                return None
            finally:
                time.sleep(PAUSE_S)

        answer = ask

    rows = run(cases, cat, answer)
    for r in rows:
        change = json.dumps(r["change"], ensure_ascii=False)
        print(f"{'ok  ' if r['correct'] else 'MISS'} {r['id']:4} {r['decision']:9} {change}")
    summary = {
        "mode": "LIVE" if live else "AI_OFF",
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "sentences_sha256": LOCKED_SHA256,
        "correct": sum(r["correct"] for r in rows),
        "total": len(rows),
        "wrong_without_warning": sum(r["wrong_without_warning"] for r in rows),
        "sentences_without_a_model_answer": sum(not r["model_answered"] for r in rows),
        "note": "Sentences and answers written by an outside student before the feature was built; "
        "the developer (an AI assistant) had read them before writing the code.",
    }
    name = f"{datetime.now(UTC):%Y%m%d-%H%M%S}-everyday-changes-{summary['mode']}"
    out = REPO_ROOT / "artifacts" / "evaluation" / name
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
