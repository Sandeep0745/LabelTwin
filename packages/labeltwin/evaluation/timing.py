"""Reviewer timing study (review fix 6): score each session against the frozen answer key.

Two reviewers each do one change task by hand and one with LabelTwin, in crossed order. A session
yields a submission (which labels are affected, what must change on each, a release decision) and
a timing row. The correct answer for each task is the frozen, hand-written answer key
(`data/oracle_manifests/change_events_v1.yaml`), never LabelTwin's output.

Pure: no network, no database, no clock.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from labeltwin.evaluation.oracle import OracleEvent

ACTIONS = ("add", "remove", "update")
DECISIONS = ("HOLD", "RELEASE")
METHODS = ("manual", "labeltwin")
Change = tuple[str, str]  # (action, element key)


def expected_changes(event: OracleEvent) -> dict[str, set[Change]]:
    """Per affected label, the element changes the answer key implies."""
    out: dict[str, set[Change]] = {}
    for vid, e in event.expected.items():
        if not e["listed"]:
            continue
        out[vid] = (
            {("add", k) for k in e["created"]}
            | {("remove", k) for k in e["retired"]}
            | {("update", k) for k in [*e["value_changed"], *e["justification_changed"]]}
        )
    return out


class SubmissionError(ValueError):
    pass


def parse_submission(raw: Mapping[str, Any], variants: Iterable[str]) -> dict[str, Any]:
    """Validate a typed-up submission; every problem names the field."""
    known = set(variants)
    problems = []
    for f in ("reviewer", "task", "method", "release_decision"):
        if not raw.get(f):
            problems.append(f"'{f}' is required")
    if raw.get("method") not in METHODS:
        problems.append(f"method must be one of {METHODS}")
    if raw.get("release_decision") not in DECISIONS:
        problems.append(f"release_decision must be one of {DECISIONS}")
    affected: dict[str, set[Change]] = {}
    for vid, changes in (raw.get("affected") or {}).items():
        if vid not in known:
            problems.append(f"unknown label {vid!r} (use the IDs in label_register.csv)")
            continue
        items: set[Change] = set()
        for c in changes or []:
            if not isinstance(c, Mapping) or c.get("action") not in ACTIONS or not c.get("element"):
                problems.append(f"{vid}: each change needs action {ACTIONS} and element")
                continue
            items.add((str(c["action"]), str(c["element"])))
        affected[vid] = items
    if problems:
        raise SubmissionError("; ".join(problems))
    return {**raw, "affected": affected}


@dataclass(frozen=True)
class SessionScore:
    reviewer: str
    task: str
    method: str
    order: int
    minutes: float | None
    completed: bool
    labels_expected: int
    labels_correct: int
    missed: tuple[str, ...]
    extra: tuple[str, ...]
    corrections_required: int
    release_decision: str
    release_correct: bool
    # Every label where the submission and the key differ: {label, submitted, expected}
    disagreements: tuple[dict[str, Any], ...] = ()

    def as_dict(self) -> dict[str, Any]:
        d = dict(vars(self))
        d["missed"], d["extra"] = list(self.missed), list(self.extra)
        d["disagreements"] = list(self.disagreements)
        return d


def _fmt(changes: set[Change]) -> list[str]:
    return [f"{a} {e}" for a, e in sorted(changes)]


def minutes(start: str, end: str, paused: float = 0.0) -> float:
    """Elapsed minutes between two HH:MM:SS clock times on the same day, minus pauses."""
    fmt = "%H:%M:%S"
    delta = datetime.strptime(end, fmt) - datetime.strptime(start, fmt)
    if delta.total_seconds() <= 0:
        raise ValueError(f"end {end} is not after start {start}")
    return round(delta.total_seconds() / 60 - paused, 1)


def score_session(
    event: OracleEvent, submission: Mapping[str, Any], timing: Mapping[str, Any]
) -> SessionScore:
    """corrections_required = every element change a second reviewer would have to fix: all
    changes on missed labels, every wrong or missing change on found labels, and all changes on
    labels flagged by mistake."""
    exp = expected_changes(event)
    got: Mapping[str, set[Change]] = submission["affected"]
    found = set(exp) & set(got)
    missed = sorted(set(exp) - set(got))
    extra = sorted(set(got) - set(exp))
    corrections = (
        sum(len(exp[v]) for v in missed)
        + sum(len(exp[v] ^ got[v]) for v in found)
        + sum(max(1, len(got[v])) for v in extra)
    )
    disagreements = tuple(
        {"label": v, "submitted": _fmt(got.get(v, set())), "expected": _fmt(exp.get(v, set()))}
        for v in sorted(set(exp) | set(got))
        if exp.get(v, set()) != got.get(v, set())
    )
    decision = submission["release_decision"]
    completed = str(timing.get("completed", "yes")).lower() == "yes"
    mins = None
    if timing.get("start") and timing.get("end"):
        mins = minutes(str(timing["start"]), str(timing["end"]), float(timing.get("paused") or 0))
    return SessionScore(
        reviewer=str(submission["reviewer"]),
        task=str(submission["task"]),
        method=str(submission["method"]),
        order=int(timing.get("order") or 0),
        minutes=mins,
        completed=completed,
        labels_expected=len(exp),
        labels_correct=len(found),
        missed=tuple(missed),
        extra=tuple(extra),
        corrections_required=corrections,
        release_decision=decision,
        release_correct=decision == ("HOLD" if exp else "RELEASE"),
        disagreements=disagreements,
    )
