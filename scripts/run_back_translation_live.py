"""One recorded LIVE back-translation (FR-65, ADR-035). Network call: run only with the user's OK.

Usage:  uv run python scripts/run_back_translation_live.py PHRASE_KEY LANG

Builds exactly the prompt the app would send for the library FILE text (no adopted wording), makes
ONE Gemini call with the key and model from .env (AI is enabled for this command only; .env keeps
AI_REQUESTS_ENABLED=false), runs the fixed comparison, and writes
artifacts/ai_runs/<time>-<commit>-live-<model>-back-<KEY>-<lang>/ (never overwritten):
prompt.txt, raw.txt, result.json, summary.md. It does not touch the database.
The key is never printed or written. Only demo phrase text is sent.
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime

from labeltwin.ai.back_translation import PROMPT_VERSION, BackRequest, build_prompt, parse_response
from labeltwin.ai.phrase_draft import prompt_hash
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.back_translation import compare_back
from labeltwin.verification.translation import load_glossary
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.config import REPO_ROOT, get_settings


def commit_id() -> str:
    def git(*args: str) -> str:
        cmd = ["git", *args]  # fixed argument list, no shell (same pattern as run_blinded_ai.py)
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
        return r.stdout.strip()

    return (git("rev-parse", "--short", "HEAD") or "nogit") + (
        "+dirty" if git("status", "--porcelain") else ""
    )


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("phrase_key")
    ap.add_argument("language")
    args = ap.parse_args()
    phrase = load_dataset().library.phrase(args.phrase_key)
    if phrase is None or args.language not in phrase.translations or args.language == "en":
        print("cannot run: unknown phrase or no translated text in that language")
        return 2
    settings = get_settings()
    try:
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    except GeminiUnavailable as exc:
        print(f"cannot run: {exc}")
        return 2
    english = phrase.translations["en"].text
    req = BackRequest(
        phrase.key, phrase.purpose, args.language, phrase.translations[args.language].text
    )
    prompt = build_prompt(req)
    now = datetime.now(UTC)
    run_id = (
        f"{now:%Y%m%d-%H%M%S}-{commit_id()}-live-{provider.model.replace('/', '_')}"
        f"-back-{req.phrase_key}-{req.language}"
    )
    out = REPO_ROOT / "artifacts" / "ai_runs" / run_id
    out.mkdir(parents=True, exist_ok=False)
    (out / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    try:
        result = provider.propose(f"bt-{req.phrase_key}-{req.language}", prompt)
    except GeminiUnavailable as exc:
        (out / "summary.md").write_text(f"# {run_id}\n\nCall failed: {exc}\n", encoding="utf-8")
        print(f"call failed: {exc}")
        return 1
    raw = result.raw_text
    (out / "raw.txt").write_text(raw, encoding="utf-8", newline="\n")
    answer = parse_response(raw)
    comparison = (
        compare_back(english, answer.text, req.language, load_glossary()).as_dict()
        if answer.text
        else None
    )
    record = {
        "run_id": run_id,
        "kind": "LIVE",
        "model": result.model,
        "called_at": now.isoformat(),
        "prompt_version": PROMPT_VERSION,
        "prompt_hash": prompt_hash(prompt),
        "raw_sha256": "sha256:" + sha256_hex(raw.encode("utf-8")),
        "phrase_key": req.phrase_key,
        "language": req.language,
        "source_text": req.text,
        "english_text": english,
        "answer": answer.as_dict(),
        "comparison": comparison,
    }
    (out / "result.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    findings = (
        "\n".join(f"- {f['check_id']}: {f['message']}" for f in comparison["findings"])
        if comparison
        else "- (no comparison)"
    )
    (out / "summary.md").write_text(
        f"# Live back-translation {run_id}\n\n"
        f"LIVE output of {result.model} (one call, temperature 0). Advisory only.\n\n"
        f"- {req.phrase_key} ({req.language}): {req.text}\n"
        f"- Reviewed English: {english}\n"
        f"- Back-translation ({answer.decision}): {answer.text or '(none)'}\n"
        f"- Verdict: **{comparison['verdict'] if comparison else 'none'}**\n\n"
        f"Findings:\n{findings or '- none'}\n",
        encoding="utf-8",
        newline="\n",
    )
    print(
        json.dumps({k: record[k] for k in ("run_id", "answer", "comparison")}, ensure_ascii=False)
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
