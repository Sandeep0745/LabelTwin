"""Reviewer timing study tool (review fix 6). See docs/timing-study/PROTOCOL.md.

  uv run python scripts/timing_study.py materials   # label register + product facts (both arms)
  uv run python scripts/timing_study.py answers     # facilitator-only answer key, from the oracle
  uv run python scripts/timing_study.py status      # which reviewer/task/field is still missing
  uv run python scripts/timing_study.py score       # score the sessions -> artifacts/timing_study/
  uv run python scripts/timing_study.py rehearsal --csv FILE --minutes R1-A=15,...  # dry run only
    -> artifacts/rehearsals/ (never read by the deck)

Tasks come from the frozen, hand-written answer key: never from LabelTwin's output.
"""

# ruff: noqa: E501  (markdown report templates)
import argparse
import csv
import io
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from labeltwin.compiler.simulate import baseline_label_states
from labeltwin.evaluation.oracle import OracleEvent, load_oracle
from labeltwin.evaluation.timing import (
    SessionScore,
    SubmissionError,
    expected_changes,
    parse_submission,
    score_session,
)
from labeltwin.rules.loader import Dataset, load_dataset
from labeltwin_api.config import REPO_ROOT

# Study v1 (2 reviewers, impact step only) and v2 (4 reviewers, the whole cycle: docs/timing-study-v2).
STUDIES = {
    "v1": {"tasks": {"A": "CE-04", "B": "CE-12"}, "docs": "timing-study", "data": "timing_study"},
    "v2": {
        "tasks": {"C": "CE-09", "D": "CE-13"},
        "docs": "timing-study-v2",
        "data": "timing_study_v2",
    },
}
TASKS = dict(STUDIES["v1"]["tasks"])  # type: ignore[arg-type]
STUDY = "v1"
# v2 artwork step: the text a reviewer must write for an element, from the change notice itself.
TASK_TEXT = {"D": {"CE_NOTIFIED_BODY_ID": "NB-DEMO-1111"}}
V2_SHEET_FIELDS = ("minutes_impact", "minutes_artwork", "minutes_proofread", "confidence")
TRAINING = "CE-01"  # Demo A: used for the untimed orientation in both methods
ORACLE = REPO_ROOT / "data" / "oracle_manifests" / "change_events_v1.yaml"
DOCS = REPO_ROOT / "docs" / "timing-study"
DATA = REPO_ROOT / "data" / "timing_study"
OUT_ROOT = REPO_ROOT / "artifacts" / "timing_study"


def use_study(name: str) -> None:
    """Point the module at study v1 (default) or v2: tasks and folders."""
    global TASKS, STUDY, DOCS, DATA, OUT_ROOT
    cfg = STUDIES[name]
    STUDY, TASKS = name, dict(cfg["tasks"])  # type: ignore[arg-type]
    DOCS, DATA = REPO_ROOT / "docs" / str(cfg["docs"]), REPO_ROOT / "data" / str(cfg["data"])
    OUT_ROOT = REPO_ROOT / "artifacts" / ("timing_study" if name == "v1" else "timing_study_v2")


def events(ds: Dataset) -> dict[str, OracleEvent]:
    return {e.id: e for e in load_oracle(ds, ORACLE, {"demo", "dev", "heldout"})}


def _printed(ds: Dataset, value: Any, language: str) -> str:
    if isinstance(value, dict) and "phrase_key" in value:
        phrase = ds.library.phrase(value["phrase_key"])
        tr = phrase.translations.get(language) if phrase else None
        return f"[phrase {value['phrase_key']}] {tr.text if tr else ''}"
    if isinstance(value, dict) and "symbol_key" in value:
        sym = ds.library.symbol(value["symbol_key"])
        return f"[symbol {value['symbol_key']}] {sym.meaning if sym else ''}"
    if isinstance(value, dict) and "text" in value:
        return str(value["text"])
    return str(value)


def _csv(rows: list[list[Any]]) -> str:
    buf = io.StringIO()
    csv.writer(buf, lineterminator="\n").writerows(rows)
    return buf.getvalue()


def materials(ds: Dataset) -> dict[str, str]:
    register: list[list[Any]] = [
        ["label_id", "sku", "pack_level", "market", "language", "element", "type", "printed_today"]
    ]
    for vid, label in sorted(baseline_label_states(ds).items()):
        v = label.variant
        for key, el in sorted(label.elements.items()):
            register.append(
                [
                    vid,
                    v.sku,
                    v.pack_level,
                    v.market,
                    v.language,
                    key,
                    el.element_type,
                    _printed(ds, el.value, v.language),
                ]
            )
    facts: list[list[Any]] = [["sku", "pack_level", "fact", "value"]]
    for sku in ds.family.skus:
        unit = ds.family.fact_view(sku.id, ds.baseline.revision, "unit")
        for k, val in sorted(unit.items()):
            if k in {"approved_gtin", "units_per_pack"}:
                continue
            facts.append([sku.id, "all", k, val])
        for pack in sku.pack_levels:
            view = ds.family.fact_view(sku.id, ds.baseline.revision, pack.level.value)
            for k in ("approved_gtin", "units_per_pack"):
                facts.append([sku.id, pack.level.value, k, view[k]])
    files = {"label_register.csv": _csv(register), "product_facts.csv": _csv(facts)}
    if STUDY == "v2":  # the by-hand arm proofreads against the rules (PROTOCOL.md)
        table: list[list[Any]] = [["rule", "market", "applies_when", "requires", "cited_clause"]]
        for r in sorted(ds.rules, key=lambda r: r.key):
            requires = "; ".join(
                f"{o.element_key} ({o.required_from_fact or o.required_phrase or o.required_symbol})"
                for o in r.obligations
            )
            table.append(
                [
                    r.key,
                    r.jurisdiction.value,
                    json.dumps(r.applicability.model_dump(mode="json", exclude_none=True)),
                    requires,
                    r.source.citation,
                ]
            )
        files["rule_table.csv"] = _csv(table)
    return files


def answers(ds: Dataset) -> str:
    ev = events(ds)
    lines = [
        "# Timing study: ANSWER KEY (facilitator only: never show to reviewers)",
        "",
        "> Generated by `scripts/timing_study.py answers` from the frozen, hand-written answer key",
        "> `data/oracle_manifests/change_events_v1.yaml` (written before any compiler code; human",
        "> spot-check pending, H-2). Not LabelTwin output.",
        "",
    ]
    for name, eid in [
        ("Training (untimed)", TRAINING),
        *[(f"Task {t}", e) for t, e in TASKS.items()],
    ]:
        e = ev[eid]
        exp = expected_changes(e)
        lines += [
            f"## {name}: {eid}, {e.title}",
            "",
            f"Change: `{json.dumps(e.change)}`",
            "",
            f"**Release decision:** {'HOLD (revise these labels before the effective date)' if exp else 'RELEASE (no label change)'}",
            "",
            f"**Affected labels: {len(exp)}**",
            "",
            "| Label | Changes |",
            "|---|---|",
        ]
        lines += [
            f"| {vid} | {', '.join(f'{a} {k}' for a, k in sorted(ch))} |"
            for vid, ch in sorted(exp.items())
        ]
        lines.append("")
    if STUDY == "v2":
        lines += [
            "## Notes for scoring (v2)",
            "",
            "- Score as in v1 (labels found, element changes, decision) AND the artwork step: for Task D",
            "  every affected label must carry the new notified body number NB-DEMO-1111 in its",
            "  `requested_edit`; a label without it counts as a wording error.",
            "- Task C removes the sterile indication on every label; there is no wording to check.",
            "- Pre-existing issues the change does not cause are not part of the answer (as in v1).",
            "- Record minutes per step and confidence (1-5) in the timing sheet; blank = not recorded.",
        ]
        return "\n".join(lines) + "\n"
    lines += [
        "## Notes for scoring",
        "",
        "- Pre-existing issues that the change does not cause (for example MARKETING_TAGLINE on US",
        "  unit pouches, LOT_NUMBER missing on EU shelf boxes) are not part of the answer; a reviewer",
        "  who lists them is not penalised for the label if it is otherwise correct, but the extra",
        "  element change counts as a correction.",
        "- Task B: EU labels do not print the manufacturer address today and no ACTIVE rule requires",
        "  it there (coverage gap M-11; the AI-originated EU rule is only proposed). A reviewer who",
        "  flags EU labels is scored 'extra' against this key; report it with this note, because",
        "  MDR Annex I 23.2(c) does require the address on EU labels.",
    ]
    return "\n".join(lines) + "\n"


REHEARSAL_BANNER = (
    "> **REHEARSAL, NOT STUDY DATA.** Answers were generated for a dry run and the minutes are "
    "invented (illustrative). This report only checks that the scorer can represent all four "
    "sessions. Never put these numbers in the deck or in any result."
)
SHEET_FIELDS = ("reviewer_role", "labelling_experience", "start", "end", "completed")


def _table(
    scores: list[SessionScore],
    roles: dict[str, str],
    not_collected: list[str],
    rehearsal: bool,
) -> str:
    lines = ["# Reviewer timing study: results", ""]
    if rehearsal:
        lines += [REHEARSAL_BANNER, ""]
    lines += [
        "Two reviewers, two comparable change tasks, each done once by hand and once with LabelTwin",
        "in crossed order (docs/timing-study/PROTOCOL.md). All sessions are shown, including",
        "stopped ones; n is tiny, so these are observations, not statistics. Correct answers: the",
        "frozen answer key. Minutes = end − start − recorded pauses.",
        "",
        "| Reviewer | Order | Task | Method | Minutes | Labels found | Missed | Flagged by mistake | "
        "Edit corrections | Release decision |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(scores, key=lambda s: (s.reviewer, s.order)):
        mins = "blank" if s.minutes is None else f"{s.minutes}"
        if not s.completed:
            mins += " (stopped)"
        role = roles.get(s.reviewer, "")
        lines.append(
            f"| {s.reviewer}{f' ({role})' if role else ''} | {s.order} | {s.task} | {s.method} | "
            f"{mins} | {s.labels_correct}/{s.labels_expected} | {len(s.missed)} | {len(s.extra)} | "
            f"{s.corrections_required} | {s.release_decision} "
            f"({'matches key' if s.release_correct else 'differs from key'}) |"
        )
    for name in not_collected:
        lines.append(f"| {name} | | | | not collected | | | | | |")
    lines += ["", "## Disagreements with the key (label by label)", ""]
    any_dis = False
    for s in sorted(scores, key=lambda s: (s.reviewer, s.order)):
        for d in s.disagreements:
            any_dis = True
            lines.append(
                f"- {s.reviewer} task {s.task} ({s.method}): `{d['label']}`: submitted "
                f"{', '.join(d['submitted']) or 'nothing'}; key expects "
                f"{', '.join(d['expected']) or 'no change'}"
            )
    if not any_dis:
        lines.append("- none")
    for method in ("manual", "labeltwin"):
        group = [s for s in scores if s.method == method]
        mins = ", ".join("blank" if s.minutes is None else f"{s.minutes}" for s in group) or "n/a"
        acc = ", ".join(f"{s.labels_correct}/{s.labels_expected}" for s in group) or "n/a"
        lines.append("")
        lines.append(f"- **{method}:** minutes {mins}; labels found {acc} (n={len(group)})")
    lines += [
        "",
        "**For slide 9 (observed, not extrapolated):** only genuine (non-rehearsal) sessions; any",
        "annual saving or cost figure stays labelled as an ASSUMPTION.",
    ]
    return "\n".join(lines) + "\n"


def wording_errors(task: str, raw: dict[str, Any], event: OracleEvent) -> int | None:
    """Task D: affected labels whose submission lacks the new notified body number. None if the
    task has no wording to check."""
    wanted = TASK_TEXT.get(task)
    if not wanted:
        return None
    errors = 0
    got = raw.get("affected") or {}
    for vid, changes in expected_changes(event).items():
        for _, element in changes:
            text = wanted.get(element)
            if text is None:
                continue
            edits = [
                str(c.get("requested_edit") or "")
                for c in got.get(vid) or []
                if c.get("element") == element
            ]
            errors += not any(text.lower() in e.lower() for e in edits)
    return errors


def _cell(x: dict[str, Any], key: str) -> str:
    return "blank" if x.get(key) is None else str(x[key])


def _extras_table(scores: list[SessionScore], extras: dict[tuple[str, str], dict[str, Any]]) -> str:
    lines = [
        "",
        "## Whole-cycle detail (study v2)",
        "",
        "| Reviewer | Task | Method | Impact min | Artwork min | Proofread min | Wording errors "
        "| Confidence (1-5) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for s in sorted(scores, key=lambda s: (s.reviewer, s.order)):
        x = extras.get((s.reviewer, s.task), {})
        wording = "n/a" if x.get("wording_errors") is None else x["wording_errors"]
        lines.append(
            f"| {s.reviewer} | {s.task} | {s.method} | {_cell(x, 'minutes_impact')} | "
            f"{_cell(x, 'minutes_artwork')} | {_cell(x, 'minutes_proofread')} | {wording} | "
            f"{_cell(x, 'confidence')} |"
        )
    return "\n".join(lines) + "\n"


def status(data: Path | None = None) -> list[str]:
    """Exactly which reviewer, task and field are still missing (blank values are left blank)."""
    data = data or DATA
    missing: list[str] = []
    sheet = list(csv.DictReader((data / "timing_sheet.csv").read_text("utf-8").splitlines()))
    for row in sheet:
        who = f"{row['reviewer']} task {row['task']} ({row['method']})"
        for f in SHEET_FIELDS + (V2_SHEET_FIELDS if STUDY == "v2" else ()):
            if not (row.get(f) or "").strip():
                missing.append(f"{who}: timing sheet '{f}'")
        sub_path = data / "submissions" / f"{row['reviewer']}-{row['task']}.yaml"
        if not sub_path.is_file():
            missing.append(
                f"{who}: submission form (label IDs, requested edits, release decision) "
                f"-> {sub_path.name}"
            )
            continue
        sub = yaml.safe_load(sub_path.read_text("utf-8")) or {}
        if not sub.get("release_decision"):
            missing.append(f"{who}: release decision")
        if "affected" not in sub:
            missing.append(f"{who}: affected labels (write {{}} if the reviewer wrote 'none')")
    return missing


def score(
    ds: Dataset,
    data: Path | None = None,
    out_root: Path | None = None,
    rehearsal: bool = False,
) -> Path:
    """Scores every session that has a submission; sessions without one are listed as not
    collected. A malformed submission is refused, never repaired."""
    data, out_root = data or DATA, out_root or OUT_ROOT
    ev = events(ds)
    variants = list(baseline_label_states(ds))
    sheet = list(csv.DictReader((data / "timing_sheet.csv").read_text("utf-8").splitlines()))
    scores, roles, problems, not_collected = [], {}, [], []
    extras: dict[tuple[str, str], dict[str, Any]] = {}
    for row in sheet:
        sub_path = data / "submissions" / f"{row['reviewer']}-{row['task']}.yaml"
        if not sub_path.is_file():
            not_collected.append(f"{row['reviewer']} task {row['task']} ({row['method']})")
            continue
        raw = yaml.safe_load(sub_path.read_text("utf-8"))
        try:
            sub = parse_submission(raw, variants)
        except SubmissionError as exc:
            problems.append(f"{sub_path.name}: {exc}")
            continue
        if (sub["task"], sub["method"]) != (row["task"], row["method"]):
            problems.append(f"{sub_path.name}: task/method differ from the timing sheet")
            continue
        if (row.get("reviewer_role") or "").strip():  # a blank cell never erases a role
            roles[row["reviewer"]] = row["reviewer_role"].strip()
        scores.append(score_session(ev[TASKS[row["task"]]], sub, row))
        if STUDY == "v2":
            extras[(row["reviewer"], row["task"])] = {
                "wording_errors": wording_errors(row["task"], raw, ev[TASKS[row["task"]]]),
                **{f: (row.get(f) or "").strip() or None for f in V2_SHEET_FIELDS},
            }
    if problems:
        raise SystemExit("Refused:\n  - " + "\n  - ".join(problems))
    if not scores:
        raise SystemExit("Nothing to score: no submissions yet (run `status`).")
    stamp = f"{datetime.now(UTC):%Y%m%d-%H%M%S}"
    out, n = out_root / stamp, 2
    while out.exists():  # never overwrite an earlier run, even within the same second
        out, n = out_root / f"{stamp}-{n}", n + 1
    out.mkdir(parents=True)
    payload = {
        "kind": "REHEARSAL (invented minutes)" if rehearsal else "GENUINE",
        "sessions": [s.as_dict() for s in scores],
        "not_collected": not_collected,
    }
    (out / "results.json").write_text(
        json.dumps(payload if rehearsal else [s.as_dict() for s in scores], indent=2) + "\n",
        "utf-8",
        newline="\n",
    )
    md = _table(scores, roles, not_collected, rehearsal)
    if extras:
        (out / "extras.json").write_text(
            json.dumps({f"{r}-{t}": v for (r, t), v in sorted(extras.items())}, indent=2) + "\n",
            "utf-8",
            newline="\n",
        )
        md += _extras_table(scores, extras)
    (out / "results.md").write_text(md, "utf-8", newline="\n")
    return out


METHODS_FROM_CSV = {"Register lookup": "manual", "LabelTwin engine": "labeltwin"}


def rehearsal(csv_path: Path, minutes_by_session: dict[tuple[str, str], int], out: Path) -> Path:
    """Turn the rehearsal CSV into a study-shaped data folder (R1/R2, no names) and score it.
    Placeholders become R1/R2 in order of appearance; minutes are the illustrative ones given."""
    rows = list(csv.DictReader(csv_path.read_text("utf-8").splitlines()))
    people: dict[str, str] = {}
    for r in rows:
        people.setdefault(r["Placeholder"], f"R{len(people) + 1}")
    data = out / "data"
    (data / "submissions").mkdir(parents=True)
    sessions: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rows:
        rid = people[r["Placeholder"]]
        key = (rid, r["Task"])
        sess = sessions.setdefault(
            key,
            {
                "reviewer": rid,
                "task": r["Task"],
                "method": METHODS_FROM_CSV[r["Scripted method"]],
                "order": r["Order"],
                "release_decision": r["Decision"],
                "affected": {},
            },
        )
        sess["affected"].setdefault(r["Label ID"], []).append(
            {"action": r["Action"], "element": r["Element"], "requested_edit": r["Requested edit"]}
        )
    sheet = [
        "reviewer,reviewer_role,labelling_experience,order,task,method,start,end,paused,"
        "completed,notes"
    ]
    for (rid, task), sess in sorted(sessions.items()):
        mins = minutes_by_session[(rid, task)]
        end = f"00:{mins:02d}:00"
        sheet.append(
            f"{rid},rehearsal placeholder,,{sess['order']},{task},{sess['method']},00:00:00,"
            f"{end},0,yes,ILLUSTRATIVE minutes from the rehearsal plan"
        )
        out_sess = {k: v for k, v in sess.items() if k != "order"}
        (data / "submissions" / f"{rid}-{task}.yaml").write_text(
            "# REHEARSAL ONLY: generated sample answers, not a reviewer's submission.\n"
            + yaml.safe_dump(out_sess, sort_keys=False, allow_unicode=True),
            "utf-8",
            newline="\n",
        )
    (data / "timing_sheet.csv").write_text("\n".join(sheet) + "\n", "utf-8", newline="\n")
    source = {
        "csv": csv_path.name,
        "csv_sha256": "sha256:" + __import__("hashlib").sha256(csv_path.read_bytes()).hexdigest(),
        "illustrative_minutes": {f"{r}-{t}": m for (r, t), m in sorted(minutes_by_session.items())},
        "note": "Names replaced by R1/R2. Minutes invented; script timings not recorded.",
    }
    (out / "SOURCE.json").write_text(json.dumps(source, indent=2) + "\n", "utf-8", newline="\n")
    return score(load_dataset(), data, out / "results", rehearsal=True)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("command", choices=["materials", "answers", "status", "score", "rehearsal"])
    ap.add_argument("--study", choices=sorted(STUDIES), default="v1", help="v1 (2 reviewers) or v2")
    ap.add_argument("--csv", type=Path, help="rehearsal CSV")
    ap.add_argument(
        "--minutes", default="", help="rehearsal minutes, e.g. R1-A=15,R1-B=22,R2-A=21,R2-B=16"
    )
    args = ap.parse_args()
    use_study(args.study)
    ds = load_dataset()
    folder = STUDIES[args.study]["docs"]
    if args.command == "materials":
        (DOCS / "materials").mkdir(parents=True, exist_ok=True)
        for name, text in materials(ds).items():
            (DOCS / "materials" / name).write_text(text, "utf-8", newline="\n")
            print(f"wrote docs/{folder}/materials/{name}")
    elif args.command == "answers":
        (DOCS / "ANSWER-KEY-facilitator-only.md").write_text(answers(ds), "utf-8", newline="\n")
        print(f"wrote docs/{folder}/ANSWER-KEY-facilitator-only.md")
    elif args.command == "status":
        missing = status()
        print("\n".join(f"- {m}" for m in missing) or "Everything collected.")
    elif args.command == "rehearsal":
        mins = {
            tuple(k.split("-")): int(v)
            for k, v in (pair.split("=") for pair in args.minutes.split(",") if pair)
        }
        out = REPO_ROOT / "artifacts" / "rehearsals" / f"timing-{datetime.now(UTC):%Y%m%d-%H%M%S}"
        print(f"Written to {rehearsal(args.csv, mins, out)}")  # type: ignore[arg-type]
    else:
        print(f"Written to {score(ds)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
