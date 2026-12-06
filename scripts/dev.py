"""Cross-platform task runner (replaces `make`, ADR-005). In PROJECT.md, `make X` means this.

Usage: python scripts/dev.py <command>
  setup | migrate | seed | users | trace | checklist | api | web | test | lint | check | gs1-sample
  eval (dev split; the held-out split is reserved for Phase 7) | test-pg (suite on PostgreSQL)
  demo-check (offline storyboard: 2 clean runs + 1 deliberate failure)
  demo-release (after seed: release the 7 Fr reference pouch so Line Check works; run on purpose)
"""

import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "apps" / "web"
NPM = "npm.cmd" if sys.platform == "win32" else "npm"
# ruff is scoped to code directories: it must never touch Markdown (CLAUDE.md §8).
CODE_DIRS = ["apps/api", "packages", "tests", "scripts", "migrations"]


def run(*args: str, cwd: Path = ROOT) -> None:
    print(f"$ {' '.join(args)}", flush=True)
    result = subprocess.run(args, cwd=cwd, check=False)  # noqa: S603  (fixed argument lists)
    if result.returncode != 0:
        sys.exit(result.returncode)


def setup() -> None:
    env, example = ROOT / ".env", ROOT / ".env.example"
    if not env.exists():
        shutil.copyfile(example, env)
        print("created .env from .env.example")
    run("uv", "sync")
    run(NPM, "install", cwd=WEB)
    seed()


def migrate() -> None:
    run("uv", "run", "alembic", "upgrade", "head")


def seed() -> None:
    """Validate data/ and (re)load the demo dataset. Keeps users; the append-only audit ledger
    records the reset as a DEMO_RESET event."""
    migrate()
    run("uv", "run", "python", "scripts/seed_demo.py", "--reset")


def demo_release() -> None:
    """Release the 7 Fr reference pouch so Line Check works on a fresh demo (run on purpose)."""
    run("uv", "run", "python", "scripts/demo_release.py")


def users() -> None:
    """Create demo accounts (engineer, ra, qa, auditor, operator); see scripts/demo_users.py."""
    migrate()
    run("uv", "run", "python", "scripts/demo_users.py")


def trace() -> None:
    """Gate G0 example: one element traced fact -> rule -> required output."""
    run(
        "uv",
        "run",
        "python",
        "scripts/trace_element.py",
        "--sku",
        "CVC-7020-20-3L",
        "--market",
        "US",
        "--pack",
        "shelf",
        "--element",
        "UDI_DI",
    )


def checklist() -> None:
    """Regenerate docs/citation-review.md from the rule files."""
    run("uv", "run", "python", "scripts/citation_checklist.py")


def api() -> None:
    run("uv", "run", "uvicorn", "labeltwin_api.main:app", "--reload", "--port", "8000")


def web() -> None:
    run(NPM, "run", "dev", cwd=WEB)


def test() -> None:
    run("uv", "run", "pytest")


def test_pg() -> None:
    """Full suite on a real local PostgreSQL (pip `pgserver`, dev-only; Phase 8)."""
    os.environ["LABELTWIN_TEST_DB"] = "postgres"
    run("uv", "run", "pytest")


def demo_check() -> None:
    """Rehearse the demo offline on throwaway databases (never touches labeltwin.db)."""
    run("uv", "run", "python", "scripts/demo_check.py")


def lint() -> None:
    run("uv", "run", "ruff", "check", *CODE_DIRS)
    run("uv", "run", "ruff", "format", "--check", *CODE_DIRS)
    run("uv", "run", "mypy")
    run(NPM, "run", "lint", cwd=WEB)


def check() -> None:
    lint()
    test()
    run(NPM, "run", "build", cwd=WEB)


def evaluate() -> None:
    """Benchmark harness on the dev split -> artifacts/evaluation/<run_id>/ (benchmark.md §7)."""
    run("uv", "run", "python", "scripts/run_evaluation.py", "--split", "dev")


def gs1_sample() -> None:
    """Write artifacts/gs1/sample.png for a manual scan with a phone app (optional check)."""
    run("uv", "run", "python", "scripts/gs1_sample.py")


COMMANDS: dict[str, Callable[[], None]] = {
    "setup": setup,
    "migrate": migrate,
    "seed": seed,
    "users": users,
    "demo-release": demo_release,
    "trace": trace,
    "checklist": checklist,
    "api": api,
    "web": web,
    "test": test,
    "test-pg": test_pg,
    "demo-check": demo_check,
    "lint": lint,
    "check": check,
    "gs1-sample": gs1_sample,
    "eval": evaluate,
}

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        sys.exit(2)
    COMMANDS[sys.argv[1]]()
