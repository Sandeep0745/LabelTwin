"""Timing study v2: score the sessions and calculate the results. FACILITATOR ONLY.

Run from the unzipped kit (Python 3.9+, no packages needed):

    python calculate_results.py                 # reads ../testers, writes ./results/
    python calculate_results.py --kit PATH      # the kit folder, if you run it from elsewhere

It reads, for every tester folder R1..R4 and session folder:
    answer-sheet.csv       the tester's corrections, typed in exactly as written
    release-decision.txt   RELEASE or HOLD, as written
    timing-sheet.csv       the facilitator's clock times
    questionnaire.csv      confidence and usability answers
and compares them with answer-key.json (the frozen key, written before any session).

It never invents data: a missing or blank file is listed, not guessed, and a session with missing
parts is shown as incomplete. Medians, not means. No percentage is given unless every method has at
least 4 scored sessions (the protocol, PROTOCOL.md "Analysis").
"""

import argparse
import csv
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

SESSION_FILES = (
    "answer-sheet.csv",
    "release-decision.txt",
    "timing-sheet.csv",
    "questionnaire.csv",
)
STEPS = ("impact_done_at", "artwork_done_at", "proofread_done_at")
MIN_FOR_PERCENT = 4


def read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return [{k: (v or "").strip() for k, v in row.items()} for row in csv.DictReader(fh)]


def clock(text: str) -> datetime | None:
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
    return None


def minutes_between(a: str, b: str) -> float | None:
    start, end = clock(a), clock(b)
    if start is None or end is None or end <= start:
        return None
    return round((end - start).total_seconds() / 60, 1)


def sus(row: dict[str, str]) -> float | None:
    """System Usability Scale, 10 items, 1-5. Odd items score (x-1), even items (5-x), sum x 2.5."""
    try:
        items = [int(row[f"sus{i}"]) for i in range(1, 11)]
    except (KeyError, ValueError):
        return None
    if not all(1 <= x <= 5 for x in items):
        return None
    return sum((x - 1) if i % 2 == 0 else (5 - x) for i, x in enumerate(items)) * 2.5


def decision(path: Path) -> str | None:
    if not path.is_file():
        return None
    lines = path.read_text(encoding="utf-8").splitlines()
    written = [ln.split(":", 1)[1] for ln in lines if ln.strip().lower().startswith("decision")]
    # Only what comes after "Decision:" counts; the instructions above it also say RELEASE and HOLD.
    words = (written[-1] if written else "").upper().replace(",", " ").split()
    found = [w.strip(".") for w in words if w.strip(".") in ("RELEASE", "HOLD")]
    return found[-1] if found else None


def score_answers(task: dict[str, Any], rows: list[dict[str, str]]) -> dict[str, Any]:
    """Labels found / missed / extra, element changes right and wrong, wording errors."""
    expected = {label: {tuple(c) for c in changes} for label, changes in task["labels"].items()}
    given: dict[str, set[tuple[str, str]]] = {}
    text: dict[tuple[str, str], str] = {}
    problems = []
    for r in rows:
        label, action, element = (
            r.get("label_id", ""),
            r.get("action", "").lower(),
            r.get("element", ""),
        )
        if not (label or action or element):
            continue  # a blank line
        if not (label and action in ("add", "remove", "update") and element):
            problems.append(f"unusable line: {dict(r)}")
            continue
        given.setdefault(label, set()).add((action, element))
        text[(label, element)] = r.get("corrected_wording", "")
    found = set(expected) & set(given)
    missed = sorted(set(expected) - set(given))
    extra = sorted(set(given) - set(expected))
    element_errors = (
        sum(len(expected[v]) for v in missed)
        + sum(len(expected[v] ^ given[v]) for v in found)
        + sum(max(1, len(given[v])) for v in extra)
    )
    wording_errors = None
    if task.get("wording"):
        wording_errors = 0
        for label, changes in expected.items():
            for _, element in changes:
                want = task["wording"].get(element)
                if want and want.lower() not in text.get((label, element), "").lower():
                    wording_errors += 1
    return {
        "labels_expected": len(expected),
        "labels_found": len(found),
        "labels_missed": len(missed),
        "labels_flagged_by_mistake": len(extra),
        "element_errors": element_errors,
        "wording_errors": wording_errors,
        "unusable_lines": problems,
    }


def score_session(key: dict[str, Any], folder: Path) -> dict[str, Any]:
    timing = (read_csv(folder / "timing-sheet.csv") or [{}])[0]
    quest = (read_csv(folder / "questionnaire.csv") or [{}])[0]
    task_id = timing.get("task", "")
    out: dict[str, Any] = {
        "reviewer": timing.get("reviewer", folder.parent.name),
        "session": folder.name,
        "task": task_id,
        "method": timing.get("method", ""),
        "missing": [],
    }
    task = key["tasks"].get(task_id)
    if task is None:
        out["missing"].append(f"timing-sheet.csv: task {task_id!r} is not in the key")
        return out
    rows = read_csv(folder / "answer-sheet.csv")
    answered = any(any(v for v in r.values()) for r in rows)
    dec = decision(folder / "release-decision.txt")
    if not answered and dec is None:
        out["missing"].append("answer-sheet.csv and release-decision.txt are blank")
    if dec is None:
        out["missing"].append("release-decision.txt: no RELEASE or HOLD written")
    out["decision"] = dec
    out["decision_correct"] = None if dec is None else dec == task["decision"]
    out.update(score_answers(task, rows) if answered or dec else {})
    total = minutes_between(timing.get("start", ""), timing.get("end", ""))
    if total is None:
        out["missing"].append("timing-sheet.csv: start/end missing or not in order")
    else:
        paused = float(timing.get("paused_minutes") or 0)
        out["minutes"] = round(total - paused, 1)
        out["minutes_per_label"] = round(out["minutes"] / task["n_labels"], 2)
        marks = [timing.get("start", "")] + [timing.get(s, "") for s in STEPS]
        out["step_minutes"] = {
            "impact": minutes_between(marks[0], marks[1]),
            "artwork": minutes_between(marks[1], marks[2]),
            "proofread": minutes_between(marks[2], marks[3]),
        }
    out["completed"] = timing.get("completed", "").lower() or None
    conf = quest.get("confidence_1to5", "")
    out["confidence"] = int(conf) if conf.isdigit() and 1 <= int(conf) <= 5 else None
    out["sus"] = sus(quest)
    if out["confidence"] is None:
        out["missing"].append("questionnaire.csv: confidence missing")
    if out["sus"] is None:
        out["missing"].append("questionnaire.csv: the 10 usability answers are incomplete")
    out["complete"] = not out["missing"]
    return out


def med(values: list[Any]) -> float | None:
    nums = [v for v in values if v is not None]
    return round(statistics.median(nums), 2) if nums else None


def fmt(v: Any) -> str:
    return "blank" if v is None else str(v)


def report(sessions: list[dict[str, Any]], key: dict[str, Any]) -> str:
    scored = [s for s in sessions if "minutes" in s and "labels_found" in s]
    lines = [
        "# Timing study v2: results",
        "",
        f"Calculated by `calculate_results.py` against the frozen key ({key['frozen_note']}).",
        "Minutes = end - start - recorded pauses. Medians, not means. A capped or incomplete session is shown, never dropped.",
        "",
        "## Every session",
        "",
        "| Reviewer | Task | Method | Minutes | Min/label | Labels found | Missed | Flagged by mistake | "
        "Element errors | Wording errors | Decision | Confidence | Usability (SUS) | Complete |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(sessions, key=lambda s: (s["reviewer"], s["session"])):
        found = f"{s['labels_found']}/{s['labels_expected']}" if "labels_found" in s else "blank"
        dec = (
            "blank"
            if s.get("decision") is None
            else f"{s['decision']} ({'right' if s['decision_correct'] else 'wrong'})"
        )
        lines.append(
            f"| {s['reviewer']} | {s['task']} | {s['method']} | {fmt(s.get('minutes'))} | "
            f"{fmt(s.get('minutes_per_label'))} | {found} | {fmt(s.get('labels_missed'))} | "
            f"{fmt(s.get('labels_flagged_by_mistake'))} | {fmt(s.get('element_errors'))} | "
            f"{'n/a' if s.get('wording_errors') is None and s.get('task') == 'C' else fmt(s.get('wording_errors'))} | "
            f"{dec} | {fmt(s.get('confidence'))} | {fmt(s.get('sus'))} | {'yes' if s['complete'] else 'NO'} |"
        )
    incomplete = [s for s in sessions if s["missing"]]
    if incomplete:
        lines += ["", "## What is missing", ""]
        for s in incomplete:
            lines.append(f"- **{s['reviewer']} {s['session']}**: " + "; ".join(s["missing"]))
    lines += [
        "",
        "## By method (scored sessions only)",
        "",
        "| Method | Sessions | Median minutes | Median min/label | Median element errors | Median missed labels | Median confidence | Median SUS |",
        "|---|---|---|---|---|---|---|---|",
    ]
    per_method: dict[str, list[dict[str, Any]]] = {}
    for s in scored:
        per_method.setdefault(s["method"], []).append(s)
    for method in ("manual", "labeltwin"):
        g = per_method.get(method, [])
        lines.append(
            f"| {method} | {len(g)} | {fmt(med([s['minutes'] for s in g]))} | {fmt(med([s['minutes_per_label'] for s in g]))} | "
            f"{fmt(med([s['element_errors'] for s in g]))} | {fmt(med([s['labels_missed'] for s in g]))} | "
            f"{fmt(med([s.get('confidence') for s in g]))} | {fmt(med([s.get('sus') for s in g]))} |"
        )
    n_manual, n_tool = len(per_method.get("manual", [])), len(per_method.get("labeltwin", []))
    lines += ["", "## Difference (by hand minus LabelTwin)", ""]
    m_man = med([s["minutes_per_label"] for s in per_method.get("manual", [])])
    m_tool = med([s["minutes_per_label"] for s in per_method.get("labeltwin", [])])
    if m_man is not None and m_tool is not None:
        lines.append(
            f"- Median minutes per label: by hand {m_man}, LabelTwin {m_tool}, difference {round(m_man - m_tool, 2)} min per label."
        )
        if min(n_manual, n_tool) >= MIN_FOR_PERCENT and m_man > 0:
            lines.append(
                f"- Time saved: {round(100 * (m_man - m_tool) / m_man)}% (n = {n_manual} by hand, {n_tool} LabelTwin)."
            )
        else:
            lines.append(
                f"- No percentage is given: the protocol needs at least {MIN_FOR_PERCENT} scored sessions per method (now {n_manual} and {n_tool})."
            )
        if m_tool >= m_man:
            lines.append(
                "- LabelTwin was **not faster** in these sessions. That is the result; report it as it is."
            )
    else:
        lines.append("- Not calculated yet: both methods need at least one scored session.")
    lines += [
        "",
        "### Each reviewer as their own control",
        "",
        "| Reviewer | By hand (task, min/label) | LabelTwin (task, min/label) | Difference |",
        "|---|---|---|---|",
    ]
    by_rev: dict[str, dict[str, dict[str, Any]]] = {}
    for s in scored:
        by_rev.setdefault(s["reviewer"], {})[s["method"]] = s
    for rev, d in sorted(by_rev.items()):
        a, b = d.get("manual"), d.get("labeltwin")
        diff = round(a["minutes_per_label"] - b["minutes_per_label"], 2) if a and b else None
        by_hand = "{}, {}".format(a["task"], a["minutes_per_label"]) if a else "blank"
        with_app = "{}, {}".format(b["task"], b["minutes_per_label"]) if b else "blank"
        lines.append(f"| {rev} | {by_hand} | {with_app} | {fmt(diff)} |")
    lines += [
        "",
        "Each reviewer did a different task with each method (crossover), so a reviewer's difference mixes the "
        "method and the task; the by-method medians above balance the two tasks across both methods.",
        "",
        "## What to do with this",
        "",
        "- Only genuine sessions go into the cost model (`basis: MEASURED`); never put figures from a rehearsal in a result.",
        "- If LabelTwin was not faster, or left more errors, say so plainly.",
    ]
    return "\n".join(lines) + "\n"


def collect(kit: Path, key: dict[str, Any]) -> list[dict[str, Any]]:
    sessions = []
    for tester in sorted((kit / "testers").glob("R*")):
        for folder in sorted(tester.glob("session-*")):
            if folder.is_dir():
                sessions.append(score_session(key, folder))
    return sessions


def main(argv: list[str] | None = None) -> int:
    here = Path(__file__).resolve().parent
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument(
        "--kit", type=Path, default=here.parent, help="the kit folder (contains testers/)"
    )
    ap.add_argument("--key", type=Path, default=here / "answer-key.json")
    args = ap.parse_args(argv)
    key = json.loads(args.key.read_text(encoding="utf-8"))
    sessions = collect(args.kit, key)
    if not sessions:
        print("no session folders found under testers/")
        return 2
    out = args.key.parent / "results"
    out.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    text = report(sessions, key)
    (out / f"results-{stamp}.md").write_text(text, encoding="utf-8", newline="\n")
    (out / f"results-{stamp}.json").write_text(
        json.dumps(sessions, indent=2), encoding="utf-8", newline="\n"
    )
    print(text)
    print(f"written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
