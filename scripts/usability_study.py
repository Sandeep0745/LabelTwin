"""Usability study tool. See docs/usability-study/PROTOCOL.md; column rules in
data/usability_study/schema.json.

  uv run python scripts/usability_study.py status   # planned rows and fields still empty
  uv run python scripts/usability_study.py check    # validate every sheet; exit 1 on any problem
  uv run python scripts/usability_study.py score    # check, then write artifacts/usability_study/<run>/

Results count GENUINE rows only. PILOT rows are reported as excluded. SIMULATED rows are refused
in data/usability_study/; a SIMULATED folder elsewhere (--data) is scored into
artifacts/rehearsals/, never into artifacts/usability_study/. A sheet with problems is refused,
never repaired. No percentages or means are produced (n <= 5): counts and medians only.
"""

# ruff: noqa: E501  (markdown report templates)
import argparse
import csv
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from statistics import median
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
DATA = REPO_ROOT / "data" / "usability_study"
SCHEMA = DATA / "schema.json"
OUT_ROOT = REPO_ROOT / "artifacts" / "usability_study"
REHEARSAL_ROOT = REPO_ROOT / "artifacts" / "rehearsals"

FILES = [
    "participants.csv",
    "task_results.csv",
    "observations.csv",
    "questionnaire.csv",
    "findings.csv",
]
TASKS = ["T1", "T2", "T3", "T4", "T5", "T6"]
TASK_NAMES = {
    "T1": "find affected labels",
    "T2": "explain why",
    "T3": "draft and compare",
    "T4": "approve and release",
    "T5": "defect blocked",
    "T6": "audit record",
}
FAILED = ("WRONG_RESULT", "ABANDONED", "TIMED_OUT")

Row = dict[str, str]


@dataclass
class Sheets:
    rows: dict[str, list[Row]]
    data_dir: Path
    problems: list[str] = field(default_factory=list)


def load_schema(path: Path = SCHEMA) -> dict[str, Any]:
    schema: dict[str, Any] = json.loads(path.read_text("utf-8"))
    return schema


def read_sheets(data: Path) -> Sheets:
    rows: dict[str, list[Row]] = {}
    for name in FILES:
        p = data / name
        if not p.is_file():
            rows[name] = []
            continue
        with p.open(encoding="utf-8", newline="") as fh:
            rows[name] = [
                {k: (v or "").strip() for k, v in r.items() if k is not None}
                for r in csv.DictReader(fh)
            ]
    return Sheets(rows, data)


def is_planned_blank(name: str, row: Row) -> bool:
    """A planned task_results row (only participant and task filled) is 'not collected', not an error."""
    return name == "task_results.csv" and not any(
        v for k, v in row.items() if k not in ("participant", "task")
    )


def sus_score(row: Row) -> float:
    """SUS: odd items (score - 1), even items (5 - score), sum x 2.5 (Brooke, 1996)."""
    total = 0
    for i in range(1, 11):
        v = int(row[f"sus_{i}"])
        total += (v - 1) if i % 2 else (5 - v)
    return total * 2.5


def _check_value(col: str, rule: dict[str, Any], value: str) -> str | None:
    if value == "":
        return "required but empty" if rule.get("required") else None
    if "enum" in rule and value not in rule["enum"]:
        return f"'{value}' not one of {rule['enum']}"
    kind = rule.get("type")
    if kind in ("integer", "number"):
        try:
            num: float = int(value) if kind == "integer" else float(value)
        except ValueError:
            return f"'{value}' is not an {kind}"
        if "minimum" in rule and num < rule["minimum"]:
            return f"{value} < {rule['minimum']}"
        if "maximum" in rule and num > rule["maximum"]:
            return f"{value} > {rule['maximum']}"
    if kind == "date":
        try:
            date.fromisoformat(value)
        except ValueError:
            return f"'{value}' is not a YYYY-MM-DD date"
    if "pattern" in rule and not re.fullmatch(rule["pattern"], value):
        return f"'{value}' does not match {rule['pattern']}"
    return None


def check(sheets: Sheets, schema: dict[str, Any], default_folder: bool = True) -> list[str]:
    """Every problem in every sheet, as 'file row N: column: message'. Empty list = clean."""
    probs: list[str] = []
    for name in FILES:
        spec = schema["files"][name]
        cols: dict[str, dict[str, Any]] = spec["columns"]
        path = sheets.data_dir / name
        if not path.is_file():
            probs.append(f"{name}: file missing")
            continue
        with path.open(encoding="utf-8", newline="") as fh:
            header = next(csv.reader(fh), [])
        if header != list(cols):
            probs.append(f"{name}: header {header} differs from schema {list(cols)}")
            continue
        seen: set[tuple[str, ...]] = set()
        for i, row in enumerate(sheets.rows[name], start=2):
            where = f"{name} row {i}"
            key = tuple(row[k] for k in spec["key"])
            if key in seen:
                probs.append(f"{where}: duplicate key {key}")
            seen.add(key)
            if is_planned_blank(name, row):
                continue
            if row.get("provenance") == "SIMULATED":
                if default_folder:
                    probs.append(
                        f"{where}: SIMULATED rows are not allowed in data/usability_study/ (use artifacts/rehearsals/)"
                    )
                rules = {**cols, "provenance": {"enum": ["SIMULATED"], "required": True}}
            else:
                rules = cols
            for col, rule in rules.items():
                msg = _check_value(col, rule, row.get(col, ""))
                if msg:
                    probs.append(f"{where}: {col}: {msg}")
    if probs:
        return probs  # cross-sheet checks assume well-formed rows
    probs += _cross_checks(sheets)
    return probs


def _cross_checks(sheets: Sheets) -> list[str]:
    probs: list[str] = []
    people = {r["participant"]: r["provenance"] for r in sheets.rows["participants.csv"]}
    provs = {p for p in people.values()} | {
        r["provenance"] for n in FILES for r in sheets.rows[n] if r.get("provenance")
    }
    if "SIMULATED" in provs and provs - {"SIMULATED"}:
        probs.append(
            "SIMULATED rows are mixed with GENUINE/PILOT rows: keep them in separate folders"
        )

    def known(name: str, i: int, row: Row) -> None:
        p = row["participant"]
        if p not in people:
            probs.append(f"{name} row {i}: participant {p} is not in participants.csv")
        elif row.get("provenance") and row["provenance"] != people[p]:
            probs.append(
                f"{name} row {i}: provenance {row['provenance']} differs from participants.csv ({people[p]})"
            )

    for i, r in enumerate(sheets.rows["task_results.csv"], start=2):
        if is_planned_blank("task_results.csv", r):
            continue
        known("task_results.csv", i, r)
        where = f"task_results.csv row {i}"
        if r["outcome"] == "NOT_ATTEMPTED":
            if not r["notes"]:
                probs.append(f"{where}: NOT_ATTEMPTED needs the reason in notes")
        else:
            for col in ("seconds", "seq"):
                if not r[col]:
                    probs.append(f"{where}: {col} is required unless NOT_ATTEMPTED")
        if r["outcome"] == "SUCCESS" and r["assists"] and int(r["assists"]) > 0:
            probs.append(
                f"{where}: {r['assists']} assist(s) given, so the outcome cannot be SUCCESS (use SUCCESS_ASSISTED)"
            )
        if r["outcome"] == "SUCCESS_ASSISTED" and r["assists"] and int(r["assists"]) == 0:
            probs.append(f"{where}: SUCCESS_ASSISTED with 0 assists")
    obs = {r["obs_id"]: r for r in sheets.rows["observations.csv"]}
    for i, r in enumerate(sheets.rows["observations.csv"], start=2):
        known("observations.csv", i, r)
        if r["type"] == "POSITIVE_SPECIFIC" and r["severity"] != "0":
            probs.append(f"observations.csv row {i}: POSITIVE_SPECIFIC must have severity 0")
        if r["type"] == "ASSIST_GIVEN" and r["task"].startswith("T"):
            tr = [
                t
                for t in sheets.rows["task_results.csv"]
                if (t["participant"], t["task"]) == (r["participant"], r["task"])
            ]
            if tr and tr[0]["outcome"] == "SUCCESS":
                probs.append(
                    f"observations.csv row {i}: assist logged but {r['participant']} {r['task']} is SUCCESS"
                )
    for i, r in enumerate(sheets.rows["questionnaire.csv"], start=2):
        known("questionnaire.csv", i, r)
        if r["sus_score"] and float(r["sus_score"]) != sus_score(r):
            probs.append(
                f"questionnaire.csv row {i}: sus_score {r['sus_score']} but items give {sus_score(r)}"
            )
    for i, r in enumerate(sheets.rows["findings.csv"], start=2):
        where = f"findings.csv row {i}"
        ids = r["obs_ids"].split()
        missing = [o for o in ids if o not in obs]
        if missing:
            probs.append(f"{where}: unknown observation(s) {missing}")
            continue
        real = [obs[o] for o in ids if obs[o]["provenance"] in ("GENUINE", "SIMULATED")]
        if not real:
            probs.append(f"{where}: no supporting observation from a counted (non-PILOT) session")
            continue
        affected = len({o["participant"] for o in real})
        if int(r["participants_affected"]) != affected:
            probs.append(
                f"{where}: participants_affected {r['participants_affected']} but its observations involve {affected}"
            )
        if int(r["participants_affected"]) > int(r["participants_total"]):
            probs.append(f"{where}: participants_affected > participants_total")
        top = max(int(o["severity"]) for o in real)
        if int(r["severity"]) != top:
            probs.append(
                f"{where}: severity {r['severity']} but its highest observation severity is {top}"
            )
        if r["status"].startswith("FIXED") and not r["fix_commit"]:
            probs.append(f"{where}: {r['status']} needs fix_commit")
        for o in ids:
            if obs[o]["finding_id"] and obs[o]["finding_id"] != r["finding_id"]:
                probs.append(f"{where}: {o} is tagged {obs[o]['finding_id']} in observations.csv")
    return probs


def status(sheets: Sheets) -> list[str]:
    missing: list[str] = []
    if not sheets.rows["participants.csv"]:
        missing.append("participants.csv: no participants yet")
    for r in sheets.rows["task_results.csv"]:
        if is_planned_blank("task_results.csv", r):
            missing.append(f"{r['participant']} {r['task']}: not collected")
    have_q = {r["participant"] for r in sheets.rows["questionnaire.csv"]}
    for r in sheets.rows["participants.csv"]:
        if r["participant"] not in have_q:
            missing.append(f"{r['participant']}: questionnaire not entered")
    if sheets.rows["observations.csv"] and not sheets.rows["findings.csv"]:
        missing.append("findings.csv: observations not yet grouped into findings")
    return missing


def _med(values: list[float]) -> str:
    if not values:
        return "—"
    m = median(values)
    return f"{m:g}"


def summarise(sheets: Sheets) -> dict[str, Any]:
    """Counts and medians from the counted rows (GENUINE, or SIMULATED in a rehearsal folder)."""
    people = sheets.rows["participants.csv"]
    counted = {r["participant"] for r in people if r["provenance"] != "PILOT"}
    pilots = sorted(r["participant"] for r in people if r["provenance"] == "PILOT")
    provs = {r["provenance"] for r in people if r["provenance"] != "PILOT"}
    tasks = []
    for t in TASKS:
        rows = [
            r
            for r in sheets.rows["task_results.csv"]
            if r["task"] == t
            and r["participant"] in counted
            and not is_planned_blank("task_results.csv", r)
        ]
        attempted = [r for r in rows if r["outcome"] != "NOT_ATTEMPTED"]
        oc = Counter(r["outcome"] for r in rows)
        tasks.append(
            {
                "task": t,
                "name": TASK_NAMES[t],
                "recorded": len(rows),
                "attempted": len(attempted),
                "success_unaided": oc["SUCCESS"],
                "success_assisted": oc["SUCCESS_ASSISTED"],
                "failed": {k: oc[k] for k in FAILED if oc[k]},
                "not_attempted": oc["NOT_ATTEMPTED"],
                "median_seconds": median([int(r["seconds"]) for r in attempted])
                if attempted
                else None,
                "median_seq": median([int(r["seq"]) for r in attempted]) if attempted else None,
                "assists": sum(int(r["assists"]) for r in rows),
            }
        )
    sus = {
        r["participant"]: sus_score(r)
        for r in sheets.rows["questionnaire.csv"]
        if r["participant"] in counted
    }
    obs = [o for o in sheets.rows["observations.csv"] if o["participant"] in counted]
    findings = sorted(
        sheets.rows["findings.csv"],
        key=lambda f: (-int(f["severity"]), -int(f["participants_affected"]), f["finding_id"]),
    )
    positives = [
        {k: o[k] for k in ("obs_id", "participant", "task", "screen", "evidence", "quote_kind")}
        for o in obs
        if o["type"] == "POSITIVE_SPECIFIC"
    ]
    return {
        "provenance": sorted(provs) or ["NONE"],
        "participants": sorted(counted),
        "pilots_excluded": pilots,
        "roles": {
            r["participant"]: {
                "role": r["role"],
                "experience": r["experience"],
                "prior_exposure": r["prior_exposure"],
            }
            for r in people
            if r["participant"] in counted
        },
        "tasks": tasks,
        "sus": sus,
        "sus_median": median(sus.values()) if sus else None,
        "observations_by_type": dict(Counter(o["type"] for o in obs).most_common()),
        "observations_by_screen": dict(Counter(o["screen"] for o in obs).most_common()),
        "findings": findings,
        "positives": positives,
        "open_answers": [
            {k: r[k] for k in ("participant", "open_useful", "open_frustrating", "open_change")}
            for r in sheets.rows["questionnaire.csv"]
            if r["participant"] in counted
        ],
    }


def report(s: dict[str, Any]) -> str:
    n = len(s["participants"])
    simulated = s["provenance"] == ["SIMULATED"]
    lines = [
        "# Usability study results",
        "",
        f"Generated {datetime.now(UTC):%Y-%m-%d %H:%M} UTC by `scripts/usability_study.py score` from `data/usability_study/`.",
        f"Provenance of counted rows: {', '.join(s['provenance'])}."
        + (" Not study data: produced to test the scorer." if simulated else ""),
        f"Participants counted: {n} ({', '.join(s['participants']) or 'none'}). Pilot sessions excluded: {', '.join(s['pilots_excluded']) or 'none'}.",
        "Counts only (n is small): no percentages or means.",
        "",
        "## Participants",
        "",
        "| Participant | Role | Experience | Prior exposure |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| {p} | {r['role']} | {r['experience']} | {r['prior_exposure']} |"
        for p, r in s["roles"].items()
    ]
    lines += [
        "",
        "## Task results",
        "",
        "| Task | Attempted | Unaided success | Assisted success | Wrong / abandoned / timed out | Not attempted | Assists | Median time (s) | Median SEQ (1–7) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for t in s["tasks"]:
        failed = (
            ", ".join(f"{k.lower().replace('_', ' ')} {v}" for k, v in t["failed"].items()) or "0"
        )
        lines.append(
            f"| {t['task']} {t['name']} | {t['attempted']} | {t['success_unaided']} of {t['attempted']} | "
            f"{t['success_assisted']} | {failed} | {t['not_attempted']} | {t['assists']} | "
            f"{_med([t['median_seconds']] if t['median_seconds'] is not None else [])} | "
            f"{_med([t['median_seq']] if t['median_seq'] is not None else [])} |"
        )
    lines += ["", "## System Usability Scale", ""]
    if s["sus"]:
        lines += [
            ", ".join(f"{p}: {v:g}" for p, v in s["sus"].items())
            + f". Median {s['sus_median']:g} (n = {len(s['sus'])}; indicative only)."
        ]
    else:
        lines += ["No questionnaires entered."]
    lines += ["", "## Findings (most severe first)", ""]
    if s["findings"]:
        lines += [
            "| ID | Finding | Severity | Participants | Screen | Evidence | Suggested fix | Status |",
            "|---|---|---|---|---|---|---|---|",
        ]
        for f in s["findings"]:
            lines.append(
                f"| {f['finding_id']} | {f['title']} | {f['severity']} | {f['participants_affected']} of {f['participants_total']} | "
                f"{f['screen']} | {f['obs_ids']} | {f['suggested_fix']} | {f['status']}{(' ' + f['fix_commit']) if f['fix_commit'] else ''} |"
            )
    else:
        lines += ["No findings grouped yet."]
    lines += ["", "## Observations by type", ""]
    lines += [f"- {k}: {v}" for k, v in s["observations_by_type"].items()] or ["None recorded."]
    lines += ["", "## Observations by screen", ""]
    lines += [f"- {k}: {v}" for k, v in s["observations_by_screen"].items()] or ["None recorded."]
    lines += ["", "## What participants valued, with their reason", ""]
    if s["positives"]:
        for p in s["positives"]:
            text = (
                f'"{p["evidence"]}"'
                if p["quote_kind"] == "verbatim"
                else f"{p['evidence']} ({p['quote_kind']})"
            )
            lines.append(f"- {p['obs_id']} {p['participant']} {p['task']} ({p['screen']}): {text}")
    else:
        lines.append("No POSITIVE_SPECIFIC observations recorded.")
    lines += ["", "## Open answers (participants' own words)", ""]
    for a in s["open_answers"]:
        parts = [
            f"useful: {a['open_useful']}" if a["open_useful"] else "",
            f"frustrating: {a['open_frustrating']}" if a["open_frustrating"] else "",
            f"change: {a['open_change']}" if a["open_change"] else "",
        ]
        body = "; ".join(x for x in parts if x)
        if body:
            lines.append(f"- {a['participant']}: {body}")
    if not any(
        any(a[k] for k in ("open_useful", "open_frustrating", "open_change"))
        for a in s["open_answers"]
    ):
        lines.append("None written.")
    lines += [
        "",
        "## Not computed here",
        "",
        "Pre-registered hypotheses H1–H8 (`docs/usability-study/EVIDENCE-SUMMARY.md` §7) are judged by hand against the observations above.",
        "",
    ]
    return "\n".join(lines)


def score(data: Path = DATA, out_root: Path | None = None, schema_path: Path = SCHEMA) -> Path:
    sheets = read_sheets(data)
    default_folder = data.resolve() == DATA.resolve()
    probs = check(sheets, load_schema(schema_path), default_folder)
    if probs:
        raise SystemExit("Refused (run `check`):\n  - " + "\n  - ".join(probs))
    s = summarise(sheets)
    if not s["participants"]:
        raise SystemExit("Nothing to score: no counted participants yet (run `status`).")
    simulated = s["provenance"] == ["SIMULATED"]
    stamp = f"{datetime.now(UTC):%Y%m%d-%H%M%S}"
    if out_root is None:
        out_root = REHEARSAL_ROOT if simulated else OUT_ROOT
        if simulated:
            stamp = f"usability-{stamp}"
    out, n = out_root / stamp, 2
    while out.exists():  # never overwrite an earlier run
        out, n = out_root / f"{stamp}-{n}", n + 1
    out.mkdir(parents=True)
    (out / "results.json").write_text(
        json.dumps(s, indent=2, ensure_ascii=False) + "\n", "utf-8", newline="\n"
    )
    (out / "results.md").write_text(report(s), "utf-8", newline="\n")
    return out


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("command", choices=["status", "check", "score"])
    ap.add_argument(
        "--data", type=Path, default=DATA, help="sheet folder (default data/usability_study)"
    )
    args = ap.parse_args()
    sheets = read_sheets(args.data)
    if args.command == "status":
        missing = status(sheets)
        print("\n".join(f"- {m}" for m in missing) or "Everything collected.")
    elif args.command == "check":
        probs = check(sheets, load_schema(), args.data.resolve() == DATA.resolve())
        print("\n".join(f"- {p}" for p in probs) or "All sheets valid.")
        return 1 if probs else 0
    else:
        print(f"Written to {score(args.data)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
