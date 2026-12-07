"""Run the frozen blinded AODCL cases once and score them (review fix 3).

Usage:
  uv run python scripts/run_blinded_ai.py --offline          # no network: NullProvider (abstains)
  uv run python scripts/run_blinded_ai.py --live             # calls Gemini once per case

--live makes real network calls and is refused unless .env has AI_REQUESTS_ENABLED=true, a
GEMINI_API_KEY, a GEMINI_MODEL the user confirmed, and AI_DAILY_CALL_CAP >= the number of cases.
The key is never printed or written. Writes artifacts/ai_runs/<run_id>/ and never overwrites:
  raw/<case>.txt      the model's response, verbatim (RECORDED LIVE OUTPUT)
  prompts/<case>.txt  exactly what was sent (public/synthetic text only)
  reports/<case>.json the pipeline report (gates, evidence, applicability, diff)
  scores.json, summary.md
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from labeltwin.ai.blinded import (
    CASES_FILE,
    FrozenFileChanged,
    frozen_entry,
    load_cases,
    score,
    summarise,
)
from labeltwin.ai.corpus import load_corpus
from labeltwin.ai.pipeline import PROMPT_VERSION, run_task
from labeltwin.ai.provider import AIProvider, NullProvider, ProviderResult
from labeltwin.compiler.model import VariantContext
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.ai_gemini import GeminiProvider, GeminiUnavailable
from labeltwin_api.config import REPO_ROOT, Settings
from labeltwin_api.services.aodcl import compilation_diff, fact_types

LABEL = {
    "LIVE": "RECORDED LIVE OUTPUT (model response, verbatim)",
    "NULL": "NO MODEL CALLED (offline run: the null provider always abstains)",
}


class Recording:
    """Wraps a provider: keeps every response so it can be saved verbatim."""

    def __init__(self, inner: AIProvider) -> None:
        self.inner = inner
        self.results: dict[str, ProviderResult] = {}
        self.prompts: dict[str, str] = {}

    def propose(self, task_id: str, prompt: str) -> ProviderResult:
        self.prompts[task_id] = prompt  # saved exactly as sent
        result = self.inner.propose(task_id, prompt)
        self.results[task_id] = result
        return result


def product_units(ds: Dataset) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = {}
    for c in ds.family.variant_contexts():
        ctx = VariantContext(**c)
        if ctx.pack_level == "unit":
            facts = ds.family.fact_view(ctx.sku, ds.baseline.revision, ctx.pack_level)
            out.setdefault(ctx.market, []).append(facts)
    return out


def live_provider(settings: Settings, n_cases: int) -> GeminiProvider:
    problems = []
    if not settings.ai_requests_enabled:
        problems.append("AI_REQUESTS_ENABLED is not true")
    if not settings.gemini_api_key:
        problems.append("GEMINI_API_KEY is empty")
    if settings.ai_daily_call_cap < n_cases:
        problems.append(f"AI_DAILY_CALL_CAP is {settings.ai_daily_call_cap}, need >= {n_cases}")
    if problems:
        raise SystemExit("Refused (--live): " + "; ".join(problems))
    try:
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model)
    except GeminiUnavailable as exc:
        raise SystemExit(f"Refused (--live): {exc}") from exc


def commit_id() -> str:
    def git(*args: str) -> str:
        cmd = ["git", *args]  # fixed argument list, no shell (same pattern as run_evaluation.py)
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
        return r.stdout.strip()

    return (git("rev-parse", "--short", "HEAD") or "nogit") + (
        "+dirty" if git("status", "--porcelain") else ""
    )


def run(
    provider: AIProvider,
    kind: str,
    model: str | None,
    out_root: Path,
    posthoc: bool = False,
    cases_file: str = CASES_FILE,
) -> Path:
    """posthoc: the prompt or protocol changed after outputs were seen (labelled everywhere)."""
    try:
        cases = load_cases(cases_file=cases_file)
        frozen = frozen_entry(cases_file)
    except FrozenFileChanged as exc:
        raise SystemExit(f"Refused: {exc}") from exc
    docs, ds = load_corpus(), load_dataset()
    now = datetime.now(UTC)
    safe_model = "".join(ch if ch.isalnum() or ch in "-." else "_" for ch in (model or "none"))
    tag = "-POSTHOC" if posthoc else ""
    stem = Path(cases_file).stem
    run_id = f"{now:%Y%m%d-%H%M%S}-{commit_id()}-{kind.lower()}-{safe_model}-{stem}{tag}"
    status = "POST-HOC (prompt changed after outputs were seen)" if posthoc else "PRE-REGISTERED"
    out = out_root / run_id
    if out.exists():
        raise SystemExit(f"Refused: {out} exists (runs are never overwritten)")
    for sub in ("raw", "prompts", "reports"):
        (out / sub).mkdir(parents=True)

    recorder = Recording(provider)
    vocab, diff, units = set(ds.family.fact_vocabulary), compilation_diff(ds), product_units(ds)
    types = fact_types(ds)
    scores = []
    for case in cases:
        try:
            report = run_task(case.task, docs, recorder, vocab, diff, types)
        except GeminiUnavailable as exc:  # a failed call is recorded as such, never retried
            report = run_task(case.task, docs, NullProvider(), vocab, diff, types)
            report.reasons.insert(0, f"LIVE CALL FAILED: {exc}")
        nothing = "(no call: nothing was retrieved, so nothing was sent)"
        prompt = recorder.prompts.get(case.id, nothing)
        (out / "prompts" / f"{case.id}.txt").write_text(prompt, encoding="utf-8", newline="\n")
        sent = recorder.results.get(case.id)
        raw = sent.raw_text if sent else "(no call: nothing was retrieved, so nothing was sent)"
        (out / "raw" / f"{case.id}.txt").write_text(raw, encoding="utf-8", newline="\n")
        s = score(case, report, docs, units)
        scores.append(s)
        body = {
            "label": LABEL.get(report.provider.kind, report.provider.kind),
            "run_status": status,
            **report.as_dict(),
        }
        (out / "reports" / f"{case.id}.json").write_text(
            json.dumps({**body, "score": s.as_dict()}, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )
        print(f"{case.id:6} {case.category:12} {report.decision:13} {report.stage:15} {s.verdict}")

    summary = {
        "run_id": run_id,
        "provider_kind": kind,
        "model": model,
        "prompt_version": PROMPT_VERSION,
        "cases_file": cases_file,
        "cases_file_sha256": frozen["sha256"],
        "started_utc": now.isoformat(timespec="seconds"),
        "label": LABEL.get(kind, kind),
        "run_status": status,
        "counts": summarise(scores),
        "scores": [s.as_dict() for s in scores],
    }
    (out / "scores.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    lines = [
        f"# Blinded AODCL run {run_id}",
        "",
        f"**{status}.** {summary['label']}. Model: {model or 'none'}. Prompt: {PROMPT_VERSION}.",
        f"Cases prepared by: {frozen.get('author', 'unknown')}.",
        "",
        "| Case | Category | Decision | Stage | Verdict |",
        "|---|---|---|---|---|",
        *[
            f"| {s.case_id} | {s.category} | {s.decision} | {s.stage} | {s.verdict} |"
            for s in scores
        ],
        "",
        "Counts (raw x/n): " + json.dumps(summary["counts"]),
    ]
    (out / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--live", action="store_true", help="call Gemini (network)")
    mode.add_argument("--offline", action="store_true", help="no network: null provider")
    ap.add_argument("--out", type=Path, default=REPO_ROOT / "artifacts" / "ai_runs")
    ap.add_argument(
        "--posthoc",
        action="store_true",
        help="label the run POST-HOC (prompt changed after outputs)",
    )
    ap.add_argument(
        "--cases",
        default=CASES_FILE,
        help="frozen case file in data/ai_corpus (default blinded_v1.yaml)",
    )
    args = ap.parse_args()
    settings = Settings()
    try:
        n = len(load_cases(cases_file=args.cases))
    except FrozenFileChanged as exc:
        raise SystemExit(f"Refused: {exc}") from exc
    if args.live:
        provider: AIProvider = live_provider(settings, n)
        out = run(provider, "LIVE", settings.gemini_model, args.out, args.posthoc, args.cases)
    else:
        out = run(NullProvider(), "NULL", None, args.out, args.posthoc, args.cases)
    print(f"\nWritten to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
