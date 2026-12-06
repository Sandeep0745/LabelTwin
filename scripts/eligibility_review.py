"""Hand review of the automated recall/MAUDE screening (evidence item E3).

`sheet` turns the received `frame.json` and `eligibility-review.json` into a review folder: one
CSV row per record (opens in Excel) with a narrative excerpt, one full-text file per record, and a
binding file that pins both inputs. `apply` reads the filled CSV back, refuses incomplete or edited
rows, and writes NEW files: the filled eligibility form, a reviewed frame for
`scripts.evaluation_freeze sample`, and a summary with the sampler's quota check. The received
files are never changed.

    python -m scripts.eligibility_review sheet FRAME REVIEW OUT_DIR
    python -m scripts.eligibility_review apply FRAME REVIEW SHEET_DIR PLAN OUT_DIR
"""

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

from scripts.evaluation_freeze import recall

from labeltwin.domain.hashing import bytes_hash, content_hash

SHEET = "review-sheet.csv"
BINDING = "sheet-binding.json"
EXCERPT_CHARS = 1500
FILLED = ["reviewer_code", "reviewed_eligible", "reviewed_exclude_reason", "review_notes"]
COLUMNS = [
    "row",
    "record",
    "source",
    "event_id",
    "stratum",
    "automatic_decision",
    "automatic_reason",
    "matched_terms",
    "narrative_chars",
    "narrative_excerpt",
    "full_text_file",
    "source_url",
    *FILLED,
]
HOW_TO = """E3 screening review: how to fill review-sheet.csv

1. Open review-sheet.csv in Excel. Edit ONLY the last four columns. Do not sort, delete or add rows,
   and do not change any other cell.
2. For every row decide whether the record is eligible: a real error in device labelling or
   packaging (wrong, missing or mixed-up label, IFU, identifier or pack), judged from the narrative.
   Open full_text_file when the excerpt is cut.
   - reviewer_code: your code (not your name), the same on every row you review.
   - reviewed_eligible: yes or no.
   - reviewed_exclude_reason: required when no (short reason); leave empty when yes.
   - review_notes: optional.
   Review both automatic inclusions and exclusions; the automatic decision is regex triage only.
3. Save as "CSV UTF-8 (Comma delimited)" with the same file name. Keep a copy of the original.
4. Return the whole folder. Do not rate failure categories here; that is a separate, later task.
"""


def _read_json(path: Path) -> Any:
    return json.loads(path.read_bytes())


def _key(row: dict[str, Any]) -> tuple[str, str]:
    return str(row["source"]), str(row["event_id"])


def _record(source: str, event_id: str) -> str:
    return f"{source}/{event_id}"  # text, so a spreadsheet never turns it into a number


def _paired(frame: list[dict[str, Any]], review: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_key = {_key(r): r for r in review}
    if len(by_key) != len(review) or {_key(r) for r in frame} != set(by_key):
        raise ValueError("frame and eligibility form do not list the same records")
    return [by_key[_key(r)] for r in frame]


def _terms(entry: dict[str, Any]) -> str:
    """What the automatic screen matched: MAUDE context term, or the recall product reason IDs."""
    if entry.get("context_term"):
        return str(entry["context_term"])
    items = entry.get("evidence") or []
    return "; ".join(
        f"cfres_id {i['cfres_id']}" if isinstance(i, dict) and "cfres_id" in i else str(i)
        for i in items
    )


def sheet(frame_path: Path, review_path: Path, out: Path) -> None:
    frame, review = _read_json(frame_path), _read_json(review_path)
    paired = _paired(frame, review)
    rows: list[dict[str, Any]] = []
    binding_rows: list[list[str]] = []
    texts: dict[str, str] = {}
    for n, (f, e) in enumerate(zip(frame, paired, strict=True), start=1):
        source, event_id = _key(f)
        text = f["narrative"] or ""
        name = "narratives/" + re.sub(r"[^A-Za-z0-9_-]", "_", f"{source}-{event_id}") + ".txt"
        if name in texts:
            raise ValueError(f"two records map to the same file name {name}")
        texts[name] = text
        cut = len(text) > EXCERPT_CHARS
        rows.append(
            dict(
                row=n,
                record=_record(source, event_id),
                source=source,
                event_id=event_id,
                stratum=f["stratum"],
                automatic_decision=e["automatic_decision"],
                automatic_reason=e["reason"],
                matched_terms=_terms(e),
                narrative_chars=len(text),
                narrative_excerpt=text[:EXCERPT_CHARS]
                + (" [...cut: see full text file]" if cut else ""),
                full_text_file=name,
                source_url=(f.get("source_urls") or [""])[0],
                **dict.fromkeys(FILLED, ""),
            )
        )
        binding_rows.append([source, event_id, content_hash(text)])
    # Everything is built before anything is written, so a bad input leaves no partial folder.
    out.mkdir(parents=False, exist_ok=False)
    (out / "narratives").mkdir()
    for name, text in texts.items():
        (out / name).write_text(text, encoding="utf-8", newline="\n")
    with (out / SHEET).open("x", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    binding = dict(
        frame_sha256=bytes_hash(frame_path.read_bytes()),
        review_sha256=bytes_hash(review_path.read_bytes()),
        rows=binding_rows,
    )
    (out / BINDING).write_text(json.dumps(binding, indent=1), encoding="utf-8", newline="\n")
    (out / "HOW-TO.txt").write_text(HOW_TO, encoding="utf-8", newline="\n")


def _check_rows(sheet_rows: list[dict[str, str]], binding: dict[str, Any]) -> list[dict[str, Any]]:
    if len(sheet_rows) != len(binding["rows"]):
        raise ValueError(f"sheet has {len(sheet_rows)} rows; expected {len(binding['rows'])}")
    decisions = []
    for n, (r, (source, event_id, _)) in enumerate(
        zip(sheet_rows, binding["rows"], strict=True), start=1
    ):
        shown = r["event_id"].strip()
        if (
            r["record"].strip() != _record(source, event_id)
            or r["source"].strip() != source
            or shown.lstrip("0") != event_id.lstrip("0")  # tolerate a spreadsheet dropping zeros
        ):
            raise ValueError(f"row {n}: record identity changed; rebuild the sheet")
        code, eligible = r["reviewer_code"].strip(), r["reviewed_eligible"].strip().lower()
        reason = r["reviewed_exclude_reason"].strip()
        if not code or not eligible:
            raise ValueError(f"row {n}: reviewer_code and reviewed_eligible are required")
        if eligible not in ("yes", "no"):
            raise ValueError(f"row {n}: reviewed_eligible must be yes or no")
        if eligible == "no" and not reason:
            raise ValueError(f"row {n}: an exclusion needs a reason")
        if eligible == "yes" and reason:
            raise ValueError(f"row {n}: leave the exclusion reason empty for an eligible record")
        decisions.append(
            dict(
                reviewer_code=code,
                reviewed_eligible=eligible == "yes",
                reviewed_exclude_reason=reason or None,
                review_notes=r["review_notes"].strip() or None,
            )
        )
    return decisions


def apply(
    frame_path: Path, review_path: Path, sheet_dir: Path, plan_path: Path, out: Path
) -> dict[str, Any]:
    binding = _read_json(sheet_dir / BINDING)
    if bytes_hash(frame_path.read_bytes()) != binding["frame_sha256"]:
        raise ValueError("frame.json differs from the one the sheet was made from")
    if bytes_hash(review_path.read_bytes()) != binding["review_sha256"]:
        raise ValueError("eligibility form differs from the one the sheet was made from")
    sheet_bytes = (sheet_dir / SHEET).read_bytes()
    with (sheet_dir / SHEET).open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError("sheet columns were changed")
        sheet_rows = list(reader)
    decisions = _check_rows(sheet_rows, binding)
    frame, review, plan = _read_json(frame_path), _read_json(review_path), _read_json(plan_path)
    paired = _paired(frame, review)
    if [[*_key(f), content_hash(f["narrative"] or "")] for f in frame] != binding["rows"]:
        raise ValueError("frame records differ from the sheet's binding")

    reviewed_frame, filled, changed = [], [], {"include_to_exclude": 0, "exclude_to_include": 0}
    for f, e, d in zip(frame, paired, decisions, strict=True):
        was_included = not f.get("exclude_reason")
        if was_included and not d["reviewed_eligible"]:
            changed["include_to_exclude"] += 1
        elif not was_included and d["reviewed_eligible"]:
            changed["exclude_to_include"] += 1
        reviewed_frame.append(
            dict(f, exclude_reason=d["reviewed_exclude_reason"], screening_status="HUMAN_REVIEWED")
        )
        filled.append(dict(e, **d))
    try:
        sampled = recall(reviewed_frame, plan)  # type: ignore[no-untyped-call]
        sampler: dict[str, Any] = dict(ok=True, counts=sampled["counts"])
    except ValueError as exc:
        sampler = dict(ok=False, error=str(exc))
    summary = dict(
        sheet_sha256=bytes_hash(sheet_bytes),
        frame_sha256=binding["frame_sha256"],
        review_sha256=binding["review_sha256"],
        reviewed_frame_hash=content_hash(reviewed_frame),
        rows=len(decisions),
        reviewers=sorted({d["reviewer_code"] for d in decisions}),
        changed=changed,
        sampler=sampler,
    )
    out.mkdir(parents=False, exist_ok=False)
    for name, obj in (
        ("frame-reviewed.json", reviewed_frame),
        ("eligibility-reviewed.json", filled),
        ("summary.json", summary),
    ):
        with (out / name).open("x", encoding="utf-8", newline="\n") as fh:
            json.dump(obj, fh, indent=1, ensure_ascii=False, allow_nan=False)
    return summary


def main() -> None:
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sheet")
    for name in ("frame", "review", "out"):
        s.add_argument(name, type=Path)
    p = sub.add_parser("apply")
    for name in ("frame", "review", "sheet_dir", "plan", "out"):
        p.add_argument(name, type=Path)
    a = cli.parse_args()
    if a.cmd == "sheet":
        sheet(a.frame, a.review, a.out)
        print(f"wrote {a.out / SHEET}")
    else:
        print(json.dumps(apply(a.frame, a.review, a.sheet_dir, a.plan, a.out), indent=1))


if __name__ == "__main__":
    main()
