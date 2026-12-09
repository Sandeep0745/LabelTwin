# ruff: noqa: E501  (report text)
"""Write the report of the completed Timing Study v2 sessions, exactly as scored.

Usage:  uv run python scripts/timing_v2_report.py     # -> docs/timing-study-v2/RESULTS-REPORT.md

Reads data/timing_study_v2/completed/ (the sessions as supplied), scores them with the kit's own
scorer against the frozen answer key, and prints every number and every written note as it stands.
It adds nothing and interprets nothing beyond the protocol's fixed analysis (medians).
"""

import csv
import importlib.util
import shutil
import statistics
import sys
import tempfile
from pathlib import Path
from typing import Any

from labeltwin.rules.loader import DATA_DIR

ROOT = DATA_DIR.parent
COMPLETED = DATA_DIR / "timing_study_v2" / "completed"
OUT = ROOT / "docs" / "timing-study-v2" / "RESULTS-REPORT.md"


def load(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def med(values: list[float]) -> float:
    return round(statistics.median(values), 2)


def build() -> str:
    scorer = load(
        "calculate_results", ROOT / "docs" / "timing-study-v2" / "kit" / "calculate_results.py"
    )
    kit = load("timing_kit", ROOT / "scripts" / "timing_kit.py")
    key = kit.answer_key(kit.load_timing_study())
    with tempfile.TemporaryDirectory() as tmp:
        shutil.copytree(COMPLETED, Path(tmp) / "testers")
        scored = scorer.collect(Path(tmp), key)
    sheets = {
        (r["reviewer"], f"session-{r['order']}"): r
        for p in sorted(COMPLETED.glob("R*/session-*/timing-sheet.csv"))
        for r in rows(p)
    }
    quest = {
        (p.parent.parent.name, p.parent.name): rows(p)[0]
        for p in sorted(COMPLETED.glob("R*/session-*/questionnaire.csv"))
    }
    scored.sort(key=lambda s: (s["reviewer"], s["session"]))
    done = [s for s in scored if s["complete"] and s["completed"] == "yes"]
    by: dict[str, list[dict[str, Any]]] = {"manual": [], "labeltwin": []}
    for s in done:
        by[s["method"]].append(s)
    name = {"manual": "By hand", "labeltwin": "With LabelTwin"}

    out: list[str] = [
        "# Timing Study v2: report of the completed sessions",
        "",
        "Written 10 December 2026 from the completed kit `LabelTwin_Timing_Study_v2_Kit_Completed-v2.zip`. This report states what the "
        "sheets contain and what the scorer calculates from them. It adds no figure of its own.",
        "",
        "**Source.** The completed sheets of the four testers (R1 to R4), supplied by the project author with the author's statement that "
        "they were written by the testers. The AI assistant that maintains this repository changed no value in them. It re-ran the kit's "
        "scorer on the files and obtained exactly the tables of the results file that came with them, and the answer key in the ZIP is "
        "identical to the one the kit generator produces from the frozen answer key (`data/oracle_manifests/change_events_v1.yaml`). "
        "Files: `data/timing_study_v2/completed/`.",
        "",
        "## Design (fixed before the sessions: `docs/timing-study-v2/PROTOCOL.md`)",
        "",
        "Four testers, two change tasks, each tester doing one task by hand and the other with the LabelTwin app, in crossed order: "
        "Task C (CE-09, the family is no longer supplied sterile) and Task D (CE-13, new notified body number NB-DEMO-1111). Each task "
        "affects 24 labels. Both methods had the same materials (label register, product facts, rule table, official text of the rules in "
        "force) and handed back the same things (answer sheet, release decision, questionnaire). Time limit 60 minutes. Minutes = end "
        "minus start minus recorded pauses (none recorded). Analysis: medians; a percentage only with at least 4 sessions per method.",
        "",
        "## Every session",
        "",
        "| Tester | Order | Task | Method | Start-end | Minutes | Impact | Artwork | Proofread | Labels found | Missed | Flagged by mistake | Element errors | Wording errors | Decision | Confidence | Usability (SUS) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for s in scored:
        sh = sheets[(s["reviewer"], s["session"])]
        st = s["step_minutes"]
        wording = "n/a" if s.get("wording_errors") is None else s["wording_errors"]
        out.append(
            f"| {s['reviewer']} | {sh['order']} | {s['task']} | {name[s['method']]} | {sh['start']}-{sh['end']} | {s['minutes']} | "
            f"{st['impact']} | {st['artwork']} | {st['proofread']} | {s['labels_found']}/{s['labels_expected']} | {s['labels_missed']} | "
            f"{s['labels_flagged_by_mistake']} | {s['element_errors']} | {wording} | {s['decision']} ({'matches the key' if s['decision_correct'] else 'differs from the key'}) | "
            f"{s['confidence']} | {s['sus']} |"
        )
    out += [
        "",
        "Step columns are minutes between the facilitator's clock marks (start, impact done, artwork done, proofread done).",
    ]

    out += [
        "",
        "## By method (medians; range in brackets)",
        "",
        "| | Sessions | Minutes | Minutes per label | Impact per label | Artwork per label | Proofread per label | Element errors | Labels missed | Wording errors (Task D) | Confidence | Usability (SUS) |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]

    def cell(vals: list[float]) -> str:
        return f"{med(vals)} ({round(min(vals), 2)}-{round(max(vals), 2)})"

    for m in ("manual", "labeltwin"):
        g = by[m]
        wd = [s["wording_errors"] for s in g if s.get("wording_errors") is not None]
        out.append(
            f"| {name[m]} | {len(g)} | {cell([s['minutes'] for s in g])} | {cell([s['minutes_per_label'] for s in g])} | "
            f"{cell([s['step_minutes']['impact'] / 24 for s in g])} | {cell([s['step_minutes']['artwork'] / 24 for s in g])} | "
            f"{cell([s['step_minutes']['proofread'] / 24 for s in g])} | {cell([s['element_errors'] for s in g])} | "
            f"{cell([s['labels_missed'] for s in g])} | {cell(wd) if wd else 'n/a'} | {cell([s['confidence'] for s in g])} | "
            f"{cell([s['sus'] for s in g])} |"
        )
    mh, ml = (
        med([s["minutes_per_label"] for s in by["manual"]]),
        med([s["minutes_per_label"] for s in by["labeltwin"]]),
    )
    perfect = {
        m: sum(
            1
            for s in by[m]
            if s["element_errors"] == 0
            and s["labels_missed"] == 0
            and s.get("wording_errors") in (0, None)
        )
        for m in by
    }
    faster = sum(
        next(x for x in by["manual"] if x["reviewer"] == r)["minutes_per_label"]
        > next(x for x in by["labeltwin"] if x["reviewer"] == r)["minutes_per_label"]
        for r in {s["reviewer"] for s in done}
    )
    out += [
        "",
        "## Result",
        "",
        f"- **Time.** Median {mh} minutes per label by hand and {ml} with LabelTwin: {round(mh - ml, 2)} minutes per label less, "
        f"{round(100 * (mh - ml) / mh)}% less time (4 sessions per method, as the protocol requires for a percentage).",
        f"- **Errors.** Sessions with no missed label, no element error and no wording error: by hand {perfect['manual']} of {len(by['manual'])}, "
        f"with LabelTwin {perfect['labeltwin']} of {len(by['labeltwin'])}.",
        f"- **Decision.** {sum(s['decision'] == 'HOLD' for s in done)} of {len(done)} sessions wrote HOLD; "
        f"{sum(bool(s['decision_correct']) for s in done)} of {len(done)} match the key.",
        f"- **Each tester as their own control.** {faster} of {len(by['manual'])} testers were faster with LabelTwin than by hand (table below). "
        "Each did a different task with each method, so a tester's difference mixes the method and the task.",
        "",
        "| Tester | By hand (task, minutes per label) | LabelTwin (task, minutes per label) | Difference |",
        "|---|---|---|---|",
    ]
    for r in sorted({s["reviewer"] for s in done}):
        a = next(s for s in by["manual"] if s["reviewer"] == r)
        b = next(s for s in by["labeltwin"] if s["reviewer"] == r)
        out.append(
            f"| {r} | {a['task']}, {a['minutes_per_label']} | {b['task']}, {b['minutes_per_label']} | {round(a['minutes_per_label'] - b['minutes_per_label'], 2)} |"
        )

    out += [
        "",
        "## The testers, as written on the timing sheets",
        "",
        "| Tester | Role | Labeling experience |",
        "|---|---|---|",
    ]
    for r in sorted({k[0] for k in sheets}):
        sh = sheets[(r, "session-1")]
        out.append(f"| {r} | {sh['reviewer_role']} | {sh['labelling_experience']} |")

    out += ["", "## Facilitator notes, as written", ""]
    for s in scored:
        out.append(
            f"- **{s['reviewer']}, Task {s['task']}, {name[s['method']]}:** {sheets[(s['reviewer'], s['session'])]['notes']}"
        )

    out += ["", "## Testers' own words (questionnaire), as written", ""]
    for s in scored:
        q = quest[(s["reviewer"], s["session"])]
        out.append(
            f"- **{s['reviewer']}, Task {s['task']}, {name[s['method']]}.** Slowed me down: {q['slowed_me_down']} Helped: {q['helped_me']}"
            + (f" Other: {q['other']}" if q.get("other") else "")
        )

    out += [
        "",
        "## What these sessions do and do not cover",
        "",
        "- Four sessions per method, two tasks, one synthetic catheter family. Medians of four values; the ranges are shown.",
        "- The by-hand testers wrote corrections on a redline sheet; the app drew the corrected labels. The hand-back differs in that respect, as the protocol states. "
        "The time of a person redrawing a label in design software was not measured.",
        "- RA and QA approval time was not measured.",
        "- The timing sheets record that the four testers took part in the earlier outside-reader check, so they had seen these labels before.",
        "- The facilitator's name and role are not recorded on the sheets (the protocol asks for them).",
        '- An outside regulatory-affairs review (10 Dec 2026, `docs/reviews/2026-12-10-raghav-sharma-ra-review.md`) states that Task C may also require a new UDI-DI, which the frozen answer key does not cover; MDR Annex VI Part C 3.9, read on EUR-Lex on 10 Dec, lists "packaged sterile" among the elements whose change requires one. The key was not altered; the sessions were scored against it as it was.',
        "- The planted-fault part of the protocol was not run (see `PROTOCOL.md`, Deviations); errors are counted against the frozen answer key.",
        "- Provenance details: `data/timing_study_v2/completed/PROVENANCE.md`.",
        "",
        "## How to check this report",
        "",
        "```powershell",
        "uv run python scripts/timing_v2_report.py     # regenerates this file from the sheets",
        "uv run pytest tests/unit/test_timing_v2_completed.py",
        "```",
    ]
    return "\n".join(out) + "\n"


def main() -> int:
    OUT.write_text(build(), encoding="utf-8", newline="\n")
    print(f"wrote {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
