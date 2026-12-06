"""Review fix 6: timing-study materials and scoring. Submissions here are TEST INPUTS written in
this file to exercise the scorer; no real session data is involved."""

import csv
import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from labeltwin.evaluation.timing import (
    SubmissionError,
    expected_changes,
    minutes,
    parse_submission,
    score_session,
)
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import timing_study as ts  # noqa: E402

US_LABELS = [
    f"CVC-7020-{s}:{p}:US-en"
    for s in ("15-1L", "15-3L", "20-1L", "20-3L")
    for p in ("unit", "shelf")
]


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load_dataset()


@pytest.fixture(scope="module")
def variants(ds: Dataset) -> list[str]:
    return list(ts.baseline_label_states(ds))


def sub(
    task: str,
    method: str,
    affected: dict[str, list[tuple[str, str]]],
    decision: str = "HOLD",
    reviewer: str = "R1",
) -> dict[str, Any]:
    return {
        "reviewer": reviewer,
        "task": task,
        "method": method,
        "release_decision": decision,
        "affected": {
            vid: [{"action": a, "element": e} for a, e in ch] for vid, ch in affected.items()
        },
    }


def test_tasks_come_from_the_frozen_answer_key(ds: Dataset) -> None:
    ev = ts.events(ds)
    a, b = expected_changes(ev[ts.TASKS["A"]]), expected_changes(ev[ts.TASKS["B"]])
    assert sorted(a) == sorted(US_LABELS) and sorted(b) == sorted(US_LABELS)
    assert all(ch == {("remove", "RX_STATEMENT")} for ch in a.values())
    assert all(ch == {("update", "MANUFACTURER_ADDRESS")} for ch in b.values())


def test_materials_show_the_hand_written_labels(ds: Dataset) -> None:
    files = ts.materials(ds)
    rows = list(csv.DictReader(files["label_register.csv"].splitlines()))
    assert len({r["label_id"] for r in rows}) == 32
    rx = [r for r in rows if r["label_id"] == US_LABELS[1] and r["element"] == "RX_STATEMENT"]
    assert rx and rx[0]["printed_today"].startswith("[phrase RX_ONLY]")
    facts = list(csv.DictReader(files["product_facts.csv"].splitlines()))
    assert {
        "sku": "CVC-7020-15-1L",
        "pack_level": "unit",
        "fact": "approved_gtin",
        "value": "00614141702015",
    } in facts
    assert "ANSWER KEY" in ts.answers(ds) and "facilitator only" in ts.answers(ds)


def test_perfect_session(ds: Dataset, variants: list[str]) -> None:
    ev = ts.events(ds)[ts.TASKS["A"]]
    s = parse_submission(
        sub("A", "manual", {v: [("remove", "RX_STATEMENT")] for v in US_LABELS}), variants
    )
    score = score_session(ev, s, {"order": 1, "start": "10:00:00", "end": "10:17:30"})
    assert (score.labels_correct, score.labels_expected) == (8, 8)
    assert score.missed == () and score.extra == () and score.corrections_required == 0
    assert score.release_correct and score.minutes == 17.5 and score.completed


def test_imperfect_session_counts_every_correction(ds: Dataset, variants: list[str]) -> None:
    """2 labels missed (1 change each), 1 found label with the wrong action (2 corrections: the
    wrong one out, the right one in), 1 EU label flagged by mistake (1), wrong release decision."""
    ev = ts.events(ds)[ts.TASKS["B"]]
    affected = {v: [("update", "MANUFACTURER_ADDRESS")] for v in US_LABELS[2:]}
    affected[US_LABELS[2]] = [("add", "MANUFACTURER_ADDRESS")]
    affected["CVC-7020-15-1L:unit:EU-en"] = [("add", "MANUFACTURER_ADDRESS")]
    s = parse_submission(sub("B", "labeltwin", affected, decision="RELEASE"), variants)
    score = score_session(
        ev, s, {"order": 2, "start": "11:00:00", "end": "11:45:00", "paused": 2, "completed": "no"}
    )
    assert score.labels_correct == 6 and len(score.missed) == 2
    assert score.extra == ("CVC-7020-15-1L:unit:EU-en",)
    assert score.corrections_required == 2 + 2 + 1
    assert not score.release_correct and score.minutes == 43.0 and not score.completed


@pytest.mark.parametrize(
    "mutate,message",
    [
        (lambda d: d["affected"].update({"NOT-A-LABEL": []}), "unknown label"),
        (
            lambda d: d["affected"][US_LABELS[0]].append({"action": "move", "element": "X"}),
            "action",
        ),
        (lambda d: d.update(release_decision="MAYBE"), "release_decision"),
        (lambda d: d.update(method="both"), "method"),
    ],
)
def test_bad_submissions_are_refused(variants: list[str], mutate: Any, message: str) -> None:
    d = sub("A", "manual", {US_LABELS[0]: [("remove", "RX_STATEMENT")]})
    mutate(d)
    with pytest.raises(SubmissionError, match=message):
        parse_submission(d, variants)


def test_minutes_refuses_end_before_start() -> None:
    with pytest.raises(ValueError, match="not after"):
        minutes("10:00:00", "09:59:00")


def test_repo_sheet_is_the_crossover_and_template_parses(variants: list[str]) -> None:
    rows = list(csv.DictReader((ts.DATA / "timing_sheet.csv").read_text("utf-8").splitlines()))
    plan = {(r["reviewer"], r["task"]): r["method"] for r in rows}
    assert plan == {
        ("R1", "A"): "manual",
        ("R1", "B"): "labeltwin",
        ("R2", "A"): "labeltwin",
        ("R2", "B"): "manual",
    }
    template = yaml.safe_load((ts.DATA / "submissions" / "TEMPLATE.yaml").read_text("utf-8"))
    parse_submission(template, variants)


# The planned (empty) timing sheet as committed before any session; the real sheet in
# data/timing_study/ now holds the study's sessions, so the test keeps its own blank copy.
BLANK_SHEET = (
    "reviewer,reviewer_role,labelling_experience,order,task,method,start,end,paused,completed,notes\n"
    "R1,,,1,A,manual,,,0,,\n"
    "R1,,,2,B,labeltwin,,,0,,\n"
    "R2,,,1,A,labeltwin,,,0,,\n"
    "R2,,,2,B,manual,,,0,,\n"
)
R1_A_FILLED = ",student,none,1,A,manual,10:00:00,10:20:00,0,yes,"


def test_score_command_writes_all_four_sessions(ds: Dataset, tmp_path: Path) -> None:
    data = tmp_path / "data"
    (data / "submissions").mkdir(parents=True)
    (data / "timing_sheet.csv").write_text(
        BLANK_SHEET.replace(",,,1,A,manual,,,0,,", R1_A_FILLED),
        "utf-8",
    )
    out_root = tmp_path / "out"
    with pytest.raises(SystemExit, match="Nothing to score"):
        ts.score(ds, data, out_root)
    missing = ts.status(data)
    assert "R1 task A (manual): timing sheet 'start'" not in missing  # filled above
    assert "R1 task B (labeltwin): timing sheet 'start'" in missing
    assert any(m.startswith("R2 task B (manual): submission form") for m in missing)
    # One session only: it is scored, the other three are listed as not collected.
    d = sub("A", "manual", {v: [("remove", "RX_STATEMENT")] for v in US_LABELS[:7]}, reviewer="R1")
    d["affected"]["CVC-7020-15-1L:unit:EU-en"] = [{"action": "remove", "element": "RX_STATEMENT"}]
    (data / "submissions" / "R1-A.yaml").write_text(yaml.safe_dump(d), "utf-8")
    table = (ts.score(ds, data, out_root) / "results.md").read_text("utf-8")
    assert "| 20.0 | 7/8 | 1 | 1 |" in table and "HOLD (matches key)" in table
    assert table.count("not collected") == 3
    assert f"`{US_LABELS[7]}`: submitted nothing; key expects remove RX_STATEMENT" in table
    eu = "`CVC-7020-15-1L:unit:EU-en`: submitted remove RX_STATEMENT; key expects no change"
    assert eu in table
    for (r, t), m in {
        ("R1", "A"): "manual",
        ("R1", "B"): "labeltwin",
        ("R2", "A"): "labeltwin",
        ("R2", "B"): "manual",
    }.items():
        element = ("remove", "RX_STATEMENT") if t == "A" else ("update", "MANUFACTURER_ADDRESS")
        d = sub(t, m, {v: [element] for v in US_LABELS}, reviewer=r)
        (data / "submissions" / f"{r}-{t}.yaml").write_text(yaml.safe_dump(d), "utf-8")
    table = (ts.score(ds, data, out_root) / "results.md").read_text("utf-8")
    assert table.count("| R1 (") == 2 and table.count("| R2 ") == 2
    assert "| 20.0 | 8/8 | 0 | 0 | 0 | HOLD (matches key) |" in table
    assert "not collected" not in table and "ASSUMPTION" in table and "REHEARSAL" not in table


def test_rehearsal_is_labelled_and_kept_apart(ds: Dataset, tmp_path: Path) -> None:
    rows = [
        "Evidence type,Placeholder,Order,Task,Scripted method,Label ID,Action,Element,"
        "Requested edit,Decision"
    ]
    plan = [
        ("Person One", "1", "A", "Register lookup"),
        ("Person One", "2", "B", "LabelTwin engine"),
        ("Person Two", "1", "A", "LabelTwin engine"),
        ("Person Two", "2", "B", "Register lookup"),
    ]
    for name, order, task, method in plan:
        act, el = ("remove", "RX_STATEMENT") if task == "A" else ("update", "MANUFACTURER_ADDRESS")
        rows += [
            f"Human rehearsal only,{name},{order},{task},{method},{v},{act},{el},x,HOLD"
            for v in US_LABELS
        ]
    src = tmp_path / "rehearsal.csv"
    src.write_text("\n".join(rows) + "\n", "utf-8")
    mins = {("R1", "A"): 15, ("R1", "B"): 22, ("R2", "A"): 21, ("R2", "B"): 16}
    out = ts.rehearsal(src, mins, tmp_path / "rehearsals" / "timing-x")
    table = (out / "results.md").read_text("utf-8")
    assert "REHEARSAL, NOT STUDY DATA" in table
    assert "| R1 (rehearsal placeholder) | 1 | A | manual | 15.0 | 8/8 |" in table
    assert "| R2 (rehearsal placeholder) | 2 | B | manual | 16.0 | 8/8 |" in table
    assert "Person" not in table  # names never reach the report
    assert "R2-B" in (tmp_path / "rehearsals" / "timing-x" / "SOURCE.json").read_text("utf-8")
