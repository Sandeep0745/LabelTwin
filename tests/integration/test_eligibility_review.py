"""E3 hand review of the automated recall/MAUDE screening: sheet out, decisions back in.

The received frame and eligibility form are never changed; applying a filled sheet writes a new
reviewed frame that the existing sampler (`scripts.evaluation_freeze.recall`) must accept.
"""

import csv
import json
from pathlib import Path

import pytest
from scripts import eligibility_review as er
from scripts.evaluation_freeze import recall

LONG = "x" * (er.EXCERPT_CHARS + 50)


def package(tmp_path: Path) -> tuple[Path, Path, Path]:
    frame = [
        dict(
            source="recall",
            event_id="1",
            stratum="2020-2022",
            narrative="label wrong size",
            exclude_reason=None,
            source_urls=["https://example.invalid/1"],
        ),
        dict(
            source="recall",
            event_id="2",
            stratum="2020-2022",
            narrative="seal open",
            exclude_reason="PROVISIONAL: packaging integrity only",
            source_urls=[],
        ),
        dict(
            source="recall",
            event_id="3",
            stratum="2023-2025",
            narrative="wrong product label",
            exclude_reason=None,
            source_urls=[],
        ),
        dict(
            source="MAUDE",
            event_id="0042",
            stratum="maude",
            narrative=LONG,
            exclude_reason=None,
            source_urls=[],
        ),
    ]
    review = [
        dict(
            source=r["source"],
            event_id=r["event_id"],
            automatic_decision="exclude" if r["exclude_reason"] else "include",
            reason=r["exclude_reason"] or "PROVISIONAL_INCLUSION",
            evidence=[{"cfres_id": "9" + r["event_id"], "reason_for_recall": "x"}],
            context_term=None,
            reviewer_code=None,
            reviewed_eligible=None,
            reviewed_exclude_reason=None,
            review_notes=None,
        )
        for r in frame
    ]
    plan = dict(
        seed="7",
        queries={"recall": "q"},
        recall_quotas={"2020-2022": 1, "2023-2025": 1},
        practice_count=0,
    )
    paths = tmp_path / "frame.json", tmp_path / "eligibility-review.json", tmp_path / "plan.json"
    for p, obj in zip(paths, (frame, review, plan), strict=True):
        p.write_text(json.dumps(obj), encoding="utf-8")
    return paths


def read_sheet(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fill(path: Path, decisions: dict[str, tuple[str, str]], *, excel: bool = False) -> None:
    rows = read_sheet(path)
    for r in rows:
        if r["event_id"] in decisions:
            r["reviewed_eligible"], r["reviewed_exclude_reason"] = decisions[r["event_id"]]
            r["reviewer_code"] = "EV1"
    with path.open("w", encoding="utf-8-sig", newline="\r\n" if excel else "") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


ALL_OK = {
    "1": ("yes", ""),
    "2": ("no", "packaging integrity only"),
    "3": ("YES", ""),
    "0042": ("no", "medication label, not a device label"),
}


def test_sheet_has_every_record_with_narrative_and_full_text(tmp_path: Path) -> None:
    """E3: one row per frame record, in frame order, excerpt plus a full-text file."""
    frame, review, _ = package(tmp_path)
    out = tmp_path / "sheet"
    er.sheet(frame, review, out)
    rows = read_sheet(out / er.SHEET)
    assert [r["event_id"] for r in rows] == ["1", "2", "3", "0042"]
    assert rows[1]["automatic_decision"] == "exclude" and "integrity" in rows[1]["automatic_reason"]
    assert rows[0]["matched_terms"] == "cfres_id 91" and rows[0]["source_url"].startswith(
        "https://"
    )
    assert (
        len(rows[3]["narrative_excerpt"]) < len(LONG)
        and "full text" in rows[3]["narrative_excerpt"]
    )
    assert (out / rows[3]["full_text_file"]).read_text(encoding="utf-8") == LONG
    assert all(r["reviewed_eligible"] == "" for r in rows)
    with pytest.raises(FileExistsError):
        er.sheet(frame, review, out)


def test_apply_writes_a_new_reviewed_frame_the_sampler_accepts(tmp_path: Path) -> None:
    """E3: decisions applied to a copy; received files unchanged; changes counted."""
    frame, review, plan = package(tmp_path)
    before = frame.read_bytes(), review.read_bytes()
    out = tmp_path / "sheet"
    er.sheet(frame, review, out)
    fill(out / er.SHEET, ALL_OK, excel=True)
    result = er.apply(frame, review, out, plan, tmp_path / "reviewed")
    assert (frame.read_bytes(), review.read_bytes()) == before
    reviewed = json.loads((tmp_path / "reviewed" / "frame-reviewed.json").read_text("utf-8"))
    by_id = {r["event_id"]: r for r in reviewed}
    assert by_id["1"]["exclude_reason"] is None and by_id["3"]["exclude_reason"] is None
    assert by_id["0042"]["exclude_reason"] == "medication label, not a device label"
    assert all(r["screening_status"] == "HUMAN_REVIEWED" for r in reviewed)
    assert result["changed"] == {"include_to_exclude": 1, "exclude_to_include": 0}
    assert result["reviewers"] == ["EV1"] and result["sampler"]["ok"]
    sampled = recall(reviewed, json.loads(plan.read_text("utf-8")))
    assert {r["event_id"] for r in sampled["cases"]} == {"recall/1", "recall/3"}
    filled = json.loads((tmp_path / "reviewed" / "eligibility-reviewed.json").read_text("utf-8"))
    assert filled[3]["reviewed_eligible"] is False and filled[3]["reviewer_code"] == "EV1"


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"1": ("", "")}, "row 1"),
        ({"1": ("maybe", "")}, "yes or no"),
        ({"2": ("no", "")}, "reason"),
        ({"1": ("yes", "should not be here")}, "reason"),
    ],
)
def test_apply_refuses_incomplete_or_inconsistent_rows(
    tmp_path: Path, change: dict[str, tuple[str, str]], message: str
) -> None:
    """E3: every row needs a reviewer, yes/no, and a reason exactly when excluded."""
    frame, review, plan = package(tmp_path)
    out = tmp_path / "sheet"
    er.sheet(frame, review, out)
    fill(out / er.SHEET, ALL_OK | change)
    with pytest.raises(ValueError, match=message):
        er.apply(frame, review, out, plan, tmp_path / "reviewed")
    assert not (tmp_path / "reviewed").exists()


def test_apply_refuses_a_sheet_for_other_inputs_or_edited_identity(tmp_path: Path) -> None:
    """E3: the sheet is bound to the exact frame and form it was made from."""
    frame, review, plan = package(tmp_path)
    out = tmp_path / "sheet"
    er.sheet(frame, review, out)
    fill(out / er.SHEET, ALL_OK)
    rows = read_sheet(out / er.SHEET)
    rows[0]["event_id"] = "999"
    with (out / er.SHEET).open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    with pytest.raises(ValueError, match="identity"):
        er.apply(frame, review, out, plan, tmp_path / "reviewed")
    er.sheet(frame, review, tmp_path / "sheet2")
    fill(tmp_path / "sheet2" / er.SHEET, ALL_OK)
    frame.write_text(frame.read_text("utf-8").replace("seal open", "seal torn"), "utf-8")
    with pytest.raises(ValueError, match="frame"):
        er.apply(frame, review, tmp_path / "sheet2", plan, tmp_path / "reviewed")


def test_sheet_shows_maude_terms_and_leaves_no_folder_on_bad_input(tmp_path: Path) -> None:
    """E3: MAUDE rows show the matched context term; mismatched inputs write nothing."""
    frame, review, _ = package(tmp_path)
    rows = json.loads(review.read_text("utf-8"))
    rows[3].update(evidence=None, context_term="wrong label")
    review.write_text(json.dumps(rows), encoding="utf-8")
    er.sheet(frame, review, tmp_path / "ok")
    assert read_sheet(tmp_path / "ok" / er.SHEET)[3]["matched_terms"] == "wrong label"
    review.write_text(json.dumps(rows[:3]), encoding="utf-8")
    with pytest.raises(ValueError, match="same records"):
        er.sheet(frame, review, tmp_path / "bad")
    assert not (tmp_path / "bad").exists()
