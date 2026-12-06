"""Benchmark runs, read-only (PROJECT.md §6.1 `GET /benchmarks/{run_id}`; FR-75 dashboard).

Serves the committed run folders under ARTIFACT_DIR/evaluation exactly as the harness wrote them.
Every request re-checks the run's manifest.sha256, so a tampered or partial folder is reported,
never silently shown. Each run is labelled with what kind of evidence it is, from its run ID:
pre-registered, reproducibility rerun, POST-HOC, later held-out run, or dev self-test (never a
result). A run counts as pre-registered only if it is clean, from a git commit, and its frozen
inputs match the pre-registration file; any other untagged held-out run is a LATER_RUN.
Reads only; open like the other GET endpoints (synthetic data, ADR-017 d).
"""

import hashlib
import json
import re
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends

from labeltwin_api.config import REPO_ROOT, Settings, get_settings
from labeltwin_api.routes.errors import ApiError, not_found

router = APIRouter(prefix="/api/v1", tags=["benchmarks"])

RUN_ID = re.compile(
    r"^(?P<date>\d{8})-(?P<commit>[0-9a-f]{7,40}|nogit)(?P<dirty>\+dirty(?:\.\d{6})?)?"
    r"-(?P<seed>\d+)-(?P<split>dev|heldout)(?:-(?P<tag>[A-Za-z0-9-]{1,40}))?$"
)
KINDS = {
    "PRE_REGISTERED": "Pre-registered measured run: the headline result",
    "REPRODUCIBILITY_RERUN": "Reproducibility rerun of the same commit (must match byte for byte)",
    "POST_HOC": "POST-HOC: run after the results were known; not pre-registered",
    "LATER_RUN": "Held-out run on code or inputs after the pre-registration: reported separately",
    "DEV_SELF_TEST": "Dev self-test: a harness check on the dev split, not a result",
    "OTHER": "Unclassified run",
}


def evaluation_dir(settings: Annotated[Settings, Depends(get_settings)]) -> Path:
    base = Path(settings.artifact_dir)
    return (base if base.is_absolute() else REPO_ROOT / base) / "evaluation"


EvalDir = Annotated[Path, Depends(evaluation_dir)]
PREREGISTRATION = REPO_ROOT / "data" / "oracle_manifests" / "PREREGISTRATION_phase7.json"


def _matches_preregistration(run: Path) -> bool:
    """The run's frozen data hash equals the one pinned before the first held-out run."""
    prereg = _read_json(PREREGISTRATION) or {}
    frozen = _read_json(run / "frozen_manifest.json") or {}
    pinned = (prereg.get("inputs") or {}).get("data_files")
    used = (frozen.get("inputs") or {}).get("data_files")
    return pinned is not None and used == pinned


def _kind(m: re.Match[str], run: Path) -> str:
    tag = m["tag"] or ""
    if m["split"] == "dev":
        return "DEV_SELF_TEST"
    if "POSTHOC" in tag.upper():
        return "POST_HOC"
    if tag.lower().startswith("rerun"):
        return "REPRODUCIBILITY_RERUN"
    if not tag:
        clean = not m["dirty"] and m["commit"] != "nogit"
        return "PRE_REGISTERED" if clean and _matches_preregistration(run) else "LATER_RUN"
    return "OTHER"


def _read_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def _run_dir(root: Path, run_id: str) -> tuple[Path, re.Match[str]]:
    m = RUN_ID.fullmatch(run_id)
    if m is None:
        raise ApiError(400, "BAD_RUN_ID", "not a run ID (see benchmark.md §7 for the format)")
    path = root / run_id
    # The pattern already excludes separators and '..'; checking the parent is belt and braces.
    if path.resolve().parent != root.resolve() or not (path / "manifest.sha256").is_file():
        raise not_found("benchmark run", run_id)
    return path, m


def _manifest(run: Path) -> dict[str, Any]:
    listed: dict[str, str] = {}
    for line in (run / "manifest.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = line.split("  ", 1)
        listed[name] = digest.removeprefix("sha256:")
    on_disk = {p.relative_to(run).as_posix() for p in run.rglob("*") if p.is_file()} - {
        "manifest.sha256"
    }
    mismatched = sorted(
        name
        for name, digest in listed.items()
        if not (run / name).is_file()
        or hashlib.sha256((run / name).read_bytes()).hexdigest() != digest
    )
    unlisted = sorted(on_disk - set(listed))
    return {
        "files": len(listed),
        "verified": not mismatched and not unlisted,
        "mismatched": mismatched,
        "unlisted": unlisted,
    }


def _header(run_id: str, m: re.Match[str], run: Path) -> dict[str, Any]:
    info = _read_json(run / "run_info.json") or {}
    kind = _kind(m, run)
    return {
        "run_id": run_id,
        "kind": kind,
        "kind_label": KINDS[kind],
        "split": m["split"],
        "seed": int(m["seed"]),
        "commit": info.get("commit", m["commit"]),
        "dirty": bool(info.get("dirty", m["dirty"])),
        "started_utc": info.get("started_utc"),
        "tag": m["tag"],
    }


@router.get("/benchmarks")
def list_runs(root: EvalDir) -> list[dict[str, Any]]:
    """Every run folder, oldest first by start time (no manifest check here: it hashes files)."""
    if not root.is_dir():
        return []
    out = []
    for p in sorted(root.iterdir()):
        m = RUN_ID.fullmatch(p.name)
        if p.is_dir() and m and (p / "manifest.sha256").is_file():
            out.append(_header(p.name, m, p))
    return sorted(out, key=lambda r: (r["started_utc"] or "", r["run_id"]))


@router.get("/benchmarks/{run_id}")
def get_run(run_id: str, root: EvalDir) -> dict[str, Any]:
    run, m = _run_dir(root, run_id)
    return {
        **_header(run_id, m, run),
        "manifest": _manifest(run),
        "summary": _read_json(run / "ci_summary.json"),
        "cluster_ci": _read_json(run / "cluster_ci.json"),  # POST-HOC runs only
        "frozen_manifest": _read_json(run / "frozen_manifest.json"),
    }
