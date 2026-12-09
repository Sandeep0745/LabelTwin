"""The AI design loop for one wish, recorded (FR-67, ADR-039, ADR-044). Network: run only with the
user's OK; at most 3 Gemini calls.

Usage:  uv run python scripts/run_label_layout_live.py "Larger text, with the barcode on the right"
            [--variant CVC-7020-15-1L:unit:EU-de] [--check-only]

Plans the label from the data FILES with the four reviewed EU rules added (the full EU label) and
runs the same loop as the app with the key and model from .env (AI is enabled for this command
only). Each call is saved in artifacts/ai_runs/<time>-<commit>-live-<model>-<task>/ (never
overwritten) as prompt.txt, raw.txt and result.json, which is what the app replays offline. A prompt
that already has a saved answer is not sent again. It never touches the database and drafts nothing.
The key is never printed or written. Only the wish, element names, text lengths, the label size and
the model's own refused layouts are sent. --check-only prints the first prompt and makes no call.
"""

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from labeltwin.ai.label_layout import MAX_WISH_CHARS, PROMPT_VERSION, build_prompt, check_answer
from labeltwin.ai.layout_loop import MAX_ROUNDS, run_loop
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.provider import ProviderResult
from labeltwin.authoring.slots import DEMO_PRODUCTION, plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset, load_proposed_rule
from labeltwin.verification.layout_check import LayoutChecker
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.ai_recorded import find_recording
from labeltwin_api.config import REPO_ROOT, get_settings

DEFAULT_VARIANT = "CVC-7020-15-1L:unit:EU-de"
PAUSE_S = 7.0  # between live calls: free tiers limit calls per minute
EU_FILES = (
    "eu-mfr-name-address.yaml",
    "eu-authorised-rep.yaml",
    "eu-use-by-date.yaml",
    "eu-md-indication.yaml",
)


def commit_id() -> str:
    cmd = ["git", "rev-parse", "--short", "HEAD"]  # fixed argument list, no shell
    r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
    return r.stdout.strip() or "nogit"


def make_checker(variant_id: str) -> LayoutChecker:
    ds = load_dataset()
    contexts = [VariantContext(**v) for v in ds.family.variant_contexts()]
    ctx = next((c for c in contexts if c.variant_id == variant_id), None)
    if ctx is None:
        raise SystemExit(f"cannot run: no label {variant_id!r}")
    rules = RuleSet.active([*ds.rules, *(load_proposed_rule(f) for f in EU_FILES)])
    rev = ds.baseline.revision
    compiled = compile_variant(ds.family, rev, ctx, rules, datetime.now(UTC).date())
    facts = ds.family.fact_view(ctx.sku, rev, ctx.pack_level)
    plan = plan_variant(ds, ds.family, compiled, facts)
    known = tuple(s.key for s in ds.library.symbols)
    return LayoutChecker(
        plan, ds.templates[ctx.pack_level], compiled, facts, DEMO_PRODUCTION, known
    )


def describe_layouts(raw: str) -> dict[str, Any]:
    answer = check_answer(raw)
    return {"answer": answer.decision, "detail": answer.detail, "ignored": list(answer.ignored)}


class RecordingGemini:
    """A saved answer to exactly this prompt from this model, else one live call that is saved.
    A failed call raises GeminiUnavailable, so a broken run never looks like a short loop."""

    def __init__(
        self,
        max_calls: int,
        prompt_version: str = PROMPT_VERSION,
        describe: Callable[[str], dict[str, Any]] | None = None,
    ) -> None:
        settings = get_settings()
        self.max_calls = max_calls
        self.prompt_version = prompt_version
        self.describe = describe or describe_layouts
        self.live = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
        self.calls = 0

    def propose(self, task: str, prompt: str) -> ProviderResult:
        saved = find_recording(prompt)
        if saved is not None and saved.model == self.live.model:
            return saved
        if self.calls >= self.max_calls:
            raise GeminiUnavailable(f"the limit of {self.max_calls} calls for this run is used up")
        if self.calls:
            time.sleep(PAUSE_S)
        self.calls += 1
        now = datetime.now(UTC)
        run_id = (
            f"{now:%Y%m%d-%H%M%S}-{commit_id()}-live-{self.live.model.replace('/', '_')}-{task}"
        )
        out = REPO_ROOT / "artifacts" / "ai_runs" / run_id
        out.mkdir(parents=True, exist_ok=False)
        (out / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
        try:
            result = self.live.propose(task, prompt)
        except GeminiUnavailable as exc:
            (out / "failed.txt").write_text(f"{exc}\n", encoding="utf-8", newline="\n")
            raise
        # Bytes, not text mode: the saved answer must match its hash exactly.
        raw = result.raw_text.encode("utf-8")
        (out / "raw.txt").write_bytes(raw)
        record = {
            "run_id": run_id,
            "kind": "LIVE",
            "model": result.model,
            "called_at": now.isoformat(),
            "prompt_version": self.prompt_version,
            "prompt_hash": prompt_hash(prompt),
            "raw_sha256": "sha256:" + sha256_hex(raw),
            "task": task,
            **self.describe(result.raw_text),
        }
        (out / "result.json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
        )
        return result


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("wish")
    ap.add_argument("--variant", default=DEFAULT_VARIANT)
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    wish = args.wish.strip()
    if not wish or len(wish) > MAX_WISH_CHARS:
        print(f"cannot run: the wish must be 1-{MAX_WISH_CHARS} characters")
        return 2
    checker = make_checker(args.variant)
    if args.check_only:
        print(build_prompt(wish, checker.plan, checker.template))
        return 0
    try:
        provider = RecordingGemini(MAX_ROUNDS)
    except GeminiUnavailable as exc:
        print(f"cannot run: {exc}")
        return 2
    try:
        tries = run_loop(wish, checker, checker.standard(), provider.propose)
    except GeminiUnavailable as exc:
        print(f"call failed: {exc}")
        return 1
    for t in tries:
        print(f"try {t.no}: {t.result.kind}, answer {t.answer.decision} {t.answer.detail}")
        for option, checked in t.options:
            why = "; ".join(p.detail for p in checked.problems)
            print(f"- {option.name}: {'accepted' if checked.accepted else f'refused ({why})'}")
    print(f"live calls: {provider.calls}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
