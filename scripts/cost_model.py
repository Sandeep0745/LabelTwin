# ruff: noqa: E501  (long report strings)
"""Time and cost per label change: by hand vs with VariantSafe (scorecard phase 1).

Inputs: data/cost_model/assumptions.yaml. MEASURED values are computed here from the study files
(timing study v1, outside reader check, cycle-time run); ASSUMPTION values come from the YAML and
are reported as such. Three scenarios: low (least favourable to VariantSafe), base, high.

    uv run python scripts/cost_model.py [--cycle <run folder>] [--out <folder>]
"""

import argparse
import csv
import json
import statistics
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from labeltwin_api.config import REPO_ROOT

ASSUMPTIONS = REPO_ROOT / "data/cost_model/assumptions.yaml"
TIMING_SHEET = REPO_ROOT / "data/timing_study/timing_sheet.csv"
READERS = REPO_ROOT / "docs/independent-test/results/20261209-081912/results.json"
CYCLE_DIR = REPO_ROOT / "artifacts/cycle_time"
TIMING_LABELS_PER_TASK = 8  # both timing-study tasks affect 8 labels (frozen answer key)
SCENARIOS = ("low", "base", "high")
STEPS = ("impact", "artwork", "proofread", "approval")


def _minutes(start: str, end: str) -> float:
    h1, m1, s1 = (int(x) for x in start.split(":"))
    h2, m2, s2 = (int(x) for x in end.split(":"))
    return ((h2 * 3600 + m2 * 60 + s2) - (h1 * 3600 + m1 * 60 + s1)) / 60


def timing_study(path: Path = TIMING_SHEET) -> dict[str, float]:
    """Minutes per affected label, by method, from completed sessions."""
    totals: dict[str, list[float]] = {}
    with path.open(encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            if row["completed"].strip().lower() != "yes":
                continue
            mins = _minutes(row["start"], row["end"])
            totals.setdefault(row["method"], []).append(mins / TIMING_LABELS_PER_TASK)
    return {k: round(sum(v) / len(v), 3) for k, v in totals.items()}


V2_DIR = REPO_ROOT / "data/timing_study_v2/completed"
V2_LABELS = 24  # both v2 tasks (CE-09, CE-13) affect 24 labels (frozen answer key)
V2_STEPS = ("impact", "artwork", "proofread")


def v2_steps(base: Path = V2_DIR) -> dict[str, Any] | None:
    """Median minutes per label for each step, by method, from the completed v2 sessions (medians
    as the protocol fixes). None if the sessions are not there: the model then uses its old inputs."""
    per: dict[str, dict[str, list[float]]] = {}
    for sheet in sorted(base.glob("R*/session-*/timing-sheet.csv")):
        with sheet.open(encoding="utf-8-sig") as f:
            row = next(csv.DictReader(f), None)
        if not row or row.get("completed", "").strip().lower() != "yes":
            continue
        marks = [
            row.get(k, "")
            for k in ("start", "impact_done_at", "artwork_done_at", "proofread_done_at")
        ]
        if not all(marks) or not row.get("method"):
            continue
        for i, step in enumerate(V2_STEPS):
            per.setdefault(row["method"], {}).setdefault(step, []).append(
                _minutes(marks[i], marks[i + 1]) / V2_LABELS
            )
    if not per.get("manual") or not per.get("labeltwin"):
        return None
    out: dict[str, Any] = {
        m: {s: round(statistics.median(v), 3) for s, v in steps.items()} for m, steps in per.items()
    }
    out["sessions"] = {m: len(steps["impact"]) for m, steps in per.items()}
    return out


def readers(path: Path = READERS) -> dict[str, Any]:
    d = json.loads(path.read_text(encoding="utf-8"))
    outside = [t for t in d["testers"] if t["outside"]]
    labels = d["app_counts"]["mistakes"] + d["app_counts"]["correct_labels"]
    found = sum(t["counts"]["found"] for t in outside)
    faults = sum(t["counts"]["mistakes"] for t in outside)
    app = d["app_counts"]
    minutes = [float(t["minutes"]) for t in outside]  # stored as text in the results file
    return {
        "n_readers": len(outside),
        "minutes": [int(x) if x.is_integer() else x for x in minutes],
        "min_per_label": round(sum(minutes) / len(outside) / labels, 3),
        "manual_catch": round(found / faults, 3),
        "manual_found": f"{found}/{faults}",
        "tool_catch": round((app["found"] + app["sent_to_review"]) / app["mistakes"], 3),
        "tool_found": f"{app['found']} found + {app['sent_to_review']} sent to review "
        f"/ {app['mistakes']}",
        "app_changed_since_lock": d.get("app_changed_since_lock"),
    }


def latest_cycle(base: Path = CYCLE_DIR) -> Path:
    runs = sorted(p for p in base.glob("*/results.json"))
    if not runs:
        raise SystemExit("no cycle-time run: run scripts/cycle_time.py first")
    return runs[-1].parent


def cycle(run: Path) -> dict[str, Any]:
    d = json.loads((run / "results.json").read_text(encoding="utf-8"))
    rows = [r for r in d["events"] if r.get("labels_affected")]
    drafted = [r for r in d["events"] if r.get("labels_drafted")]
    return {
        "run": run.name,
        "events_with_labels": len(rows),
        "labels_per_change": round(sum(r["labels_affected"] for r in rows) / len(rows), 2),
        "machine_s_per_label": d["meta"]["totals"]["seconds_per_label"],
        "events_completed": len(drafted),
        "events_stopped": [
            (r["event"], r["stopped_at"]) for r in d["events"] if r.get("stopped_at")
        ],
    }


def model(a: dict[str, Any], measured: dict[str, Any], scenario: str) -> dict[str, Any]:
    def v(node: dict[str, Any]) -> float:
        return float(node[scenario])

    s = a["steps"]
    n = measured["labels_per_change"]
    machine_min = measured["machine_s_per_label"] / 60
    manual = {
        "impact": measured["impact_manual"],
        "artwork": v(s["artwork"]["manual_min_per_label"]),
        "proofread": measured["proofread_manual"],
        "approval": v(s["approval"]["manual_min_per_label"]),
    }
    tool = {
        "impact": measured["impact_tool"],
        "artwork": v(s["artwork"]["tool_person_min_per_label"]) + machine_min,
        "proofread": v(s["proofread"]["tool_person_min_per_label"]),
        "approval": v(s["approval"]["tool_person_min_per_label"]),
    }
    v2 = measured.get("v2")
    if v2:  # whole-cycle sessions replace the by-hand and in-app times they measured
        manual["impact"] = v2["manual"]["impact"]
        manual["artwork"] = v2["manual"]["artwork"] + v(s["artwork"]["manual_redraw_min_per_label"])
        manual["proofread"] = v2["manual"]["proofread"]
        tool["impact"] = v2["labeltwin"]["impact"]
        tool["artwork"] = v2["labeltwin"]["artwork"]  # includes the machine's time
        tool["proofread"] = v2["labeltwin"]["proofread"]
    man_h = sum(manual.values()) * n / 60
    tool_h = sum(tool.values()) * n / 60
    q, e = a["quality"], a["economics"]
    faults = v(q["faults_per_change"])
    esc_manual = faults * (1 - measured["manual_catch"])
    esc_tool = faults * (1 - measured["tool_catch"])
    changes, rate, esc_cost = (
        v(e["changes_per_year"]),
        v(e["cost_per_person_hour"]),
        v(q["cost_per_escaped_fault"]),
    )
    return {
        "scenario": scenario,
        "per_label_min": {"manual": manual, "tool": tool},
        "hours_per_change": {"manual": round(man_h, 2), "tool": round(tool_h, 2)},
        "time_saved_pct": round(100 * (1 - tool_h / man_h), 1),
        "hours_per_year": {"manual": round(man_h * changes), "tool": round(tool_h * changes)},
        "people_cost_per_year": {
            "manual": round(man_h * changes * rate),
            "tool": round(tool_h * changes * rate),
        },
        "escaped_faults_per_year": {
            "manual": round(esc_manual * changes, 1),
            "tool": round(esc_tool * changes, 1),
        },
        "escape_cost_per_year": {
            "manual": round(esc_manual * changes * esc_cost),
            "tool": round(esc_tool * changes * esc_cost),
        },
    }


def _inr(x: float) -> str:
    return f"{x:,.0f}"


def markdown(measured: dict[str, Any], results: list[dict[str, Any]]) -> str:
    base = next(r for r in results if r["scenario"] == "base")
    pm = base["per_label_min"]
    basis = {
        "impact": ("MEASURED", "MEASURED"),
        "artwork": ("ASSUMPTION", "ASSUMPTION + MEASURED machine time"),
        "proofread": ("MEASURED", "ASSUMPTION"),
        "approval": ("ASSUMPTION", "ASSUMPTION (same both ways)"),
    }
    if measured.get("v2"):
        basis = {
            "impact": ("MEASURED (study v2)", "MEASURED (study v2)"),
            "artwork": ("MEASURED redline + ASSUMPTION redraw", "MEASURED (study v2)"),
            "proofread": ("MEASURED (study v2)", "MEASURED (study v2)"),
            "approval": ("ASSUMPTION", "ASSUMPTION (same both ways)"),
        }
    out = [
        "# Time and cost per label change: by hand vs with VariantSafe",
        "",
        "Synthetic family, small studies: an **estimate**, not a field result. MEASURED numbers "
        "come from the study files named below; ASSUMPTION numbers are team estimates that the "
        "v2 timing study must replace before anyone quotes them as results.",
        "",
        "## Measured inputs",
        "",
        f"- Labels affected per change: **{measured['labels_per_change']}** (mean over "
        f"{measured['events_with_labels']} change events with affected labels; cycle-time run "
        f"{measured['cycle_run']}).",
        f"- Machine time per label (impact, draw, read back, check): "
        f"**{measured['machine_s_per_label']} s** ({measured['events_completed']} events ran the "
        "full cycle; stopped events are listed in the cycle-time results).",
        f"- Impact by hand: **{measured['impact_manual']} min/label**; with the tool "
        f"**{measured['impact_tool']} min/label** (timing study v1, 2 reviewers: no saving on "
        "this step).",
        f"- Proofreading by hand: **{measured['proofread_manual']} min/label**; "
        f"{measured['n_readers']} outside readers took {measured['reader_minutes']} min for 12 "
        f"labels and caught **{measured['manual_found']}** seeded faults. The app: "
        f"**{measured['tool_found']}**, none passed silently"
        + (" (the app changed after the test was locked)." if measured["app_changed"] else "."),
        "",
        *(
            [
                f"- **Timing study v2** (data/timing_study_v2/completed; {measured['v2']['sessions']} "
                f"sessions by method; medians, 24 labels per task): by hand {measured['v2']['manual']}, "
                f"with the app {measured['v2']['labeltwin']} (minutes per label for impact, artwork "
                "and proofread). These replace the v1 impact times and the proofreading and tool-side "
                "assumptions above. **Provenance:** compiled by the project author from sessions the "
                "author states were run by real people; not independently verified, facilitator not "
                "recorded, all four reviewers had seen the labels before "
                "(data/timing_study_v2/completed/PROVENANCE.md).",
                "- **Not measured:** a person redrawing a corrected label in design software. By hand the "
                "reviewers wrote a redline sheet; the app drew the labels. That redraw stays an "
                "ASSUMPTION and is added to the by-hand artwork time.",
            ]
            if measured.get("v2")
            else []
        ),
        "",
        "## Minutes per affected label (base scenario)",
        "",
        "| Step | By hand | Basis | With VariantSafe | Basis |",
        "|---|---|---|---|---|",
    ]
    for step in STEPS:
        out.append(
            f"| {step} | {pm['manual'][step]:.2f} | {basis[step][0]} | {pm['tool'][step]:.2f} | "
            f"{basis[step][1]} |"
        )
    out += [
        f"| **total** | **{sum(pm['manual'].values()):.2f}** | | "
        f"**{sum(pm['tool'].values()):.2f}** | |",
        "",
        "## Per change and per year",
        "",
        "| Scenario | Hours per change (hand / tool) | Time saved | Person-hours per year | "
        "People cost per year, INR | Escaped faults per year | Escape cost per year, INR |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in results:
        h, y, c = r["hours_per_change"], r["hours_per_year"], r["people_cost_per_year"]
        f, ec = r["escaped_faults_per_year"], r["escape_cost_per_year"]
        out.append(
            f"| {r['scenario']} | {h['manual']} / {h['tool']} | {r['time_saved_pct']}% | "
            f"{y['manual']} / {y['tool']} | {_inr(c['manual'])} / {_inr(c['tool'])} | "
            f"{f['manual']} / {f['tool']} | {_inr(ec['manual'])} / {_inr(ec['tool'])} |"
        )
    out += [
        "",
        "**low** = every assumption least favourable to VariantSafe. Approval time is assumed "
        "equal in both arms: no saving is claimed for RA and QA review.",
        "",
        "## What is not shown yet",
        "",
        *(
            [
                "- Approval (RA and QA) time is an ASSUMPTION, equal in both arms: with it included, the "
                "saving on the whole job is much smaller than the saving on the steps the study timed.",
                "- The by-hand redraw time is an ASSUMPTION and drives most of the by-hand total.",
            ]
            if measured.get("v2")
            else [
                "- Artwork and tool-side proofreading minutes are ASSUMPTIONS. The v2 timing study "
                "(docs/timing-study-v2/PROTOCOL.md) measures them on the full cycle."
            ]
        ),
        "- Escape cost and faults per change are ASSUMPTIONS; the catch rates are MEASURED on 12 "
        "seeded labels and 4 readers, far too few for a precise rate.",
        "- One synthetic family; real portfolios and real reviewers may differ.",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cycle", help="cycle-time run folder (default: latest)")
    ap.add_argument("--out", default=str(REPO_ROOT / "artifacts/cost_model"))
    args = ap.parse_args()
    a = yaml.safe_load(ASSUMPTIONS.read_text(encoding="utf-8"))
    ts, rd = timing_study(), readers()
    v2 = v2_steps()
    cy = cycle(Path(args.cycle) if args.cycle else latest_cycle())
    measured = {
        "labels_per_change": cy["labels_per_change"],
        "events_with_labels": cy["events_with_labels"],
        "events_completed": cy["events_completed"],
        "machine_s_per_label": cy["machine_s_per_label"],
        "cycle_run": cy["run"],
        "impact_manual": ts["manual"],
        "impact_tool": ts["labeltwin"],
        "proofread_manual": rd["min_per_label"],
        "n_readers": rd["n_readers"],
        "reader_minutes": ", ".join(str(x) for x in rd["minutes"]),
        "manual_catch": rd["manual_catch"],
        "manual_found": rd["manual_found"],
        "tool_catch": rd["tool_catch"],
        "tool_found": rd["tool_found"],
        "app_changed": rd["app_changed_since_lock"],
        "v2": v2,
    }
    results = [model(a, measured, s) for s in SCENARIOS]
    run_id = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    out = Path(args.out) / run_id
    out.mkdir(parents=True, exist_ok=True)
    payload = {"run_id": run_id, "measured": measured, "scenarios": results}
    (out / "results.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
    (out / "results.md").write_text(markdown(measured, results), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
