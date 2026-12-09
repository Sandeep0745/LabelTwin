"""Timing study v2 testing kit: the folders are balanced, comparable, free of answers and blank,
and the scorer calculates from made-up sessions in a temporary folder (never study data)."""

import csv
import importlib.util
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

import pytest

from labeltwin_api.config import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "timing_kit.py"
SCORER = REPO_ROOT / "docs" / "timing-study-v2" / "kit" / "calculate_results.py"


def load(name: str, path: Path):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


kit_mod = load("timing_kit", SCRIPT)
scorer = load("calculate_results", SCORER)


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("kit")
    kit_mod.make_zip(kit_mod.build(out))
    return out


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def test_four_testers_two_sessions_balanced_crossover(built: Path) -> None:
    kit = built / kit_mod.KIT
    seen = []
    for r in ("R1", "R2", "R3", "R4"):
        mine = []
        for s in ("session-1", "session-2"):
            row = rows(kit / "testers" / r / s / "timing-sheet.csv")[0]
            mine.append((row["task"], row["method"], row["order"]))
            seen.append((row["task"], row["method"]))
        assert {m for _, m, _ in mine} == {"manual", "labeltwin"}  # each reviewer uses both methods
        assert {t for t, _, _ in mine} == {"C", "D"}  # and both tasks
        assert [o for _, _, o in mine] == ["1", "2"]
    assert Counter(seen) == {(t, m): 2 for t in "CD" for m in ("manual", "labeltwin")}
    firsts = [
        rows(kit / "testers" / r / "session-1" / "timing-sheet.csv")[0]["method"]
        for r in ("R1", "R2", "R3", "R4")
    ]
    assert Counter(firsts) == {"manual": 2, "labeltwin": 2}  # order of methods balanced too


def test_both_methods_get_the_same_inputs_and_hand_back_the_same_things(built: Path) -> None:
    kit = built / kit_mod.KIT / "testers"
    materials = {
        r: {f.name: f.read_bytes() for f in (kit / r / "materials").iterdir()}
        for r in ("R1", "R2", "R3", "R4")
    }
    assert all(m == materials["R1"] for m in materials.values())
    assert {
        "label_register.csv",
        "product_facts.csv",
        "rule_table.csv",
        "regulatory-extracts.md",
    } <= set(materials["R1"])
    files = {
        tuple(sorted(f.name for f in (kit / r / s).iterdir()))
        for r in ("R1", "R2", "R3", "R4")
        for s in ("session-1", "session-2")
    }
    assert len(files) == 1  # identical deliverable files in every session, whatever the method
    assert "answer-sheet.csv" in files.pop()
    manual = (kit / "R1" / "session-1" / "instructions.md").read_text("utf-8")
    app = (kit / "R1" / "session-2" / "instructions.md").read_text("utf-8")
    assert "Simulate" not in manual and "Impact Workspace" in app and "rule_table.csv" in manual


def test_regulatory_extracts_hold_only_rules_in_force(built: Path) -> None:
    text = (
        built / kit_mod.KIT / "testers" / "R1" / "materials" / "regulatory-extracts.md"
    ).read_text("utf-8")
    assert "EU-CE-MARK" in text and "US-RX-ONLY" in text
    for proposed in (
        "EU-DEVICE-NAME",
        "EU-PACKAGE-CONTENTS",
        "EU-CUSTOM-MADE",
        "EU-USE-BY-DATE",
        "US-DATE-FORMAT",
    ):
        assert proposed not in text
    assert (
        "Verified:" not in text
        and "data/curated_rules" not in text
        and "Human sign-off" not in text
    )


def test_no_answers_in_any_tester_folder(built: Path) -> None:
    kit = built / kit_mod.KIT
    key = json.loads((kit / "facilitator-only" / "answer-key.json").read_text("utf-8"))
    files = [f for f in (kit / "testers").rglob("*") if f.is_file()]
    blob = "\n".join(f.read_text("utf-8").lower() for f in files)
    assert not any(
        "answer-key" in f.name.lower() or f.name == "calculate_results.py" for f in files
    )
    for needle in ("answer key", "answer-key", "facilitator-only", "frozen", "oracle"):
        assert needle not in blob, needle
    pairs = {(a, e) for t in key["tasks"].values() for ch in t["labels"].values() for a, e in ch}
    for action, element in pairs:
        assert (
            f"{action} {element}".lower() not in blob
        )  # no "remove STERILE_INDICATION" style hints
    # the only mention of the new number is the change itself, in Task D's notice
    mentions = [f for f in files if "NB-DEMO-1111" in f.read_text("utf-8")]
    assert mentions and all(f.name == "change-notice.md" for f in mentions)


def test_every_sheet_is_blank_nothing_is_a_result(built: Path) -> None:
    for s in (built / kit_mod.KIT / "testers").glob("R*/session-*"):
        assert rows(s / "answer-sheet.csv") == []
        timing = rows(s / "timing-sheet.csv")[0]
        filled = {k for k, v in timing.items() if v}
        assert filled == {"reviewer", "order", "task", "method"}
        assert not any(v for v in rows(s / "questionnaire.csv")[0].values())
        assert (
            scorer.decision(s / "release-decision.txt") is None
        )  # the instructions mention both words


def test_the_zip_has_one_root_both_audiences_and_no_results(built: Path) -> None:
    with zipfile.ZipFile(built / kit_mod.ZIP_NAME) as z:
        names = z.namelist()
    assert all(n.startswith(kit_mod.KIT + "/") for n in names)
    assert sum(n.endswith("answer-key.json") for n in names) == 1
    assert [n for n in names if "answer-key" in n.lower()] and all(
        "facilitator-only" in n for n in names if "answer-key" in n.lower()
    )
    assert not any(
        "/results/" in n.lower() or n.lower().rsplit("/", 1)[-1].startswith("results-")
        for n in names
    )
    assert (
        len([n for n in names if "/testers/R" in n or n.startswith(kit_mod.KIT + "/testers/R")])
        > 60
    )


# ---- the scorer, on made-up sessions in a temporary copy ----


def fill(
    session: Path,
    key: dict,
    task: str,
    *,
    drop: int = 0,
    wording: bool = True,
    decision: str = "HOLD",
) -> None:  # type: ignore[type-arg]
    labels = sorted(key["tasks"][task]["labels"].items())[drop:]
    with (session / "answer-sheet.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["label_id", "action", "element", "corrected_wording"])
        for vid, changes in labels:
            for action, element in changes:
                w.writerow(
                    [vid, action, element, "NB-DEMO-1111" if wording and task == "D" else ""]
                )
    (session / "release-decision.txt").write_text(f"Decision: {decision}\n", "utf-8")
    t = rows(session / "timing-sheet.csv")[0]
    t.update(
        start="09:00:00",
        end="09:36:00",
        paused_minutes="0",
        impact_done_at="09:06:00",
        artwork_done_at="09:24:00",
        proofread_done_at="09:34:00",
        completed="yes",
    )
    with (session / "timing-sheet.csv").open("w", encoding="utf-8", newline="") as fh:
        w2 = csv.DictWriter(fh, list(t))
        w2.writeheader()
        w2.writerow(t)
    q = {"confidence_1to5": "4", **{f"sus{i}": "4" if i % 2 else "2" for i in range(1, 11)}}
    with (session / "questionnaire.csv").open("w", encoding="utf-8", newline="") as fh:
        w3 = csv.DictWriter(fh, list(q))
        w3.writeheader()
        w3.writerow(q)


def test_scorer_calculates_a_made_up_session_exactly(built: Path, tmp_path: Path) -> None:
    import shutil

    kit = tmp_path / "copy"
    shutil.copytree(built / kit_mod.KIT, kit)
    key = json.loads((kit / "facilitator-only" / "answer-key.json").read_text("utf-8"))
    fill(kit / "testers" / "R1" / "session-1", key, "C")  # task C, by hand, perfect
    fill(
        kit / "testers" / "R1" / "session-2", key, "D", drop=3, wording=False
    )  # task D, app, 3 missed, no wording
    got = {s["session"]: s for s in scorer.collect(kit, key) if s["reviewer"] == "R1"}
    a, b = got["session-1"], got["session-2"]
    assert (a["labels_found"], a["labels_missed"], a["element_errors"], a["decision_correct"]) == (
        24,
        0,
        0,
        True,
    )
    assert a["minutes"] == 36.0 and a["minutes_per_label"] == 1.5
    assert a["step_minutes"] == {"impact": 6.0, "artwork": 18.0, "proofread": 10.0}
    assert (
        a["confidence"] == 4 and a["sus"] == 75.0 and a["wording_errors"] is None and a["complete"]
    )
    assert (b["labels_found"], b["labels_missed"]) == (21, 3)
    assert b["element_errors"] == sum(
        len(c) for _, c in sorted(key["tasks"]["D"]["labels"].items())[:3]
    )
    # as in scripts/timing_study.py: every key label lacks the new number, missed ones included
    assert b["wording_errors"] == 24


def test_report_gives_no_percentage_below_four_sessions_per_method(
    built: Path, tmp_path: Path
) -> None:
    import shutil

    kit = tmp_path / "copy"
    shutil.copytree(built / kit_mod.KIT, kit)
    key = json.loads((kit / "facilitator-only" / "answer-key.json").read_text("utf-8"))
    fill(kit / "testers" / "R1" / "session-1", key, "C")
    fill(kit / "testers" / "R1" / "session-2", key, "D")
    text = scorer.report(scorer.collect(kit, key), key)
    assert "No percentage is given" in text and "Time saved:" not in text
    assert (
        "What is missing" in text and "R2 session-1" in text
    )  # the six untouched sessions are listed, not guessed


def test_a_malformed_line_is_reported_never_repaired(built: Path, tmp_path: Path) -> None:
    import shutil

    kit = tmp_path / "copy"
    shutil.copytree(built / kit_mod.KIT, kit)
    key = json.loads((kit / "facilitator-only" / "answer-key.json").read_text("utf-8"))
    s = kit / "testers" / "R2" / "session-1"
    (s / "answer-sheet.csv").write_text(
        "label_id,action,element,corrected_wording\nX1,delete,CE_MARK,\n", "utf-8"
    )
    (s / "release-decision.txt").write_text("Decision: release\n", "utf-8")
    got = next(
        x for x in scorer.collect(kit, key) if x["reviewer"] == "R2" and x["session"] == "session-1"
    )
    assert got["unusable_lines"] and got["labels_found"] == 0 and got["decision"] == "RELEASE"
    assert got["decision_correct"] is False
