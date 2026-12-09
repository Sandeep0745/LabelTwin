"""Scorecard phase 1: the cycle-time counter and the cost model. The measured inputs are read from
the committed study files; the model arithmetic is checked on hand-made inputs."""

import sys
from pathlib import Path
from typing import Any

import pytest
import yaml

from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import cost_model as cm  # noqa: E402
import cycle_time as ct  # noqa: E402


def test_all_frozen_change_events_are_measured() -> None:
    ids = [e["id"] for e in ct.load_events()]
    assert len(ids) == 22 and ids[0] == "CE-01" and len(set(ids)) == 22


def test_element_changes_count_only_what_the_change_causes() -> None:
    affected = [
        {
            "variant_id": "v1",
            "created": ["A", "B"],
            "retired": ["C"],
            "value_changed": [],
            "justification_changed": ["D"],
            "closure_after": {"UNMET": ["A", "B"]},  # not counted: same items again
            "pre_existing": [["ORPHAN_REVIEW", "X"]],  # not counted: not caused by the change
        }
    ]
    assert ct.element_changes(affected) == 4


def test_timing_study_minutes_per_label_come_from_the_sheet() -> None:
    m = cm.timing_study()
    # v1 sheet: manual 12 and 12 min, tool 11 and 13 min, 8 labels per task.
    assert m == {"manual": 1.5, "labeltwin": 1.5}


def test_outside_readers_are_read_from_the_scored_results() -> None:
    r = cm.readers()
    assert r["n_readers"] == 4
    assert r["minutes"] == [26, 35, 24, 22]
    assert r["manual_found"] == "23/32"
    assert r["min_per_label"] == pytest.approx(107 / 4 / 12, abs=1e-3)
    assert r["tool_catch"] == 1.0  # 7 found + 1 sent to review out of 8: none passed silently


def _measured() -> dict[str, Any]:
    return {
        "labels_per_change": 10,
        "machine_s_per_label": 60,
        "impact_manual": 1.5,
        "impact_tool": 1.5,
        "proofread_manual": 2.0,
        "manual_catch": 0.75,
        "tool_catch": 1.0,
    }


def test_model_arithmetic_on_known_inputs() -> None:
    a = yaml.safe_load(cm.ASSUMPTIONS.read_text(encoding="utf-8"))
    r = cm.model(a, _measured(), "base")
    # manual per label: 1.5 + 20 + 2 + 6 = 29.5 min; tool: 1.5 + (2 + 1) + 0.5 + 6 = 11 min
    assert sum(r["per_label_min"]["manual"].values()) == pytest.approx(29.5)
    assert sum(r["per_label_min"]["tool"].values()) == pytest.approx(11.0)
    assert r["hours_per_change"] == {"manual": round(295 / 60, 2), "tool": round(110 / 60, 2)}
    assert r["time_saved_pct"] == round(100 * (1 - 11 / 29.5), 1)
    # 1 fault per change, 50 changes: manual misses 25 %, the tool none.
    assert r["escaped_faults_per_year"] == {"manual": 12.5, "tool": 0.0}


def test_low_scenario_is_never_better_for_the_tool_than_base() -> None:
    a = yaml.safe_load(cm.ASSUMPTIONS.read_text(encoding="utf-8"))
    low, base = cm.model(a, _measured(), "low"), cm.model(a, _measured(), "base")
    assert low["time_saved_pct"] <= base["time_saved_pct"]


def test_every_assumption_is_labelled() -> None:
    a = yaml.safe_load(cm.ASSUMPTIONS.read_text(encoding="utf-8"))

    def walk(node: Any) -> list[dict[str, Any]]:
        if isinstance(node, dict):
            found = [node] if "basis" in node else []
            return found + [x for v in node.values() for x in walk(v)]
        return []

    leaves = walk(a)
    assert leaves and all(n["basis"] in {"MEASURED", "ASSUMPTION"} for n in leaves)
    for n in leaves:
        if n["basis"] == "ASSUMPTION":
            assert {"low", "base", "high"} <= set(n)
        else:
            assert "source" in n


def test_cost_model_report_runs_on_a_small_cycle_run(tmp_path: Path) -> None:
    run = tmp_path / "cycle" / "20260101-000000"
    run.mkdir(parents=True)
    events = [
        {"event": "CE-01", "labels_affected": 8, "labels_drafted": 8},
        {"event": "CE-08", "labels_affected": 24, "stopped_at": "commit: WORDING_MISSING"},
    ]
    meta = {"totals": {"seconds_per_label": 1.2}}
    (run / "results.json").write_text(
        __import__("json").dumps({"meta": meta, "events": events}), encoding="utf-8"
    )
    c = cm.cycle(run)
    assert c["labels_per_change"] == 16 and c["events_completed"] == 1
    assert c["events_stopped"] == [("CE-08", "commit: WORDING_MISSING")]
