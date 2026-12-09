"""Timing study v2 (scorecard kit): the scorer on MADE-UP sessions, never study data."""

import csv
import importlib.util
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
import yaml

from labeltwin.evaluation.timing import expected_changes
from labeltwin.rules.loader import load_dataset
from labeltwin_api.config import REPO_ROOT

spec = importlib.util.spec_from_file_location(
    "timing_study", REPO_ROOT / "scripts" / "timing_study.py"
)
assert spec and spec.loader
ts = importlib.util.module_from_spec(spec)
sys.modules["timing_study"] = ts
spec.loader.exec_module(ts)

DS = load_dataset()
V2 = REPO_ROOT / "data" / "timing_study_v2"


@pytest.fixture(autouse=True)
def study() -> Iterator[None]:
    ts.use_study("v2")
    yield
    ts.use_study("v1")


def submission(task: str, method: str, *, wording: bool = True, drop: int = 0) -> dict[str, object]:
    event = ts.events(DS)[ts.TASKS[task]]
    labels = sorted(expected_changes(event).items())
    affected: dict[str, list[dict[str, str]]] = {}
    for vid, changes in labels[drop:]:
        affected[vid] = [
            {
                "action": a,
                "element": e,
                **({"requested_edit": "NB-DEMO-1111"} if wording and task == "D" else {}),
            }
            for a, e in sorted(changes)
        ]
    return {
        "reviewer": "R1",
        "task": task,
        "method": method,
        "release_decision": "HOLD",
        "affected": affected,
    }


def write(tmp: Path, rows: list[dict[str, str]], subs: dict[str, dict[str, object]]) -> Path:
    (tmp / "submissions").mkdir(parents=True)
    fields = (V2 / "timing_sheet.csv").read_text("utf-8").splitlines()[0].split(",")
    with (tmp / "timing_sheet.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fields)
        w.writeheader()
        w.writerows({f: r.get(f, "") for f in fields} for r in rows)
    for name, sub in subs.items():
        (tmp / "submissions" / name).write_text(yaml.safe_dump(sub), "utf-8")
    return tmp


def row(task: str, method: str, **extra: str) -> dict[str, str]:
    base = {
        "reviewer": "R1",
        "reviewer_role": "test",
        "labelling_experience": "none",
        "order": "1",
        "task": task,
        "method": method,
        "start": "09:00:00",
        "end": "09:30:00",
        "paused": "0",
        "completed": "yes",
        "minutes_impact": "5",
        "minutes_artwork": "15",
        "minutes_proofread": "10",
        "confidence": "4",
    }
    return {**base, **extra}


def test_the_shipped_sheet_is_the_balanced_crossover() -> None:
    rows = list(csv.DictReader((V2 / "timing_sheet.csv").read_text("utf-8").splitlines()))
    assert len(rows) == 8
    for task in "CD":
        methods = [r["method"] for r in rows if r["task"] == task]
        assert sorted(methods) == ["labeltwin", "labeltwin", "manual", "manual"]
    assert {(r["reviewer"], r["method"]) for r in rows} == {
        (f"R{i}", m) for i in range(1, 5) for m in ("manual", "labeltwin")
    }
    assert [r["order"] for r in rows if r["reviewer"] == "R1"] == ["1", "2"]


def test_a_perfect_session_scores_clean_and_a_missing_wording_is_counted(tmp_path: Path) -> None:
    data = write(
        tmp_path / "d",
        [row("D", "manual"), row("C", "labeltwin", order="2")],
        {
            "R1-D.yaml": submission("D", "manual", wording=False),
            "R1-C.yaml": submission("C", "labeltwin"),
        },
    )
    out = ts.score(DS, data, tmp_path / "out")
    text = (out / "results.md").read_text("utf-8")
    assert "Whole-cycle detail (study v2)" in text
    extras = yaml.safe_load((out / "extras.json").read_text("utf-8"))
    assert extras["R1-D"]["wording_errors"] == 24  # every label lacks the new number
    assert extras["R1-C"]["wording_errors"] is None  # nothing to word on Task C
    assert extras["R1-C"]["confidence"] == "4"


def test_wording_present_and_a_missed_label_are_scored_separately(tmp_path: Path) -> None:
    data = write(
        tmp_path / "d",
        [row("D", "labeltwin")],
        {"R1-D.yaml": submission("D", "labeltwin", drop=3)},
    )
    out = ts.score(DS, data, tmp_path / "out")
    extras = yaml.safe_load((out / "extras.json").read_text("utf-8"))
    assert extras["R1-D"]["wording_errors"] == 3  # the 3 labels that were missed carry no wording
    assert "| 21/24 |" in (out / "results.md").read_text("utf-8")


def test_status_asks_for_the_whole_cycle_fields_in_v2_only() -> None:
    missing = ts.status(V2)
    assert any("confidence" in m for m in missing) and any("minutes_artwork" in m for m in missing)
    ts.use_study("v1")
    assert not any("confidence" in m for m in ts.status(REPO_ROOT / "data" / "timing_study"))
    ts.use_study("v2")


def test_materials_include_the_rule_table_for_v2_but_not_v1() -> None:
    assert "rule_table.csv" in ts.materials(DS)
    ts.use_study("v1")
    assert "rule_table.csv" not in ts.materials(DS)
    ts.use_study("v2")
