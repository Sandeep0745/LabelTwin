"""Run the evaluation harness for one split (benchmark.md §5-§7).

Usage: uv run python scripts/run_evaluation.py --split dev [--seed 20261122] [--t1-limit N]

Writes artifacts/evaluation/<run_id>/ and never overwrites.
run_id = <YYYYMMDD>-<commit>-<seed>-<split>; "+dirty.<HHMMSS>" after the commit marks a working
tree with uncommitted changes. The held-out split is reserved for Phase 7 (user decision,
22 Nov): this script refuses it unless --allow-heldout is given.
"""

import argparse
import json
import subprocess
import sys
from datetime import UTC, datetime

from labeltwin.evaluation.run import RunConfig, run
from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT


def git_info() -> tuple[str, bool]:
    def out(*args: str) -> str:
        cmd = ["git", *args]  # fixed argument list, no shell
        r = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)  # noqa: S603
        return r.stdout.strip()

    commit = out("rev-parse", "--short", "HEAD") or "nogit"
    return commit, bool(out("status", "--porcelain"))


T4_TESTS = ["tests/unit/test_governance.py", "tests/integration/test_governance_api.py"]


def run_t4() -> dict[str, object]:
    """T4 governance negatives = the Phase 4 suites, run now; counts only (stable across runs)."""
    import tempfile
    import xml.etree.ElementTree as ET  # noqa: S405  (our own pytest output)

    with tempfile.TemporaryDirectory() as tmp:
        xml_path = f"{tmp}/t4.xml"
        cmd = [sys.executable, "-m", "pytest", "-q", "-p", "no:warnings", f"--junitxml={xml_path}"]
        subprocess.run([*cmd, *T4_TESTS], cwd=REPO_ROOT, capture_output=True, check=False)  # noqa: S603
        root = ET.parse(xml_path).getroot()  # noqa: S314
    cases = list(root.iter("testcase"))
    failed = sorted(
        f"{c.get('classname')}::{c.get('name')}"
        for c in cases
        if c.find("failure") is not None or c.find("error") is not None
    )
    total = len(cases)
    return {
        "suites": T4_TESTS,
        "tests": total,
        "passed": total - len(failed),
        "failed": failed,
        "note": "The T4 suites test every gate condition, role, stale hash and ledger tamper "
        "(refusals) plus the positive paths they guard; passed = behaved as specified.",
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--split", choices=["dev", "heldout"], required=True)
    ap.add_argument("--seed", type=int, default=20261122)
    ap.add_argument("--t1-limit", type=int, default=None)
    ap.add_argument("--allow-heldout", action="store_true")
    ap.add_argument("--with-t4", action="store_true", help="also run the T4 governance suites")
    ap.add_argument(
        "--tag",
        default="",
        help="suffix for a deliberate rerun of the same commit, e.g. rerun2 or POSTHOC",
    )
    args = ap.parse_args()
    if args.split == "heldout" and not args.allow_heldout:
        print(
            "Refused: the held-out split is reserved for the Phase 7 measured run.", file=sys.stderr
        )
        return 2
    commit, dirty = git_info()
    now = datetime.now(UTC)
    # A dirty tree is not a reproducible commit: tag it and add the time so runs never collide.
    tag = f"+dirty.{now:%H%M%S}" if dirty else ""
    if args.tag and not args.tag.replace("-", "").isalnum():
        print("Refused: --tag may contain only letters, digits and '-'.", file=sys.stderr)
        return 2
    suffix = f"-{args.tag}" if args.tag else ""
    run_id = f"{now:%Y%m%d}-{commit}{tag}-{args.seed}-{args.split}{suffix}"
    out = REPO_ROOT / "artifacts" / "evaluation" / run_id
    info = {"run_id": run_id, "commit": commit, "dirty": dirty, "started_utc": now.isoformat()}
    extra = {"T4": run_t4()} if args.with_t4 else None
    summary = run(load_dataset(), RunConfig(args.split, args.seed, args.t1_limit), out, info, extra)
    print(json.dumps({"run_id": run_id, **summary}, indent=2))
    print(f"\nWritten to {out.relative_to(REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
