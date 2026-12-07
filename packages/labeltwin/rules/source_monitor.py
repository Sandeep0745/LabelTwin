"""Regulatory source monitoring: schedule, intake, de-duplication and a review queue (FR-48,
ADR-032 extension, 7 Dec 2026). Pure and offline: the caller supplies a candidate document (from
scripts/fetch_sources.py or a reviewer's download); this module never fetches.

Governance: intake only ever *queues* a candidate version for human review. It never edits a rule,
a cited snapshot or a label, and nothing here can activate a rule. A candidate whose cited clauses
changed is REVIEW_REQUIRED with the rules citing them named; a byte-identical candidate is a
DUPLICATE and is not saved again.
"""

import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Literal

from labeltwin.rules.source_recheck import (
    VERSIONS_DIR,
    RecheckReport,
    Snapshot,
    SnapshotError,
    cited_clauses,
    list_versions,
    load_snapshot,
    recheck,
    snapshot_from_doc,
)

MONITOR_VERSION = "source-monitor-0.1.0"
DEFAULT_INTERVAL_DAYS = 30

IntakeStatus = Literal["DUPLICATE", "QUEUED_FOR_REVIEW", "NO_CITED_CHANGE", "REJECTED"]


@dataclass(frozen=True)
class MonitoredSource:
    stem: str  # data/sources/<stem>.json
    interval_days: int = DEFAULT_INTERVAL_DAYS


def due(
    sources: Iterable[MonitoredSource], last_checked: Mapping[str, date], today: date
) -> list[str]:
    """Stems whose re-check is due: never checked, or checked at least interval_days ago."""
    out = []
    for s in sources:
        seen = last_checked.get(s.stem)
        if seen is None or today - seen >= timedelta(days=s.interval_days):
            out.append(s.stem)
    return out


@dataclass(frozen=True)
class IntakeResult:
    stem: str
    status: IntakeStatus
    detail: str
    saved_as: str | None = None
    report: RecheckReport | None = None

    @property
    def rules_to_review(self) -> dict[str, tuple[str, ...]]:
        return self.report.rules_to_review if self.report else {}

    def as_dict(self) -> dict[str, Any]:
        return {
            "stem": self.stem,
            "status": self.status,
            "detail": self.detail,
            "saved_as": self.saved_as,
            "rules_to_review": {k: list(v) for k, v in self.rules_to_review.items()},
            "verdict": self.report.verdict if self.report else None,
            "rule_activation": "never automatic: a reviewer must approve any rule change",
            "monitor_version": MONITOR_VERSION,
        }


def _known_hashes(sources_dir: Path, stem: str, cited: Snapshot) -> dict[str, str]:
    known = {cited.recorded_sha256: cited.name}
    for v in list_versions(sources_dir, stem):
        known.setdefault(v.recorded_sha256, v.name)
    return known


def intake(
    sources_dir: Path,
    stem: str,
    doc: Mapping[str, Any],
    refs: Iterable[tuple[str, str | None]],
    *,
    label: str = "FETCHED",
    save: bool = False,
) -> IntakeResult:
    """Validate a candidate version of data/sources/<stem>.json and queue it for review.

    refs: (rule key, evidence_ref) pairs, used to name the rules citing each changed clause.
    save: write the candidate into versions/<stem>/<as_of>-<label>.json (never overwrites)."""
    cited_path = sources_dir / f"{stem}.json"
    try:
        cited = load_snapshot(cited_path)
        cand = snapshot_from_doc(f"candidate-{label}", doc)
    except SnapshotError as exc:
        return IntakeResult(stem, "REJECTED", str(exc))
    if not cand.integrity_ok:
        return IntakeResult(
            stem,
            "REJECTED",
            f"candidate excerpts hash {cand.actual_sha256} does not match its recorded "
            f"{cand.recorded_sha256}",
        )
    if cand.source_id != cited.source_id:
        return IntakeResult(
            stem, "REJECTED", f"source_id {cand.source_id!r} is not {cited.source_id!r}"
        )
    known = _known_hashes(sources_dir, stem, cited)
    if cand.recorded_sha256 in known:
        return IntakeResult(
            stem, "DUPLICATE", f"same excerpts as {known[cand.recorded_sha256]}; not saved"
        )
    name = f"{cand.as_of}-{label}.json"
    report = recheck(cited, snapshot_from_doc(name, doc), cited_clauses(refs, cited_path.name))
    saved = None
    if save:
        target = sources_dir / VERSIONS_DIR / stem / name
        if target.exists():
            return IntakeResult(stem, "REJECTED", f"{target.name} exists; choose another label")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(dict(doc), indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n"
        )
        saved = target.name
    if report.verdict == "NO_CITED_CHANGE":
        return IntakeResult(
            stem, "NO_CITED_CHANGE", "no clause cited by a rule changed", saved, report
        )
    if report.verdict == "CANNOT_COMPARE":
        return IntakeResult(stem, "REJECTED", "the versions cannot be compared", saved, report)
    return IntakeResult(
        stem,
        "QUEUED_FOR_REVIEW",
        f"{len(report.rules_to_review)} rule(s) cite a changed clause; a reviewer decides",
        saved,
        report,
    )
