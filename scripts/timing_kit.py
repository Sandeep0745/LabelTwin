# ruff: noqa: E501  (long prose strings for the printed kit)
"""Build the ready-to-use testing kit for Timing Study v2 as one ZIP.

Usage:  uv run python scripts/timing_kit.py [--out artifacts/timing_kit_v2]

Writes <out>/TimingStudy_v2_Kit/ and <out>/LabelTwin_Timing_Study_v2_Kit.zip:

  testers/R1..R4/   one folder per tester: START-HERE, shared materials (register, product facts,
                    rule table, official text of the active rules), two session folders each with
                    change notice, instructions, blank answer sheet, release decision, timing sheet
                    and questionnaire. NO answers anywhere in here.
  facilitator-only/ frozen answer key, scoring instructions, protocol, facilitator script,
                    consent text, crossover schedule and calculate_results.py.

Both methods get the same inputs (materials) and hand back the same deliverables (answer sheet,
decision, questionnaire). The app arm only adds the app. Nothing here is a result: every sheet is
blank. The answer key comes from the frozen, hand-written oracle, never from LabelTwin's output.
"""

import argparse
import csv
import hashlib
import importlib.util
import io
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path
from typing import Any

from labeltwin.evaluation.timing import expected_changes
from labeltwin.rules.loader import DATA_DIR, load_dataset

ROOT = DATA_DIR.parent
V2 = ROOT / "docs" / "timing-study-v2"
ORACLE = DATA_DIR / "oracle_manifests" / "change_events_v1.yaml"
ZIP_NAME = "LabelTwin_Timing_Study_v2_Kit.zip"
KIT = "TimingStudy_v2_Kit"
TASKS = {"C": "CE-09", "D": "CE-13"}
TRAINING = "CE-01"
# PROTOCOL.md "Design": 4 reviewers, 2 tasks, crossover (order 1, order 2).
CROSSOVER = {
    "R1": [("C", "manual"), ("D", "labeltwin")],
    "R2": [("C", "labeltwin"), ("D", "manual")],
    "R3": [("D", "manual"), ("C", "labeltwin")],
    "R4": [("D", "labeltwin"), ("C", "manual")],
}
WORDING = {"C": {}, "D": {"CE_NOTIFIED_BODY_ID": "NB-DEMO-1111"}}
METHOD_NAME = {
    "manual": "BY HAND (documents only)",
    "labeltwin": "WITH THE LABELTWIN APP (documents + app)",
}
SESSION_CSV = (
    "reviewer,reviewer_role,labelling_experience,order,task,method,start,end,paused_minutes,"
    "pause_reason,impact_done_at,artwork_done_at,proofread_done_at,completed,notes"
)
SUS = [
    "I think I would like to use this way of working frequently.",
    "I found it unnecessarily complex.",
    "I thought it was easy to use.",
    "I think I would need the support of a technical person to be able to use it.",
    "I found the various parts of it well integrated.",
    "I thought there was too much inconsistency in it.",
    "I would imagine that most people would learn to use it very quickly.",
    "I found it very cumbersome to use.",
    "I felt very confident using it.",
    "I needed to learn a lot of things before I could get going with it.",
]


def load_timing_study() -> Any:
    spec = importlib.util.spec_from_file_location(
        "timing_study", ROOT / "scripts" / "timing_study.py"
    )
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    sys.modules["timing_study"] = mod
    spec.loader.exec_module(mod)
    mod.use_study("v2")
    return mod


# ---- shared materials (identical for both methods) ----


def regulatory_extracts() -> str:
    """The active rules and the saved official text, without file paths, review history or AI notes."""
    text = (ROOT / "docs" / "citation-review.md").read_text(encoding="utf-8")
    start = text.index("## 1. ")
    sections = re.split(r"(?m)^(?=## \d+\. )", text[start:])
    keep: list[str] = []
    for sec in sections:
        m = re.match(r"## (\d+)\. ", sec)
        if (
            not m or int(m[1]) > 10
        ):  # sections 1-10 are the ACTIVE rules; the rest are proposed, not in force
            continue
        sec = re.sub(r"(?s)<details>.*?</details>\s*", "", sec)
        out = []
        for line in sec.splitlines():
            if re.match(r"- \*\*(File|Verified|Evidence|Fixtures|Verification notes):\*\*", line):
                continue
            if line.startswith("Human sign-off"):
                continue
            out.append(line)
        keep.append("\n".join(out).rstrip() + "\n")
    head = (
        "# Rules in force and the official text they come from\n\n"
        "These are the rules the label set is checked against, the same for both methods. Each shows when it "
        "applies, what it requires, and the official wording it cites (saved excerpts of EUR-Lex and eCFR). "
        "Rules not listed here are not in force for this study.\n\n"
    )
    return head + "\n".join(keep)


def materials_readme() -> str:
    return """# About these materials (the same for both methods)

| File | What it is |
|---|---|
| `label_register.csv` | One row per printed element of every label today. The first column is the label ID you use in your answers. |
| `product_facts.csv` | The product facts for every SKU and pack level. |
| `rule_table.csv` | The rules in force: when each applies, what it requires, the clause it cites. |
| `regulatory-extracts.md` | The same rules with the official text they cite. |

All data is synthetic (a fictional catheter family). Nothing here is for clinical use.
"""


# ---- tester pages ----


def notice(task: str) -> str:
    return (V2 / f"task-{task}-change-notice.md").read_text(encoding="utf-8")


def start_here(reviewer: str) -> str:
    rows = "\n".join(
        f"| {i} | `session-{i}` | Task **{task}** | **{METHOD_NAME[method]}** |"
        for i, (task, method) in enumerate(CROSSOVER[reviewer], 1)
    )
    return f"""# Timing study: your folder ({reviewer})

Thank you for helping. This is a test of a prototype, **not of you**. You will do **two** label-change
jobs, one by hand and one with the app, with a break between them. Your times and answers may appear in our
report **without your name**. You can stop at any time.

## Your two sessions

| Session | Folder | Job | How |
|---|---|---|---|
{rows}

Do them in this order. Do not look at the second session's folder before the first is finished.

## Before you start

- You need: this folder, a pen, and a clock if there is none in the room. For the app session, the facilitator
  opens the app for you; you do not need to install anything.
- The facilitator keeps the time and does not answer questions about the content. If something is unclear, use
  your own judgment and write down what you were unsure about.
- **Time limit: 60 minutes per session.** If you reach it, you hand back what you have.

## In each session folder

1. `change-notice.md`: the change you must deal with.
2. `instructions.md`: the steps for your method.
3. `answer-sheet.csv` (and `answer-sheet-printable.md` if you write on paper): where your answer goes.
4. `release-decision.txt`: write RELEASE or HOLD.
5. `questionnaire.md`: a short form to fill **after** you hand in your answer.
6. `timing-sheet.csv`: the facilitator fills this in; you do not need to.

Shared by both sessions, in `materials/`: the label register, the product facts, the rule table and the
official text of the rules in force. Read `materials/README-materials.md` first.

## What you hand back (the same for both methods)

- The completed answer sheet (every label that must change, what to add, remove or update, and the corrected
  wording where words change).
- Your release decision.
- The questionnaire.
"""


def instructions(task: str, method: str) -> str:
    common_intro = f"""# Instructions: Task {task}, {METHOD_NAME[method]}

Read `change-notice.md` first. You have **up to 60 minutes**. Say aloud to the facilitator when you finish each
of the three steps, so the time can be noted: **impact** (you know which labels change), **artwork** (your
corrections are written), **proofread** (you have checked them).

"""
    answer = """## What goes on the answer sheet

One line per change on one label, in `answer-sheet.csv` (or the printable form):

| label_id | action | element | corrected_wording |
|---|---|---|---|
| a label ID exactly as in `label_register.csv` | `add`, `remove` or `update` | the element name as in the register | the new printed words, if words change; empty if the element is removed |

Write `none` in the decision file if you think no label changes (and choose RELEASE). Write only what you
believe must change because of this notice.

## When you are done

1. Tell the facilitator "finished" and hand in the answer sheet and `release-decision.txt` (RELEASE or HOLD).
2. Fill in `questionnaire.md` (or `questionnaire.csv`).
"""
    if method == "manual":
        steps = """## Step 1: Impact (which labels change?)

1. Find the product facts the notice changes in `materials/product_facts.csv`.
2. In `materials/rule_table.csv` find every rule whose "applies when" or "requires" uses that fact.
3. In `materials/label_register.csv` find every label that carries an element those rules cover, or that would
   have to be added or removed. Remember there are US and EU labels, three EU languages, and unit and shelf packs.
4. Make a list of the label IDs.

## Step 2: Artwork (write the corrections)

For every label on your list, write what must be **added**, **removed** or **updated**, and the corrected wording
where the printed words change. Use the facts for the new values.

## Step 3: Proofread

Check each corrected label against `rule_table.csv` and the facts: is anything required still missing, or
anything printed that should no longer be? Fix what you find.

## Step 4: Decide

RELEASE (today's labels can stay) or HOLD (labels must be revised before the effective date).

"""
        return common_intro + steps + answer
    steps = """## Before you start

The facilitator has the app open and signed in. You also have the same documents as in a by-hand session
(`materials/`); use them whenever you want. You may copy from the app into your answer sheet.

## Step 1: Impact

1. Open **Impact Workspace**.
2. Set **SKU** to all SKUs, choose the **Fact** the notice changes, type the **New value**, press **Simulate**.
   (The fact names are in `materials/product_facts.csv`.) Simulating does not change any label.
3. Read the list of affected labels and the reason given for each.

## Step 2: Artwork

1. Press **Confirm change and draft N labels**. The app draws a corrected version of every affected label.
2. Open the drafted labels and look at what changed on each.
3. Write each change on the answer sheet (one line per change per label), with the corrected wording where the
   words change.

## Step 3: Proofread

Read the check result the app shows for each drafted label, and look at anything it sends to review. Compare with
`rule_table.csv` where you want to. Fix your answer sheet if you disagree with the app, or if the app shows a
problem.

## Step 4: Decide

RELEASE (today's labels can stay) or HOLD (labels must be revised before the effective date).

If the app does something you did not expect, tell the facilitator; they will note it and the time stops only
when you hand in your answer.

"""
    return common_intro + steps + answer


def printable_answer_sheet(reviewer: str, task: str, method: str, order: int) -> str:
    blank = "\n".join("|  |  |  |  |" for _ in range(14))
    return f"""# Answer sheet (printable) · {reviewer} · Task {task} · {METHOD_NAME[method]}

Label IDs exactly as in `label_register.csv`. Action: add / remove / update. Write the corrected wording where
the printed words change. Continue on extra sheets if you need to.

| Label ID | Action | Element | Corrected wording |
|---|---|---|---|
{blank}

**Release decision:**  RELEASE  /  HOLD   (circle one)

**Anything you were unsure about:**

&nbsp;

If you wrote on paper, the facilitator types this into `answer-sheet.csv` exactly as written, without corrections.
"""


def questionnaire_md(reviewer: str, task: str, method: str) -> str:
    items = "\n".join(f"| {i} | {t} | 1  2  3  4  5 |" for i, t in enumerate(SUS, 1))
    return f"""# Questionnaire · {reviewer} · Task {task} · {METHOD_NAME[method]}

Fill this in **after** you hand in your answer. "It" means the way of working you just used (the documents
alone, or the documents plus the app). There are no right answers.

## 1. Confidence

How confident are you that the label set you handed in is correct?  (circle)

1 = not at all     2     3     4     5 = completely

## 2. Usability

1 = strongly disagree  ...  5 = strongly agree

| # | Statement | Your answer |
|---|---|---|
{items}

## 3. In your own words

What slowed you down most?

&nbsp;

What helped most?

&nbsp;

Anything else?

&nbsp;

Type your answers into `questionnaire.csv` (confidence_1to5, sus1 to sus10 as numbers 1 to 5) or hand this page
to the facilitator, who types them in exactly as written.
"""


def questionnaire_csv() -> str:
    header = (
        "confidence_1to5,"
        + ",".join(f"sus{i}" for i in range(1, 11))
        + ",slowed_me_down,helped_me,other"
    )
    return header + "\n" + "," * (header.count(",")) + "\n"


def timing_csv(reviewer: str, task: str, method: str, order: int) -> str:
    row = f"{reviewer},,,{order},{task},{method}" + "," * 9
    return f"{SESSION_CSV}\n{row}\n"


def answer_csv() -> str:
    return "label_id,action,element,corrected_wording\n"


def decision_txt(task: str) -> str:
    return (
        f"Task {task}: write RELEASE or HOLD after the colon, then save.\n"
        "RELEASE = today's labels can stay.  HOLD = labels must be revised before the effective date.\n\n"
        "Decision: \n"
    )


# ---- facilitator-only pages ----


def answer_key(ts: Any) -> dict[str, Any]:
    ds = load_dataset()
    ev = ts.events(ds)
    tasks: dict[str, Any] = {}
    for task, event_id in TASKS.items():
        e = ev[event_id]
        exp = expected_changes(e)
        tasks[task] = {
            "event": event_id,
            "title": e.title,
            "change": e.change,
            "decision": "HOLD" if exp else "RELEASE",
            "n_labels": len(exp),
            "labels": {vid: sorted([a, k] for a, k in ch) for vid, ch in sorted(exp.items())},
            "wording": WORDING[task],
        }
    digest = hashlib.sha256(ORACLE.read_bytes()).hexdigest()
    return {
        "frozen_note": f"data/oracle_manifests/change_events_v1.yaml, sha256:{digest}, hand-written before any compiler code; never LabelTwin output",
        "tasks": tasks,
    }


def facilitator_readme() -> str:
    return """# FACILITATOR ONLY: do not give this folder to a tester

This folder holds the frozen answer key. Keep it off the testers' screens, desks and file shares. If the kit is on
a shared drive, share only `testers/R1` to `testers/R4` with the testers (one folder each), never the whole kit.

## Order of work

1. **Before the day:** read `PROTOCOL.md` and `facilitator-script.md`. Book 4 outside reviewers (`consent-and-recruitment.md`).
   Check `crossover-schedule.csv`. For app sessions, get the app running on a clean copy (script, step 1).
2. **Each session:** follow `facilitator-script.md`. Fill `timing-sheet.csv` in the tester's session folder
   (clock times; the three step marks).
3. **After each session:** type the paper answers (if any) into `answer-sheet.csv` exactly as written, save the
   decision, file the questionnaire, thank the tester.
4. **After all eight sessions:** run `python calculate_results.py` here (see `SCORING-INSTRUCTIONS.md`).
5. Send the result file and the filled sheets to the project author. Report the result as it is, including when
   the app was not faster.

## What is in this folder

| File | Purpose |
|---|---|
| `PROTOCOL.md` | The pre-registered design, measures, analysis and deviations. |
| `facilitator-script.md` | What to say and do, word for word. |
| `consent-and-recruitment.md` | Wording for inviting testers and for spoken consent. |
| `crossover-schedule.csv` | Who does which task with which method, in which order. |
| `ANSWER-KEY-frozen.md` / `answer-key.json` | The frozen answer key (human-readable, and for the scorer). |
| `orientation-example.md` | The untimed worked example to show before each method. |
| `SCORING-INSTRUCTIONS.md` | How sessions are scored and how to treat edge cases. |
| `calculate_results.py` | Calculates the results; needs only Python 3.9 or newer. |
"""


def scoring_instructions() -> str:
    return """# Scoring instructions

## What is scored (per session)

Against the frozen answer key (`answer-key.json`), by `calculate_results.py`:

- **Labels found / missed / flagged by mistake.** A label in the key that is not on the answer sheet is missed; a
  label on the sheet that is not in the key is flagged by mistake.
- **Element errors.** The number of element changes a second reviewer would still have to fix: every change on a
  missed label, every wrong or missing change on a found label, and every change on a label flagged by mistake
  (at least one per such label).
- **Wording errors (Task D only).** Every label **in the key** whose `corrected_wording` for the changed element does
  not contain the new notified body number, NB-DEMO-1111 (case ignored). A missed label has no wording, so it counts
  here too; it is also counted under missed and element errors, which have their own columns.
- **Release decision** against the key (HOLD for both tasks, since labels change).
- **Minutes** = end - start - recorded pauses; **minutes per label** = minutes / 24 labels; the three step marks give
  minutes for impact, artwork and proofread.
- **Confidence** (1 to 5) and **usability** (System Usability Scale, 0 to 100) from the questionnaire.

## Running it

```text
python calculate_results.py
```

Run from this folder. It reads `../testers/R1` to `R4`, prints the results and writes
`results/results-<time>.md` and `.json`. It never guesses: a blank file or field is listed under "What is missing".

## Rules for the facilitator

1. **Type answers exactly as written.** Do not correct spelling, label IDs or wording. A malformed line is reported, not repaired.
2. **Pre-existing issues the change did not cause** are not part of the answer. A tester who lists them is not
   penalised for the label if it is otherwise right, but the extra element change counts as a correction.
3. **A session that hits 60 minutes** is scored on what was handed in, with `completed` = no. Never drop it.
4. **A tester who knew the labels beforehand** (for example an outside reader of the earlier check): say so in the
   results; do not hide it.
5. **If you are on the project team,** say so in the results.
6. **Any change to the plan** after the first session goes in the protocol's "Deviations" section, dated, with the reason.
7. **No rehearsal data in the results.** If you practise the kit, use made-up answers on a copy, and delete them.

## Reading the result

- Medians, not means. No percentage is given unless each method has at least 4 scored sessions.
- Each reviewer does a different task with each method (crossover), so a single reviewer's difference mixes the method
  and the task. The by-method medians balance the two tasks.
- If the app is **not** faster, or leaves more errors, that is the result. Report it.
- Figures that replace assumptions in the cost model get `basis: MEASURED` with the session files as source.
"""


def consent_and_recruitment() -> str:
    return """# Recruiting and consent

## Who

- Four reviewers, **not on the project team**, who have not used the app before.
- Record role and labeling experience on each timing sheet. Outside readers of the earlier check may take part; say so in the results.
- About 90 minutes each in total (two sessions plus a short orientation); at least a few hours between the two sessions.

## Inviting someone

> "We are testing a prototype that helps check medical-device labels when a product changes. We need people
> to do two short label-change reviews, one with documents only and one with the app. It takes about 90 minutes in
> total. It is a test of the prototype, not of you. Your times and answers may appear in our report, without your
> name. You may stop at any time. Could you help?"

## Spoken consent (read before the first session; record yes on the timing sheet notes)

> "This is a test of a prototype, not of you. The data is invented. Your times and answers may be published without
> your name. You can stop at any time. Is that OK?"

No payment is offered as a condition of any particular result. Do not pressure anyone to continue.
"""


def facilitator_script() -> str:
    return """# Facilitator script (Timing Study v2)

Read the quoted lines as written. Do not explain rules, hint at answers or comment on progress. You keep time. You
do not coach. If you are on the project team, say so in the results.

## Before the day

- [ ] Four reviewers booked (`consent-and-recruitment.md`). Crossover on `crossover-schedule.csv`.
- [ ] Each tester sees only their own folder `testers/R<n>`. The `facilitator-only` folder and the repository are NOT on their screen or desk.
- [ ] For app sessions: the app is running on a clean copy (`python scripts/dev.py seed` just before), signed in as the
      engineer, Impact Workspace open, other tabs closed. Testers have not used it before.
- [ ] A clock showing seconds. The session's `timing-sheet.csv` open.

## Welcome

> "Thanks for helping. This is a test of a prototype, not of you. You'll do two label-change jobs, one using only these
> documents and one also using the app. For each, you find the labels that must change, write the corrections, check
> them, and decide RELEASE or HOLD. Your times and answers may appear in our report without your name. Is that OK?"

Record spoken consent, role and labeling experience on the timing sheet.

## Orientation (untimed, about 10 minutes, once per method per reviewer)

Use `orientation-example.md`: the whole family becomes MR Conditional (not part of the test).

1. **By hand:** show the register, the facts, the rule table and the answer sheet; show how the example affects the US
   labels' MR symbol and how it would be written. About 5 minutes.
2. **App:** enter the example (SKU all, fact `mri_safety`, value `MR Conditional`), Simulate, show the affected list and
   the reason, then confirm and draft, and show one drafted label and its check result. About 5 minutes.

## Each session

> "Here is the change notice. Time starts now. When you hand me the completed answer sheet, time stops. You have up to 60 minutes."

Write the start time (HH:MM:SS). Ask the tester to say aloud when they finish each step; write each as a clock time:
**impact_done_at**, **artwork_done_at**, **proofread_done_at**. The minutes per step are the differences.

Allowed answers to questions:

- About content: "Please use your judgment and the materials."
- About the app: "Use Impact Workspace and the draft step as in the example."
- About the answer sheet: "Label IDs as in the register; one line per change."

When the answer sheet is handed back, write the end time and set `completed` to yes. At 60 minutes: "Please hand me what you
have now." and record `completed` = no. Then give them the questionnaire.

## After both sessions

> "Thank you. Anything that slowed you down or confused you?" (note it; do not discuss the answers.)

Run `python calculate_results.py` once all eight sessions are in.
"""


def orientation_example(ts: Any) -> str:
    ds = load_dataset()
    e = ts.events(ds)[TRAINING]
    exp = expected_changes(e)
    lines = [
        "# Orientation example (untimed; not part of the test)",
        "",
        f"Event {TRAINING}: {e.title}. Change: `{json.dumps(e.change)}`.",
        "",
        f"Affected labels: {len(exp)}. Decision: HOLD.",
        "",
        "| Label | Changes |",
        "|---|---|",
        *[
            f"| {v} | {', '.join(f'{a} {k}' for a, k in sorted(ch))} |"
            for v, ch in sorted(exp.items())
        ],
        "",
        "Show this to the tester only while demonstrating how an answer is written. It is not one of the two test tasks.",
    ]
    return "\n".join(lines) + "\n"


# ---- build ----


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build(out: Path) -> Path:
    ts = load_timing_study()
    ds = load_dataset()
    kit = out / KIT
    if kit.exists():
        shutil.rmtree(kit)
    materials = dict(ts.materials(ds))
    materials["README-materials.md"] = materials_readme()
    materials["regulatory-extracts.md"] = regulatory_extracts()
    for reviewer, sessions in CROSSOVER.items():
        base = kit / "testers" / reviewer
        write(base / "00-START-HERE.md", start_here(reviewer))
        for name, text in materials.items():
            write(base / "materials" / name, text)
        for order, (task, method) in enumerate(sessions, 1):
            s = base / f"session-{order}"
            write(s / "change-notice.md", notice(task))
            write(s / "instructions.md", instructions(task, method))
            write(s / "answer-sheet.csv", answer_csv())
            write(
                s / "answer-sheet-printable.md",
                printable_answer_sheet(reviewer, task, method, order),
            )
            write(s / "release-decision.txt", decision_txt(task))
            write(s / "timing-sheet.csv", timing_csv(reviewer, task, method, order))
            write(s / "questionnaire.md", questionnaire_md(reviewer, task, method))
            write(s / "questionnaire.csv", questionnaire_csv())
    fac = kit / "facilitator-only"
    key = answer_key(ts)
    write(fac / "README-FACILITATOR.md", facilitator_readme())
    write(fac / "answer-key.json", json.dumps(key, indent=2) + "\n")
    write(fac / "ANSWER-KEY-frozen.md", ts.answers(ds))
    write(fac / "SCORING-INSTRUCTIONS.md", scoring_instructions())
    write(fac / "facilitator-script.md", facilitator_script())
    write(fac / "consent-and-recruitment.md", consent_and_recruitment())
    write(fac / "orientation-example.md", orientation_example(ts))
    write(fac / "PROTOCOL.md", (V2 / "PROTOCOL.md").read_text(encoding="utf-8"))
    schedule = io.StringIO()
    w = csv.writer(schedule, lineterminator="\n")
    w.writerow(["reviewer", "order", "task", "event", "method", "folder"])
    for reviewer, sessions in CROSSOVER.items():
        for order, (task, method) in enumerate(sessions, 1):
            w.writerow(
                [reviewer, order, task, TASKS[task], method, f"testers/{reviewer}/session-{order}"]
            )
    write(fac / "crossover-schedule.csv", schedule.getvalue())
    shutil.copyfile(V2 / "kit" / "calculate_results.py", fac / "calculate_results.py")
    write(
        kit / "README.md",
        "# LabelTwin Timing Study v2: testing kit\n\n"
        "Manual vs LabelTwin on two change tasks (CE-09 and CE-13), 4 reviewers, crossover.\n\n"
        "- `testers/R1` to `testers/R4`: give each tester **only their own folder**.\n"
        "- `facilitator-only/`: for the person running the study. Contains the answer key. Start with `README-FACILITATOR.md`.\n\n"
        "Every sheet in this kit is blank. Nothing here is a result.\n",
    )
    return kit


def make_zip(kit: Path) -> Path:
    target = kit.parent / ZIP_NAME
    if target.exists():
        target.unlink()
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(kit.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(kit.parent).as_posix())
    return target


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=ROOT / "artifacts" / "timing_kit_v2")
    args = ap.parse_args()
    kit = build(args.out)
    target = make_zip(kit)
    n = sum(1 for _ in kit.rglob("*") if _.is_file())
    print(f"wrote {n} files to {kit}\nzip: {target} ({target.stat().st_size // 1024} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
