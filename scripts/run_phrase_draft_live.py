"""One recorded LIVE wording draft (FR-64, ADR-034). Network call: run only with the user's OK.

Usage:  uv run python scripts/run_phrase_draft_live.py PHRASE_KEY LANG [--note TEXT]

Builds exactly the prompt the app would send (same grounding, glossary and PROMPT_VERSION), makes
ONE Gemini call with the key and model from .env (AI is enabled for this command only; .env keeps
AI_REQUESTS_ENABLED=false), runs the fixed checks, and writes
artifacts/ai_runs/<time>-<commit>-live-<model>-phrase-<KEY>-<lang>/ (never overwritten):
prompt.txt, raw.txt, check.json, summary.md. It does not touch the database or the phrase library.
The key is never printed or written. Only public regulation excerpts and demo phrase text are sent.
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

from labeltwin.ai.phrase_draft import PROMPT_VERSION, build_prompt, check_response, prompt_hash
from labeltwin.domain.hashing import sha256_hex
from labeltwin.rules.loader import load_dataset
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.config import REPO_ROOT, get_settings
from labeltwin_api.services.phrase_drafts import draft_request
from labeltwin_api.services.workflow import WorkflowError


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
    ap.add_argument("--note", default="")
    args = ap.parse_args()

    settings = get_settings()
    try:
        req = draft_request(load_dataset(), args.phrase_key, args.language, args.note)
        provider = GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    except (WorkflowError, GeminiUnavailable) as exc:
        print(f"cannot run: {exc}")
        return 2
    prompt = build_prompt(req)
    now = datetime.now(UTC)
    safe_model = provider.model.replace("/", "_")
    run_id = (
        f"{now:%Y%m%d-%H%M%S}-{commit_id()}-live-{safe_model}"
        f"-phrase-{req.phrase_key}-{req.language}"
    )
    out = REPO_ROOT / "artifacts" / "ai_runs" / run_id
    out.mkdir(parents=True, exist_ok=False)
    (out / "prompt.txt").write_text(prompt, encoding="utf-8", newline="\n")
    try:
        result = provider.propose(f"phrase-{req.phrase_key}-{req.language}", prompt)
    except GeminiUnavailable as exc:
        (out / "summary.md").write_text(f"# {run_id}\n\nCall failed: {exc}\n", encoding="utf-8")
        print(f"call failed: {exc}")
        return 1
    raw = result.raw_text
    Path(out / "raw.txt").write_text(raw, encoding="utf-8", newline="\n")
    check = check_response(raw, req)
    record = {
        "run_id": run_id,
        "kind": "LIVE",
        "provider": result.provider,
        "model": result.model,
        "called_at": now.isoformat(),
        "prompt_version": PROMPT_VERSION,
        "prompt_hash": prompt_hash(prompt),
        "raw_sha256": "sha256:" + sha256_hex(raw.encode("utf-8")),
        "phrase_key": req.phrase_key,
        "language": req.language,
        "grounding": [e.ref for e in req.excerpts],
        "current": req.current_text,
        "check": check.as_dict(),
    }
    (out / "check.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    findings = "\n".join(f"- {f.code} ({f.severity}): {f.detail}" for f in check.findings)
    (out / "summary.md").write_text(
        f"# Live wording draft {run_id}\n\n"
        f"LIVE output of {result.model} (one call, temperature 0). "
        "Not reviewed: a candidate only.\n\n"
        f"- Phrase: {req.phrase_key} ({req.language}); today: {req.current_text or '(none)'}\n"
        f"- Grounding: {', '.join(e.ref for e in req.excerpts) or '(none)'}\n"
        f"- Decision of the fixed checks: **{check.decision}**\n"
        f"- Proposed text: {check.text or '(none)'}\n"
        f"- Quoted source: {check.source_quote or '(none)'}\n\n"
        f"Findings:\n{findings or '- none'}\n",
        encoding="utf-8",
        newline="\n",
    )
    print(json.dumps({k: record[k] for k in ("run_id", "model", "check")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
