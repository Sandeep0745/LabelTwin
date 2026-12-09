"""The completed Timing Study v2 sheets (data/timing_study_v2/completed): the scorer reproduces the
supplied results, the cost model reads the measured steps, and the provenance stays on record."""

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest
import yaml

from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import cost_model as cm  # noqa: E402

COMPLETED = REPO_ROOT / "data" / "timing_study_v2" / "completed"


def load(name: str, path: Path):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


scorer = load(
    "calculate_results", REPO_ROOT / "docs" / "timing-study-v2" / "kit" / "calculate_results.py"
)
kit = load("timing_kit", REPO_ROOT / "scripts" / "timing_kit.py")


def test_the_scorer_reproduces_the_supplied_results_session_by_session(tmp_path: Path) -> None:
    key = kit.answer_key(kit.load_timing_study())
    shutil.copytree(COMPLETED, tmp_path / "testers")  # the scorer wants testers/R*/session-*
    sessions = {(s["reviewer"], s["session"]): s for s in scorer.collect(tmp_path, key)}
    supplied = json.loads(next((COMPLETED / "results").glob("*.json")).read_text("utf-8"))
    assert len(sessions) == len(supplied) == 8
    for old in supplied:
        new = sessions[(old["reviewer"], old["session"])]
        for field in (
            "task", "method", "minutes", "labels_found", "labels_missed", "element_errors",
            "wording_errors", "decision", "confidence", "sus", "complete",
        ):  # fmt: skip
            assert new[field] == old[field], (old["reviewer"], old["session"], field)


def test_medians_by_method_are_the_ones_reported() -> None:
    v2 = cm.v2_steps()
    assert v2 is not None and v2["sessions"] == {"manual": 4, "labeltwin": 4}
    assert v2["manual"] == {"impact": 0.479, "artwork": 0.75, "proofread": 0.375}
    assert v2["labeltwin"] == {"impact": 0.125, "artwork": 0.302, "proofread": 0.177}


def test_the_cost_model_uses_measured_steps_and_keeps_the_redraw_an_assumption() -> None:
    a = yaml.safe_load(cm.ASSUMPTIONS.read_text(encoding="utf-8"))
    base = {
        "labels_per_change": 10, "machine_s_per_label": 0.72, "impact_manual": 1.5,
        "impact_tool": 1.5,
        "proofread_manual": 2.0, "manual_catch": 0.75, "tool_catch": 1.0,
    }  # fmt: skip
    old = cm.model(a, base, "base")
    new = cm.model(a, {**base, "v2": cm.v2_steps()}, "base")
    m, t = new["per_label_min"]["manual"], new["per_label_min"]["tool"]
    assert m["impact"] == 0.479 and t["impact"] == 0.125  # measured, replacing 1.5 and 1.5
    assert m["artwork"] == pytest.approx(
        0.75 + 20
    )  # measured redline + the ASSUMED redraw (base 20)
    assert t["artwork"] == 0.302 and t["proofread"] == 0.177
    assert m["approval"] == t["approval"] == 6  # approval stays an assumption, equal in both arms
    assert old["per_label_min"]["manual"]["artwork"] == 20  # without the sessions: the old model
    low = cm.model(a, {**base, "v2": cm.v2_steps()}, "low")
    assert low["time_saved_pct"] <= new["time_saved_pct"]  # least favourable stays least favourable


def test_without_the_sessions_the_model_falls_back(tmp_path: Path) -> None:
    assert cm.v2_steps(tmp_path) is None
    (tmp_path / "R1" / "session-1").mkdir(parents=True)
    (tmp_path / "R1" / "session-1" / "timing-sheet.csv").write_text(
        "method,completed,start,impact_done_at,artwork_done_at,proofread_done_at\n"
        "manual,no,09:00:00,09:05:00,09:10:00,09:15:00\n",
        "utf-8",
    )
    assert cm.v2_steps(tmp_path) is None  # one unfinished session by one method is not enough


def test_the_provenance_limits_stay_on_record() -> None:
    text = (COMPLETED / "PROVENANCE.md").read_text("utf-8")
    for must in ("states", "cannot verify", "one step", "facilitator", "n = 4"):
        assert must in text


def test_the_report_is_exactly_what_the_sheets_and_the_scorer_give() -> None:
    report = load("timing_v2_report", REPO_ROOT / "scripts" / "timing_v2_report.py")
    text = report.build()
    assert text == (REPO_ROOT / "docs" / "timing-study-v2" / "RESULTS-REPORT.md").read_text("utf-8")
    assert "62% less time" in text and "4 of 4 testers were faster" in text
    assert "0 of 4, with LabelTwin 3 of 4" in text  # sessions with no error at all
