"""Usability study scorer (docs/usability-study/PROTOCOL.md). Every row here is a TEST INPUT
written in this file to exercise the checks; no real session data is involved."""

import csv
import json
import sys
from pathlib import Path

import pytest

from labeltwin_api.config import REPO_ROOT

sys.path.insert(0, str(REPO_ROOT / "scripts"))
import usability_study as us  # noqa: E402

SCHEMA = us.load_schema()


def _write(folder: Path, name: str, rows: list[dict[str, str]]) -> None:
    cols = list(SCHEMA["files"][name]["columns"])
    with (folder / name).open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        for r in rows:
            w.writerow({c: r.get(c, "") for c in cols})


def _person(p: str, prov: str = "GENUINE") -> dict[str, str]:
    return {
        "participant": p,
        "provenance": prov,
        "session_date": "2026-12-03",
        "role": "student",
        "experience": "none",
        "prior_exposure": "none",
        "consent": "yes",
        "facilitator_on_team": "yes",
        "recorded": "no",
    }


def _task(
    p: str,
    t: str,
    outcome: str,
    secs: str = "120",
    assists: str = "0",
    seq: str = "5",
    prov: str = "GENUINE",
) -> dict[str, str]:
    return {
        "participant": p,
        "provenance": prov,
        "task": t,
        "outcome": outcome,
        "seconds": secs,
        "assists": assists,
        "errors": "0",
        "seq": seq,
    }


def _obs(
    oid: str, p: str, typ: str, sev: str, finding: str = "", prov: str = "GENUINE"
) -> dict[str, str]:
    return {
        "obs_id": oid,
        "participant": p,
        "provenance": prov,
        "task": "T1",
        "screen": "Impact Workspace",
        "control": "New value",
        "type": typ,
        "severity": sev,
        "evidence": "typed 'radiation' and paused",
        "quote_kind": "action",
        "finding_id": finding,
    }


def _sus(p: str, items: list[int], prov: str = "GENUINE") -> dict[str, str]:
    row = {"participant": p, "provenance": prov}
    row.update({f"sus_{i + 1}": str(v) for i, v in enumerate(items)})
    return row


@pytest.fixture
def study(tmp_path: Path) -> Path:
    """A small, internally consistent study: P1, P2 counted; P0 a pilot."""
    _write(tmp_path, "participants.csv", [_person("P0", "PILOT"), _person("P1"), _person("P2")])
    _write(
        tmp_path,
        "task_results.csv",
        [
            _task("P0", "T1", "SUCCESS", prov="PILOT"),
            _task("P1", "T1", "SUCCESS", "100", seq="6"),
            _task("P2", "T1", "SUCCESS_ASSISTED", "300", assists="1", seq="2"),
            _task("P1", "T2", "ABANDONED", "180", seq="1"),
            {"participant": "P2", "task": "T2"},  # planned, not collected
        ],
    )
    _write(
        tmp_path,
        "observations.csv",
        [
            _obs("O001", "P1", "LABEL_UNCLEAR", "2", "F1"),
            _obs("O002", "P2", "ASSIST_GIVEN", "3", "F1"),
            _obs("O003", "P0", "LABEL_UNCLEAR", "4", prov="PILOT"),
            {
                **_obs("O004", "P1", "POSITIVE_SPECIFIC", "0"),
                "evidence": "the redline showed the one change",
                "quote_kind": "verbatim",
            },
        ],
    )
    _write(
        tmp_path,
        "questionnaire.csv",
        [_sus("P1", [4, 2, 4, 2, 4, 2, 4, 2, 4, 2]), _sus("P2", [3] * 10)],
    )
    _write(
        tmp_path,
        "findings.csv",
        [
            {
                "finding_id": "F1",
                "title": "Allowed values not shown",
                "severity": "3",
                "participants_affected": "2",
                "participants_total": "2",
                "obs_ids": "O001 O002",
                "screen": "Impact Workspace",
                "description": "d",
                "status": "OPEN",
            }
        ],
    )
    return tmp_path


def _probs(folder: Path, default_folder: bool = False) -> list[str]:
    return us.check(us.read_sheets(folder), SCHEMA, default_folder)


def test_sus_formula() -> None:
    """SUS: all-best answers give 100, all-neutral 50, all-worst 0."""
    assert us.sus_score(_sus("P1", [5, 1] * 5)) == 100
    assert us.sus_score(_sus("P1", [3] * 10)) == 50
    assert us.sus_score(_sus("P1", [1, 5] * 5)) == 0


def test_consistent_study_is_clean(study: Path) -> None:
    assert _probs(study) == []


def test_repository_sheets_are_valid_and_empty() -> None:
    """The committed sheets match the schema and hold no results yet."""
    sheets = us.read_sheets(us.DATA)
    assert us.check(sheets, SCHEMA, default_folder=True) == []
    assert sheets.rows["participants.csv"] == []


def test_summary_counts_only_genuine(study: Path) -> None:
    s = us.summarise(us.read_sheets(study))
    assert s["participants"] == ["P1", "P2"] and s["pilots_excluded"] == ["P0"]
    t1, t2 = s["tasks"][0], s["tasks"][1]
    assert (t1["attempted"], t1["success_unaided"], t1["success_assisted"]) == (2, 1, 1)
    assert t1["median_seconds"] == 200 and t1["median_seq"] == 4
    assert t2["failed"] == {"ABANDONED": 1} and t2["recorded"] == 1  # planned blank row not counted
    assert s["sus"] == {"P1": 75.0, "P2": 50.0}
    assert "O003" not in json.dumps(s)  # pilot observation excluded


def test_score_writes_report(study: Path, tmp_path: Path) -> None:
    out = us.score(study, out_root=tmp_path / "out")
    md = (out / "results.md").read_text("utf-8")
    assert "| T1 find affected labels | 2 | 1 of 2 | 1 |" in md
    assert '"the redline showed the one change"' in md
    assert "%" not in md
    again = us.score(study, out_root=tmp_path / "out")
    assert again != out  # never overwrites an earlier run


@pytest.mark.parametrize(
    ("file", "edit", "expected"),
    [
        (
            "task_results.csv",
            lambda r: r.update(outcome="SUCCESS", assists="1"),
            "cannot be SUCCESS",
        ),
        ("task_results.csv", lambda r: r.update(seq="9"), "seq: 9 > 7"),
        (
            "task_results.csv",
            lambda r: r.update(outcome="NOT_ATTEMPTED", notes=""),
            "needs the reason",
        ),
        ("questionnaire.csv", lambda r: r.update(sus_score="90"), "items give 75"),
        ("observations.csv", lambda r: r.update(type="GREAT"), "not one of"),
        ("findings.csv", lambda r: r.update(participants_affected="1"), "involve 2"),
        ("findings.csv", lambda r: r.update(severity="2"), "highest observation severity is 3"),
        ("findings.csv", lambda r: r.update(status="FIXED_NOT_RETESTED"), "needs fix_commit"),
        ("participants.csv", lambda r: r.update(role=""), "role: required"),
    ],
)
def test_bad_rows_are_refused(study: Path, file: str, edit: object, expected: str) -> None:
    rows = us.read_sheets(study).rows[file]
    target = next(
        r for r in rows if r["participant" if "participant" in r else "finding_id"] in ("P1", "F1")
    )
    if file == "task_results.csv":
        target = next(r for r in rows if (r["participant"], r["task"]) == ("P1", "T1"))
    edit(target)  # type: ignore[operator]
    _write(study, file, rows)
    probs = _probs(study)
    assert any(expected in p for p in probs), probs
    with pytest.raises(SystemExit):
        us.score(study, out_root=study / "out")


def test_finding_needs_a_counted_observation(study: Path) -> None:
    rows = us.read_sheets(study).rows["findings.csv"]
    rows[0].update(obs_ids="O003", participants_affected="1", severity="4")
    _write(study, "findings.csv", rows)
    assert any("non-PILOT" in p for p in _probs(study))


def test_simulated_rows_refused_in_study_folder(study: Path) -> None:
    rows = us.read_sheets(study).rows["participants.csv"]
    rows.append(_person("P9", "SIMULATED"))
    _write(study, "participants.csv", rows)
    assert any(
        "not allowed in data/usability_study" in p for p in _probs(study, default_folder=True)
    )
    assert any("mixed" in p for p in _probs(study))


def test_simulated_folder_scores_to_rehearsals_only(
    study: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sim = tmp_path / "sim"
    sim.mkdir()
    for name in us.FILES:
        rows = [r for r in us.read_sheets(study).rows[name] if r.get("provenance") != "PILOT"]
        for r in rows:
            if r.get("provenance"):
                r["provenance"] = "SIMULATED"
        _write(sim, name, rows)
    assert _probs(sim) == []
    monkeypatch.setattr(us, "REHEARSAL_ROOT", tmp_path / "rehearsals")
    monkeypatch.setattr(us, "OUT_ROOT", tmp_path / "study_out")
    out = us.score(sim)
    assert out.parent == tmp_path / "rehearsals" and not (tmp_path / "study_out").exists()
    assert json.loads((out / "results.json").read_text("utf-8"))["provenance"] == ["SIMULATED"]


def test_missing_and_status(study: Path) -> None:
    assert "P2 T2: not collected" in us.status(us.read_sheets(study))
    (study / "findings.csv").unlink()
    assert "findings.csv: file missing" in _probs(study)
