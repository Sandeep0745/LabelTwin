"""Compare AI models on the ten layout wishes (scorecard phase 6, ADR-057).

Usage:
  uv run python scripts/compare_models.py                       # tables from saved runs, no network
  uv run python scripts/compare_models.py --live --models a,b --max-calls 30   # asks each model

With --live it runs `scripts/everyday_layouts.py --live` once per model (GEMINI_MODEL set for that
run; answers are saved, so a repeat run replays them and costs nothing). Without --live it only
reads the runs already in artifacts/evaluation. Every row carries the two baselines that need no AI:
the standard layout and the fixed search. A model that answers less than the fixed search is not
earning its place, and the table shows it.
"""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from labeltwin.rules.loader import DATA_DIR

EVAL = DATA_DIR.parent / "artifacts" / "evaluation"
OUT = DATA_DIR.parent / "artifacts" / "model_comparison"


def saved_runs() -> list[dict[str, Any]]:
    runs = []
    for f in sorted(EVAL.glob("*-everyday-layouts-*/result.json")):
        d = json.loads(f.read_text("utf-8"))
        d["_run"] = f.parent.name
        runs.append(d)
    return runs


def latest_by_model(runs: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """The newest run in which each model answered at least one wish."""
    best: dict[str, dict[str, Any]] = {}
    for d in runs:
        if d["wishes_without_a_model_answer"] == d["total"]:
            continue
        for model in d["models"]:
            key = f"{model} ({d['prompt_version']})"
            best[key] = d
    return best


def table(by_model: dict[str, dict[str, Any]], runs: list[dict[str, Any]]) -> str:
    rows = [
        "| Model (prompt) | Wishes | Standard layout | Fixed search | AI first try | AI final | "
        "No answer | Accepted layouts failing a second check | Run |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, d in sorted(by_model.items()):
        rows.append(
            f"| {name} | {d['total']} | {d['followed_by_standard_layout']} | "
            f"{d['followed_by_fixed_search']} | {d['followed_by_ai_after_first_try']} | "
            f"{d['followed_by_ai']} | {d['wishes_without_a_model_answer']} | "
            f"{d['accepted_ai_layouts_that_fail_a_second_check']} | {d['_run']} |"
        )
    if not by_model:
        rows.append(f"| (no model has answered yet; {len(runs)} runs saved) | | | | | | | | |")
    return "\n".join(rows)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="ask the models (network, uses quota)")
    ap.add_argument("--models", default="", help="comma-separated model names for --live")
    ap.add_argument("--max-calls", type=int, default=30, help="per model")
    args = ap.parse_args()
    if args.live:
        names = [m.strip() for m in args.models.split(",") if m.strip()]
        if not names:
            print("--live needs --models")
            return 2
        for model in names:
            print(f"--- {model}", flush=True)
            code = subprocess.call(  # noqa: S603 - our own interpreter and script
                [
                    sys.executable,
                    "scripts/everyday_layouts.py",
                    "--live",
                    "--max-calls",
                    str(args.max_calls),
                ],
                env={**os.environ, "GEMINI_MODEL": model},
            )
            print(f"exit {code} (1 = a call failed; run again to continue, answers are saved)")
    runs = saved_runs()
    md = "# Models on the ten layout wishes\n\n" + table(latest_by_model(runs), runs) + "\n"
    OUT.mkdir(parents=True, exist_ok=True)
    out = Path(OUT / "comparison.md")
    out.write_text(md, encoding="utf-8", newline="\n")
    print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
