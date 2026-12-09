"""One recorded LIVE prompt-to-label reading (FR-66, ADR-036). Network call: run only with the
user's OK.

Usage:  uv run python scripts/run_label_prompt_live.py "Make a German unit label for CVC-7020-20-3L"

Builds the catalogue from the data FILES (both demo families, every SKU x pack level x market x
language; no change requests), builds exactly the prompt the app would send, makes ONE Gemini call
with the key and model from .env (AI is enabled for this command only; .env keeps
AI_REQUESTS_ENABLED=false), checks the answer, combines it with the fixed reading, and writes
artifacts/ai_runs/<time>-<commit>-live-<model>-prompt-<task>/ (never overwritten):
prompt.txt, raw.txt, result.json, summary.md. It does not touch the database and drafts nothing.
The key is never printed or written. Only the demo request text and catalogue codes are sent.
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from typing import Any

from labeltwin.ai.label_prompt import (
    MAX_REQUEST_CHARS,
    PROMPT_VERSION,
    CatalogEntry,
    Catalogue,
    build_prompt,
    check_answer,
    combine,
    read_fixed,
    task_id,
)
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.ai.sku_words import SkuDescription, describe
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.config import REPO_ROOT, get_settings
from labeltwin_api.deps import product_dataset


def commit_id() -> str:
    def git(*args: str) -> str:
        cmd = ["git", *args]  # fixed argument list, no shell (same pattern as run_blinded_ai.py)
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
        return r.stdout.strip()

    return (git("rev-parse", "--short", "HEAD") or "nogit") + (
        "+dirty" if git("status", "--porcelain") else ""
    )


def file_catalogue() -> Catalogue:
    base = load_dataset()
    entries = []
    descriptions: list[SkuDescription] = []
    for product in (base.family.product_id, "WR-83"):
        ds = product_dataset(base, product)
        family = ds.family
        descriptions += describe(family, ds.baseline.revision)
        for sku in family.skus:
            for pack in sku.pack_levels:
                for market in family.markets:
                    for lang in market.languages:
                        mk = market.jurisdiction.value
                        level = pack.level.value
                        entries.append(
                            CatalogEntry(
                                f"{sku.id}:{level}:{mk}-{lang}",
                                family.product_id,
                                sku.id,
                                level,
                                mk,
                                lang,
                            )
                        )
    return Catalogue(
        entries=tuple(sorted(entries, key=lambda e: e.variant_id)),
        descriptions=tuple(descriptions),
    )


def record_call(text: str, cat: Catalogue, provider: GeminiProvider) -> dict[str, Any]:
    """One live call, saved in a new run folder. Raises GeminiUnavailable (the folder says so)."""
    prompt = build_prompt(text, cat)
    task = task_id(text)
    now = datetime.now(UTC)
    run_id = (
        f"{now:%Y%m%d-%H%M%S}-{commit_id()}-live-{provider.model.replace('/', '_')}-prompt-{task}"
    )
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
    answer = check_answer(raw, cat)
    resolution = combine(text, cat, read_fixed(text, cat), answer).as_dict()
    record = {
        "run_id": run_id,
        "kind": "LIVE",
        "model": result.model,
        "called_at": now.isoformat(),
        "prompt_version": PROMPT_VERSION,
        "prompt_hash": prompt_hash(prompt),
        "raw_sha256": "sha256:" + sha256_hex(raw.encode("utf-8")),
        "request": text,
        "catalogue": "data files: both demo families, no change requests",
        "resolution": resolution,
    }
    (out / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    fields = "\n".join(
        f"- {k}: used {f['value']} · fixed {f['fixed']} · model {f['ai']} · {f['source']}"
        for k, f in resolution["fields"].items()
    )
    findings = "\n".join(f"- {f['code']}: {f['detail']}" for f in resolution["findings"])
    (out / "summary.md").write_text(
        f"# Live prompt-to-label reading {run_id}\n\n"
        f"LIVE output of {result.model} (one call, temperature 0). It only fills the form; "
        "nothing was drafted.\n\n"
        f"- Request: {text}\n"
        f"- Model answer: {resolution['ai']['decision'] if resolution['ai'] else 'none'}\n"
        f"- Decision: **{resolution['decision']}** · label {resolution['variant_id'] or '-'} · "
        f"candidates {', '.join(resolution['candidates']) or '-'}\n\n"
        f"Fields:\n{fields}\n\nFindings:\n{findings or '- none'}\n",
        encoding="utf-8",
        newline="\n",
    )
    return {"run_id": run_id, "request": text, "raw": raw, **resolution}


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("request")
    args = ap.parse_args()
    text = args.request.strip()
    if not text or len(text) > MAX_REQUEST_CHARS:
        print(f"cannot run: the request must be 1-{MAX_REQUEST_CHARS} characters")
        return 2
    settings = get_settings()
    try:
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    except GeminiUnavailable as exc:
        print(f"cannot run: {exc}")
        return 2
    try:
        done = record_call(text, file_catalogue(), provider)
    except GeminiUnavailable as exc:
        print(f"call failed: {exc}")
        return 1
    shown = ("run_id", "request", "decision", "variant_id", "candidates", "ai")
    print(json.dumps({k: done[k] for k in shown}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
