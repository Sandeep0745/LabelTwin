"""Build the Round 2 deck (PROJECT.md §10): docs/deck/VariantSafe_Round2.pptx.

Every benchmark number is READ from the logged run files (never retyped), and the script fails
if a run file is missing. Latency figures come from performance_review.md (probe runs on the named
hardware). Economics are a labelled scenario (ASSUMED, NOT MEASURED), user decision 22 Nov.

Usage: uv run python docs/deck/build_deck.py
"""

import csv
import json
import sys
from pathlib import Path
from typing import Any

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import (
    XL_CHART_TYPE,
    XL_LABEL_POSITION,
    XL_LEGEND_POSITION,
    XL_TICK_LABEL_POSITION,
    XL_TICK_MARK,
)
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

from labeltwin.evaluation.extras import base_label
from labeltwin.evaluation.stats import cluster_bootstrap

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(__file__).resolve().parent
ASSETS = DECK / "assets"
OUT = DECK / "VariantSafe_Round2.pptx"
RUN = "20261122-ccbe61b-20261122-heldout"
POSTHOC = "20261122-88b8692-20261122-heldout-POSTHOC"
EXTRAS = "20261122-b9b5ac8-20261122-heldout-POSTHOC-extras2"  # POST-HOC extras: B3 + cluster-aware intervals (benchmark.md §11)
SAFETY = (
    "Engineering prototype using synthetic/public test data. Checks selected, reviewed rules "
    "only. Not validated for regulated use and does not certify medical-device compliance."
)

# Palette: deep clinical teal dominates; amber marks what matters; red/green only for pass/fail.
INK = RGBColor(0x0B, 0x3C, 0x49)
INK2 = RGBColor(0x1F, 0x5F, 0x6E)
MIST = RGBColor(0xE8, 0xF1, 0xF2)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
AMBER = RGBColor(0xF2, 0xA5, 0x41)
RED = RGBColor(0xB8, 0x32, 0x27)
GREEN = RGBColor(0x2E, 0x7D, 0x4F)
GREY = RGBColor(0x5A, 0x67, 0x6C)
MINT = RGBColor(0x8F, 0xD9, 0xA8)  # pass colour on dark backgrounds
HEAD, BODY = "Cambria", "Calibri"
W, H = Inches(13.333), Inches(7.5)


def load(path: Path) -> Any:
    if not path.is_file():
        sys.exit(f"missing {path}: run the evaluation first (benchmark.md §10)")
    return json.loads(path.read_text(encoding="utf-8"))


S = load(ROOT / "artifacts" / "evaluation" / RUN / "ci_summary.json")
SP = load(ROOT / "artifacts" / "evaluation" / POSTHOC / "ci_summary.json")
SX = load(ROOT / "artifacts" / "evaluation" / EXTRAS / "ci_summary.json")
CX = load(ROOT / "artifacts" / "evaluation" / EXTRAS / "cluster_ci.json")
PRE = load(ROOT / "data" / "oracle_manifests" / "FROZEN.json")["PREREGISTRATION_phase7.json"]
TRACE = load(ASSETS / "trace_MR_CONDITIONS_STATEMENT.json")

# Review fixes (23 Nov): every figure below is read from its committed evidence file.
AI_PRE_RUN = "20261122-190517-c171902-live-gemini-2.5-flash-blinded_v1"  # pre-registered
AI_POST_RUN = "20261122-190941-2126766+dirty-live-gemini-2.5-flash-blinded_v1-POSTHOC"
AI_PRE = load(ROOT / "artifacts" / "ai_runs" / AI_PRE_RUN / "scores.json")
AI_POST = load(ROOT / "artifacts" / "ai_runs" / AI_POST_RUN / "scores.json")
LINE_RUN = "line-check-20261123-045410"
LINE = load(ROOT / "artifacts" / "line_check" / LINE_RUN / "results.json")
_timing = sorted((ROOT / "artifacts" / "timing_study").glob("*/results.json"))
TIMING: list[dict[str, Any]] | None = (
    json.loads(_timing[-1].read_text(encoding="utf-8")) if _timing else None
)


def ai_counts(scores: dict[str, Any], cat: str) -> str:
    c = scores["counts"][cat]
    return f"{c['CORRECT']}/{c['n']}"


def ai_unsupported(scores: dict[str, Any]) -> int:
    return sum(v["UNSUPPORTED_PROPOSAL_PASSED"] for k, v in scores["counts"].items() if k != "all")


def xn(d: dict[str, Any]) -> str:
    return f"{d['x']}/{d['n']}"


def ci(d: dict[str, Any]) -> str:
    lo, hi = d["ci95"]
    return f"95% CI {lo:.2f}–{hi:.2f}"


T1, T2 = S["T1"], S["T2"]
with (ROOT / "artifacts" / "evaluation" / RUN / "confusion_by_fault_class.csv").open(
    encoding="utf-8"
) as fh:
    CLASSES = {row["fault_class"]: row for row in csv.DictReader(fh)}
STALE = CLASSES["STALE_ARTWORK"]  # n, f_blocked, b1_flagged for old artwork reused after a change
B3 = {k: SX["T2"][k] for k in SX["T2"] if k.endswith("_B3")}  # POST-HOC baseline


def _preregistered_t1_cluster_ci() -> dict[str, Any]:
    """Cluster-aware interval for the PRE-REGISTERED T1 result, computed from that run's own
    frozen files (read only) with the same function the harness uses (benchmark.md §11)."""
    run_dir = ROOT / "artifacts" / "evaluation" / RUN
    acc: dict[str, list[int]] = {}
    with (
        (run_dir / "oracle_t1.csv").open(encoding="utf-8") as fo,
        (run_dir / "predictions_full_t1.csv").open(encoding="utf-8") as fp,
    ):
        for o, pr in zip(csv.DictReader(fo), csv.DictReader(fp), strict=True):
            assert o["case"] == pr["case"]
            if o["expected_block"] == "1":
                cell = acc.setdefault(base_label(o["case"]), [0, 0])
                cell[0] += int(pr["blocked"])
                cell[1] += 1
    return cluster_bootstrap({k: (v[0], v[1]) for k, v in acc.items()}, 20261122)


T1_CLUSTER = _preregistered_t1_cluster_ci()
_pre = T1["F_label_blocking_recall"]
assert (T1_CLUSTER["x"], T1_CLUSTER["n"]) == (_pre["x"], _pre["n"]), "cluster CI must match 191/192"


def cci(d: dict[str, Any]) -> str:
    lo, hi = d["ci95"]
    return f"{lo:.2f}–{hi:.2f}"


prs = Presentation()
prs.slide_width, prs.slide_height = W, H
BLANK = prs.slide_layouts[6]


# ---------------------------------------------------------------- primitives


def text(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    runs: list[tuple[str, dict[str, Any]]] | str,
    size: int = 15,
    color: RGBColor = INK,
    bold: bool = False,
    font: str = BODY,
    align: Any = PP_ALIGN.LEFT,
    anchor: Any = MSO_ANCHOR.TOP,
    italic: bool = False,
) -> Any:
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    paras = [[(runs, {})]] if isinstance(runs, str) else [runs]
    if isinstance(runs, list) and runs and isinstance(runs[0], list):
        paras = runs  # type: ignore[assignment]
    first = True
    for para in paras:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.alignment = align
        for t, o in para:
            r = p.add_run()
            r.text = t
            f = r.font
            f.name = o.get("font", font)
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", italic)
            f.color.rgb = o.get("color", color)
        p.space_after = Pt(o.get("after", 4)) if para else Pt(4)
    return box


def card(
    slide: Any, x: float, y: float, w: float, h: float, fill: RGBColor = MIST, line: Any = None
) -> Any:
    shp = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h)
    )
    shp.adjustments[0] = 0.06
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(1.25)
    shp.shadow.inherit = False
    return shp


def pill(slide: Any, x: float, y: float, label: str, fill: RGBColor, fg: RGBColor = WHITE) -> None:
    w = 0.13 * len(label) + 0.35
    shp = card(slide, x, y, w, 0.34, fill)
    shp.adjustments[0] = 0.5
    text(
        slide,
        x,
        y,
        w,
        0.34,
        label,
        size=11,
        color=fg,
        bold=True,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
    )


def title(slide: Any, t: str, kicker: str) -> None:
    text(slide, 0.6, 0.32, 12.1, 0.4, kicker.upper(), size=12, color=AMBER, bold=True)
    text(slide, 0.6, 0.62, 12.1, 0.8, t, size=34, color=INK, bold=True, font=HEAD)


def footer(slide: Any, n: int, labels: str, dark: bool = False) -> None:
    fg = MIST if dark else GREY
    text(slide, 0.6, 6.98, 9.6, 0.4, SAFETY, size=10, color=fg, italic=True)
    text(slide, 10.3, 6.98, 2.1, 0.4, labels, size=10, color=fg, bold=True, align=PP_ALIGN.RIGHT)
    text(slide, 12.45, 6.98, 0.5, 0.4, str(n), size=10, color=fg, align=PP_ALIGN.RIGHT)


def image_or_gap(slide: Any, name: str, x: float, y: float, w: float, h: float, what: str) -> None:
    path = ASSETS / name
    if path.is_file():
        from PIL import Image

        iw, ih = Image.open(path).size
        scale = min(w / iw, h / ih)
        pw, ph = iw * scale, ih * scale
        slide.shapes.add_picture(
            str(path), Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph)
        )
    else:
        shp = card(slide, x, y, w, h, WHITE, RED)
        shp.line.dash_style = MSO_LINE_DASH_STYLE.DASH
        text(
            slide,
            x,
            y,
            w,
            h,
            f"SCREENSHOT TO CAPTURE\n{what}",
            size=13,
            color=RED,
            bold=True,
            align=PP_ALIGN.CENTER,
            anchor=MSO_ANCHOR.MIDDLE,
        )


def bg(slide: Any, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def notes(slide: Any, t: str) -> None:
    slide.notes_slide.notes_text_frame.text = t


def new(dark: bool = False) -> Any:
    s = prs.slides.add_slide(BLANK)
    bg(s, INK if dark else WHITE)
    return s


# ---------------------------------------------------------------- 1 title

s = new(dark=True)
text(
    s,
    0.8,
    0.7,
    11.5,
    0.4,
    "TELIPORT SEASON 4 · CASE STUDY 4 · TEAM ZENITH",
    size=14,
    color=AMBER,
    bold=True,
)
text(
    s,
    0.8,
    1.25,
    11.8,
    1.6,
    "VariantSafe medical device labeling",
    size=44,
    color=WHITE,
    bold=True,
    font=HEAD,
)
text(
    s,
    0.8,
    2.95,
    11.4,
    1.0,
    "Every label variant right, and recognisable. After a product or regulation change, "
    "VariantSafe works out what each variant must carry, drafts and checks the rendered "
    "artwork (GS1 barcode decoded), releases pouch and carton together after RA and QA sign, "
    "and checks each pack level's identity on the line.",
    size=18,
    color=MIST,
)
_t2v, _t2v_b = T2["variant_recall_F"], T2["variant_recall_B2"]
_t2n, _t2n_b = T2["primary_newly_unmet_recall_F"], T2["primary_newly_unmet_recall_B2"]
_t1, _t1_fa = T1["F_label_blocking_recall"], T1["F_false_alarm_rate"]
stats = [
    (
        xn(_t2v),
        "affected label variants found",
        f"Where-used search on the same changes: {xn(_t2v_b)}.",
    ),
    (
        xn(_t2n),
        "new required elements named",
        f"Where-used search: {xn(_t2n_b)}. One change event, so no interval.",
    ),
    (
        xn(_t1),
        "seeded label defects blocked",
        f"{_t1_fa['x']} of {_t1_fa['n']} correct labels wrongly flagged. The one miss is on slide 7.",
    ),
]
for i, (big, label, sub) in enumerate(stats):
    x = 0.8 + i * 4.05
    card(s, x, 4.2, 3.75, 2.25, INK2)
    text(s, x + 0.25, 4.32, 3.3, 0.9, big, size=44, color=AMBER, bold=True, font=HEAD)
    text(s, x + 0.25, 5.2, 3.3, 0.6, label, size=15, color=WHITE, bold=True)
    text(s, x + 0.25, 5.8, 3.3, 0.6, sub, size=11, color=MIST)
text(
    s,
    0.8,
    6.55,
    11.5,
    0.4,
    "Sandeep Singh · Pranjal Tyagi  ·  Held-out, pre-registered benchmark on the synthetic catheter family CVC-7020 "
    "(32 label variants, US + EU, EN/DE/FR)",
    size=12,
    color=MIST,
)
footer(s, 1, "[SYNTHETIC] [MEASURED]", dark=True)
notes(
    s,
    f"Headline numbers are read from run {RUN} (benchmark.md §10): held-out split, "
    "pre-registered, one synthetic product family; answer key, fault injector and verifier "
    "written by the same author (answer key peer spot-checked 6/6 on 1 Dec). VariantSafe is the "
    "current name of the prototype first called LabelTwin; the benchmark runs and some file "
    "names carry the earlier name. Story (6 Dec): two halves, right content (obligation "
    "closure, the measured numbers above) and right variant (sibling-pouch check, pouch and "
    "carton released together and checked together on the line, ADR-037; slides 3 and 4). "
    "The line-side check is SIMULATED (generated captures, demo accounts), never line clearance. "
    "Team Zenith: Sandeep Singh, Pranjal Tyagi.",
)

# ---------------------------------------------------------------- 2 process

s = new()
title(
    s,
    "Where the 18-Step Process Fails",
    "Problem understanding · process map · FMEA · automation opportunity matrix",
)
steps = [
    "Product info",
    "Product understanding",
    "Markets",
    "Reg. assessment",
    "Gap assessment",
    "Identify gaps",
    "Gap addressal",
    "Content",
    "Redline / artwork",
    "Stakeholder review",
    "RA/QA approval",
    "Label revision",
    "Change order",
    "Doc control",
    "Final QC",
    "Release",
    "Manufacturing",
    "Production",
]
hot = {4, 5, 6, 7, 9, 15}
for i, name in enumerate(steps, 1):
    col, row = (i - 1) % 9, (i - 1) // 9
    x, y = 0.6 + col * 1.37, 1.6 + row * 1.15
    c = card(s, x, y, 1.27, 0.98, AMBER if i in hot else MIST)
    c.adjustments[0] = 0.12
    text(s, x, y + 0.05, 1.27, 0.35, str(i), size=15, bold=True, color=INK, align=PP_ALIGN.CENTER)
    text(s, x, y + 0.4, 1.27, 0.55, name, size=11, color=INK, align=PP_ALIGN.CENTER)
text(
    s,
    0.6,
    3.88,
    6.3,
    0.34,
    "Automation opportunity matrix [I]: miss risk × how VariantSafe handles each step",
    size=12,
    bold=True,
)
matrix = [
    (
        "",
        "Automated: rules, render, decode",
        "Assisted, a person decides",
        "Human sign-off",
        "Simulated / roadmap",
    ),
    (
        "High miss risk (amber)",
        "5 Gap assessment · 6 Identify gaps\n7 Gap addressal · 9 Redline",
        "4 Reg. assessment: AI proposes a rule, RA approves",
        "15 Final QC: auto gate, then QA signs",
        "—",
    ),
    (
        "Lower miss risk",
        "1 Product info · 2 Understanding\n3 Markets · 12 Revision\n"
        "13 Change order · 14 Doc control\n16 Release",
        "8 Content: AI drafts wording\n10 Review: risk-ranked queue",
        "11 RA/QA approval, bound to the file hash",
        "17 Line scan (simulated)\n18 Effectivity (roadmap)",
    ),
]
mtx = s.shapes.add_table(3, 5, Inches(0.6), Inches(4.25), Inches(6.3), Inches(2.15)).table
for j, wv in enumerate([0.8, 2.3, 1.3, 1.0, 0.9]):
    mtx.columns[j].width = Inches(wv)
for i, mrow in enumerate(matrix):
    for j, v in enumerate(mrow):
        cell = mtx.cell(i, j)
        cell.text = v
        cell.margin_left = cell.margin_right = Inches(0.05)
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE if i == 0 else MSO_ANCHOR.TOP
        if i == 0:
            fill, fg = INK, WHITE
        elif j == 0:
            fill, fg = (AMBER if i == 1 else MIST), INK
        else:
            fill, fg = WHITE, INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
        for para in cell.text_frame.paragraphs:
            for run in para.runs:
                run.font.size, run.font.name = Pt(10), BODY
                run.font.bold = i == 0 or j == 0
                run.font.color.rgb = fg
text(
    s,
    0.6,
    6.5,
    6.3,
    0.45,
    "Amber = hand-offs where misses happen today. Split: 11 automated · 3 assisted · "
    "2 sign-off · 1 simulated · 1 roadmap; a design, not a measured saving.",
    size=10,
    color=GREY,
    italic=True,
)
rows = [
    ("Failure mode [I]", "S", "O", "D", "RPN today", "VariantSafe control"),
    ("Change misses an affected label", "8", "6", "7", "336", "Recompile full portfolio"),
    ("New obligation not added", "9", "5", "8", "360", "Unmet-obligation detection"),
    ("Stale content remains", "7", "5", "7", "245", "Orphan detection"),
    ("UDI text ≠ barcode", "9", "4", "6", "216", "Decode + parse + match"),
    ("Wrong revision released", "8", "3", "5", "120", "Hash-bound signatures"),
    ("Pouch and carton disagree", "8", "4", "7", "224", "Joint release + scan"),
]
tbl = s.shapes.add_table(len(rows), 6, Inches(7.1), Inches(3.95), Inches(5.65), Inches(2.6)).table
widths = [2.15, 0.35, 0.35, 0.35, 0.75, 1.7]
for j, wv in enumerate(widths):
    tbl.columns[j].width = Inches(wv)
for i in range(len(rows)):
    tbl.rows[i].height = Inches(2.6 / len(rows))
for i, r in enumerate(rows):
    for j, v in enumerate(r):
        cell = tbl.cell(i, j)
        cell.text = v
        cell.margin_top = cell.margin_bottom = Inches(0.02)
        para = cell.text_frame.paragraphs[0]
        para.runs[0].font.size = Pt(10.5)
        para.runs[0].font.name = BODY
        para.runs[0].font.bold = i == 0
        para.runs[0].font.color.rgb = WHITE if i == 0 else INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK if i == 0 else (MIST if i % 2 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.05)
text(
    s,
    7.1,
    6.6,
    5.65,
    0.35,
    "[I] = team judgement (S, O, D on 1–10). Not FDA-derived rates.",
    size=10,
    color=GREY,
    italic=True,
)
footer(s, 2, "[I] TEAM ESTIMATES")
notes(
    s,
    "Process and FMEA from PROJECT.md §12 and §16.3. All S/O/D scores and RPNs are team "
    "judgements; target RPNs are not shown because no reduction was measured. The 'Pouch and "
    "carton disagree' row (6 Dec, ADR-037) follows the E8 rehearsal, where an accepted control "
    "paired an MR Conditional carton with an MR Unsafe pouch; its control is the release set "
    "(pack levels of one change release together) plus the pair check of each level's revision. "
    "Automation opportunity matrix (6 Dec): rows = the amber steps (team judgement of where misses happen), columns = the PROJECT.md §16.3 allocation (Auto 11, assisted 3, human sign-off 2, step 17 simulated, step 18 roadmap). The column says assisted, not AI-assisted, because step 10 is helped by the rule-based release-risk order and artwork compare, not by a model; steps 4 and 8 use a live model (AI Obligation Lab, Wording Assistant).",
)

# ---------------------------------------------------------------- 3 closure

s = new()
title(s, "Two Ways a Variant Goes Wrong, Both Closed", "Innovation · problem evidence")
RECHECK = load(ROOT / "artifacts" / "evidence" / "openfda-recheck-20261206" / "summary.json")
_maude = RECHECK["maude_phrase_totals"]
_maude_hits = sum(
    _maude[p] for p in ("look alike packaging", "packaging look identical", "packaging looks similar")
)
# Preliminary single-rater coding of 50 recall events (VariantSafe v3 research file, 21 Nov).
# Its 542-event pool cannot be rebuilt exactly (docs/reviews/2026-12-06-openfda-recheck.md).
C1 = {"n": 50, "contents_vs_label": 20, "pouch_vs_carton": 7, "look_alike_cause": 0}
card(s, 0.6, 1.5, 12.1, 1.3, MIST)
text(s, 0.8, 1.55, 11.7, 0.36, "Why both halves: FDA evidence", size=14, bold=True)
text(
    s,
    0.8,
    1.9,
    11.7,
    0.88,
    f"Recalls (openFDA, data to {RECHECK['meta_last_updated']}): "
    f"{RECHECK['labeling_recall_unique_events']:,} labeling recall events; only "
    f"{RECHECK['recall_lookalike_phrase_records']} recall narratives use look-alike wording. "
    f"Preliminary coding of {C1['n']} 'mix-up / size / model' events: "
    f"{C1['contents_vs_label']} contents ≠ label, {C1['pouch_vs_carton']} pouch ≠ carton, "
    f"{C1['look_alike_cause']} blamed on look-alike labels [PRELIMINARY: one AI-assisted rater; "
    "two-rater coding under way]. Adverse-event reports (MAUDE) do describe sibling packs that "
    f"look alike at the point of care ({_maude_hits} phrase hits): the hazard exists, its "
    "frequency is unknown.",
    size=12,
)
halves = [
    (
        "1 · Right content: obligation closure",
        INK,
        [
            "Recompiles all 32 variants from product facts × approved rules",
            "Names what is missing, stale or drifted (UNMET, ORPHAN, VALUE / JUSTIFICATION "
            "DRIFT); UNKNOWN or CONFLICT never pass",
            "Where-used search cannot name an element no label carries yet: new elements "
            f"{xn(_t2n)} vs {xn(_t2n_b)}",
            "Artwork diff cannot tell a correct change from a wrong one: old artwork reused "
            f"after a change caught {int(STALE['f_blocked'])}/{int(STALE['n'])} vs "
            f"{int(STALE['b1_flagged'])}/{int(STALE['n'])}",
        ],
    ),
    (
        "2 · Right variant: identity across the family",
        INK2,
        [
            "A new 9 Fr pouch is compared with its 7 Fr sibling on the rendered PDF "
            "(printed header size, measured ink height)",
            "Family search changes the fewest existing labels, or escalates when no layout passes",
            "Pouch and carton from one change release together: one cannot ship on "
            "pre-change content",
            "On the line (simulated), each pack level must be the revision in effect: a wrong "
            "carton, wrong product token or stale pouch is held",
        ],
    ),
]
for i, (head, fill, items) in enumerate(halves):
    x = 0.6 + i * 6.15
    card(s, x, 2.95, 5.95, 3.2, fill)
    text(s, x + 0.25, 3.05, 5.5, 0.5, head, size=19, bold=True, color=AMBER, font=HEAD)
    text(
        s,
        x + 0.25,
        3.6,
        5.5,
        2.5,
        [[("▸ ", {"color": AMBER, "bold": True}), (it, {})] for it in items],
        size=13,
        color=WHITE,
    )
text(
    s,
    0.6,
    6.25,
    12.1,
    0.6,
    "Benchmark and baselines: slide 7. Look-alike thresholds are design heuristics; the human "
    "selection study has no completed sessions, so no reduction in look-alike picking errors is "
    "claimed.",
    size=11,
    color=GREY,
    italic=True,
)
footer(s, 3, "[MEASURED] [PRELIMINARY]")
notes(
    s,
    "Evidence band: openFDA re-run by Claude on 6 Dec with the user's approval "
    "(docs/reviews/2026-12-06-openfda-recheck.md; raw pages and request hashes in "
    "artifacts/evidence/openfda-recheck-20261206/). Recall counts and MAUDE phrase totals "
    "reproduce the 21 Nov research file (+4 records since). The 50-case coding (20 / 7 / 0) is "
    "the research file's single-rater, AI-assisted preliminary coding: its 542-event pool cannot "
    "be rebuilt exactly and the 50 event IDs were not stored, so it stays PRELIMINARY until the "
    "two-rater coding replaces it. MAUDE reports are voluntary and phrase-retrieved: existence, "
    "not prevalence. Left half: baseline contracts in benchmark.md §3; Demo A matches frozen "
    "answer-key event CE-01; numbers read from run "
    f"{RUN}. Right half: sibling comparison and family search (Upgrade 1, Stage 6 in "
    "docs/variantsafe-roadmap.md; thresholds are design heuristics); release set and pair "
    "revision check from ADR-037 (6 Dec), after the E8 rehearsal accepted an MR Conditional "
    "carton beside an MR Unsafe pouch. The line check is SIMULATED. The WR-83 second-family "
    "example formerly on this slide (CN03 device-name change: 0 of 8 in the original 28 Nov "
    "review, 8 of 8 in the 2 Dec regression on reconstructed inputs) is in "
    "docs/reviews/2026-11-28-wr83-second-family-reviewer-variation.md and on slide 7's limits line.",
)

# ---------------------------------------------------------------- 4 end to end

s = new()
title(s, "One Change, End to End: Impact to Release", "End-to-end coverage · working prototype")
shots = [
    (
        "shot_impact.png",
        "1  Impact",
        "Demo A affects 8 of 32 variants; where-used beside it cannot name the new elements",
    ),
    (
        "redline_demoA.png",
        "2  New artwork",
        "Rendered label + redline: green added, removed listed in red",
    ),
    (
        "shot_validation.png",
        "3  Verified",
        "Checked from the rendered file: decoded GS1 barcode, verdict 'selected checks passed'",
    ),
    (
        "shot_review.png",
        "4  Released",
        "RA and QA signed the same artifact hash; the gate released it",
    ),
]
for i, (img, head, cap) in enumerate(shots):
    x, y = 0.6 + (i % 2) * 6.15, 1.45 + (i // 2) * 2.25
    card(s, x, y, 5.95, 2.12, MIST)
    image_or_gap(s, img, x + 0.1, y + 0.1, 4.25, 1.92, f"{head}: {cap}")
    text(s, x + 4.45, y + 0.12, 1.42, 0.45, head, size=14, color=INK, bold=True)
    text(s, x + 4.45, y + 0.55, 1.42, 1.55, cap, size=11, color=INK)
_old, _new = LINE["scans"]["3_old_pack_wo2_superseded"], LINE["scans"]["2_current_pack_wo2"]
assert _old["decoded"]["product"] == _new["decoded"]["product"], "line-check evidence changed"
card(s, 0.6, 5.96, 12.1, 0.93, WHITE, INK2)
text(
    s,
    0.74,
    6.00,
    11.82,
    0.34,
    "Right variant, end to end: a new 9 Fr pouch beside a similar 7 Fr pouch on the same shelf",
    size=15,
    bold=True,
)
text(
    s,
    0.74,
    6.37,
    11.82,
    0.48,
    "Printed sizes compared and a 13 pt header chosen (was 10 pt); pouch and carton released "
    "together. On the line (simulated) a 9 Fr pouch in a 7 Fr carton, or a pouch printed before "
    "the change, is held.",
    size=13,
)
footer(s, 4, "[BUILT] [SYNTHETIC] [SIMULATED]")
notes(
    s,
    "Screens 1, 3 and 4 are captures of the local app on 6 Dec after a demo re-seed (change "
    "chg-20261206-60ad93d3, ECO eco-20261206-60ad93d3, revision rev-2d78a314c6, current symbols, "
    "app text renamed to VariantSafe). Screen 4: the pouch rev-2d78a314c6 after the team's RA "
    "and QA demo accounts signed artifact sha256:f1bad156 and QA released it; under ADR-037 its "
    "shelf carton rev-b7ecfc6172 (drafted and verified by the demo engineer) was signed and "
    "released with it in the same step (ledger #107 and #108). The redline (tile 2) is re-rendered offline with the current "
    "renderer by docs/deck/make_assets.py (render-0.2.0, distinct schematic symbols). "
    f"Line-check evidence: artifacts/line_check/{LINE_RUN}/. The same Demo A flow passes twice "
    "offline in dev.py demo-check. The screenshots above show the catheter Demo A. The separate "
    "WR-83-S browser test enabled lot tracking. Two US labels gained barcode field (10). "
    "Six EU labels also gained a LOT symbol and printed batch text. The final release closed the "
    "change order. The downloaded packs linked each revision to its change and both approvals. "
    "Source: docs/reviews/2026-12-02-clean-checkout-verification.md, commit 1e04ae4. "
    "The VariantSafe API replay uses generated scans and scripted reviewers. Source: tests/integration/test_submission_replay.py. "
    "Strip (6 Dec, ADR-037): the release gate releases pouch and carton of one SKU and language "
    "from the same change together; the pair check holds a pack level that is not the revision "
    "in effect (tests/integration/test_release_set.py, test_line_check.py "
    "test_pair_check_holds_a_pack_level_that_is_not_in_effect; generated captures in "
    "scripts/demo_pair_check.py, including the E8 pre-change pouch, now held).",
)

# ---------------------------------------------------------------- 5 architecture

s = new()
title(s, "Architecture & AI Safety Boundary", "AI/automation platform")
flow = [
    ("Facts", "synthetic PLM/ERP\n+ GUDID sample"),
    ("Rules", "typed YAML DSL\n10 + 1 via review"),
    ("Compiler", "obligations +\nclosure"),
    ("Authoring", "PDF + GS1\nDataMatrix"),
    ("Verifier", "text, barcode +\nsymbol pictures"),
    ("Governance", "gate · RA/QA ·\nhash ledger"),
    ("Evidence", "zip + SHA-256\nmanifest"),
]
for i, (head, sub) in enumerate(flow):
    x = 0.6 + i * 1.77
    card(s, x, 1.65, 1.6, 1.45, INK)
    text(s, x, 1.72, 1.6, 0.45, head, size=15, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
    text(s, x, 2.18, 1.6, 0.85, sub, size=11, color=WHITE, align=PP_ALIGN.CENTER)
    if i < len(flow) - 1:
        arr = s.shapes.add_shape(
            MSO_SHAPE.RIGHT_ARROW, Inches(x + 1.6), Inches(2.25), Inches(0.17), Inches(0.25)
        )
        arr.fill.solid()
        arr.fill.fore_color.rgb = AMBER
        arr.line.fill.background()
c = card(s, 0.6, 3.35, 5.9, 1.55, WHITE, AMBER)
text(
    s,
    0.8,
    3.45,
    5.5,
    1.4,
    [
        [
            ("AI lab (AODCL) sits OUTSIDE this path. ", {"bold": True, "color": RED}),
            (
                "Off by default; proposes candidate rules only. A candidate cannot approve, waive or "
                "release anything; it reaches a label only after an RA accepts it, a reviewed rule "
                "is written, and a normal change goes through impact, verification and two "
                "signatures (ADR-023). The pipeline above runs with no AI and no internet.",
                {},
            ),
        ],
    ],
    size=14,
)
perf = [
    ("Compile one variant", "0.81 ms p95"),
    ("Full 32-variant impact", "89 ms p95"),
    ("Render one label", "66 ms p95"),
    ("Verify one label", "87 ms p95"),
    ("Happy path, API", "2.5 s p50 (n=5)"),
    ("1,000-variant recompute", "1.8 s (1 run)"),
    ("Peak memory", "218 MB"),
]
card(s, 6.8, 3.35, 5.95, 3.4, MIST)
text(s, 7.0, 3.45, 5.6, 0.4, "Measured latency (probe runs, 21–22 Nov)", size=15, bold=True)
for i, (k, v) in enumerate(perf):
    text(s, 7.0, 3.9 + i * 0.37, 3.3, 0.35, k, size=13)
    text(s, 10.3, 3.9 + i * 0.37, 2.3, 0.35, v, size=13, bold=True, align=PP_ALIGN.RIGHT)
text(
    s,
    7.0,
    6.45,
    5.6,
    0.3,
    "Windows 11 laptop, AMD64 (16 logical CPUs), Python 3.12, SQLite",
    size=10,
    color=GREY,
    italic=True,
)
text(
    s,
    0.6,
    5.05,
    5.9,
    1.8,
    [
        [
            ("Stack: ", {"bold": True}),
            (
                "Python 3.12 · FastAPI · SQLAlchemy/Alembic · SQLite (PostgreSQL "
                "16 tested: 674 passed, 6 Dec) · React + TypeScript · ReportLab · Zint + zxing-cpp. ₹0 "
                "software cost; runs locally with no Docker.",
                {},
            ),
        ],
    ],
    size=13,
    color=GREY,
)
footer(s, 5, "[BUILT] [MEASURED]")
notes(
    s,
    "Latency: performance_review.md §1 (probe scripts perf_probe.py and perf_probe_api.py). "
    "These are probe runs, not benchmark runs; hardware as stated. Rules: 10 ACTIVE in "
    "data/curated_rules/rules plus 1 (EU manufacturer name and address) that came from the AI "
    "proposal on slide 6 and was finished through rule review (data/curated_rules/proposed); "
    "all 11 citations signed off by the project author. PostgreSQL: full suite 674 passed, "
    "1 skipped on 6 Dec (progress log); the later SQLite run that day had 681 passed after new "
    "tests were added, not yet re-run on PostgreSQL.",
)

# ---------------------------------------------------------------- 6 AODCL

s = new()
title(
    s,
    "From AI Proposal to Released Artwork",
    "Innovation in AI · regulatory awareness · live model",
)
pill(
    s,
    0.6,
    1.45,
    "LIVE MODEL · Gemini 2.5 Flash · 10 cases frozen before the first call · AI never approves",
    AMBER,
    INK,
)
steps6 = [
    ("1  Source", "MDR Annex I §23.2, saved and hashed (not model memory)"),
    (
        "2  Model",
        "Quoted clause 23.2(c) exactly and proposed: EU labels must carry the manufacturer's "
        "name and address",
    ),
    (
        "3  Gates",
        "schema · exact-quote evidence · typed DSL · market scope · known facts · "
        "counterexample lab → NEEDS REVIEW",
    ),
    (
        "4  People decide",
        "RA accepts; rule review finishes it as a rule (signed off by the "
        "project author, not an RA)",
    ),
    (
        "5  Governed change",
        "rule_add → 24 EU labels gain 2 elements → verified → RA + QA → released",
    ),
]
for i, (h, b) in enumerate(steps6):
    y = 2.0 + i * 0.86
    card(s, 0.6, y, 6.0, 0.76, MIST)
    text(s, 0.72, y + 0.04, 1.85, 0.68, h, size=14, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.55, y + 0.04, 3.98, 0.68, b, size=11, anchor=MSO_ANCHOR.MIDDLE)
card(s, 6.85, 2.0, 5.9, 2.45, MIST)
image_or_gap(s, "redline_bl01.png", 6.95, 2.07, 3.3, 2.31, "BL-01 redline")
text(
    s,
    10.35,
    2.1,
    2.3,
    2.3,
    [
        [("The artwork change", {"bold": True, "size": 13})],
        [
            (
                "EU German unit pouch: manufacturer name and address added (green) because of the "
                "model's proposal, after review and two signatures.",
                {},
            )
        ],
    ],
    size=11,
)
rows6 = [
    ("Frozen cases", "Supported", "No evidence", "Irrelevant", "Unsupported\npassed"),
    (
        "Pre-registered",
        ai_counts(AI_PRE, "supported"),
        ai_counts(AI_PRE, "insufficient"),
        ai_counts(AI_PRE, "irrelevant"),
        str(ai_unsupported(AI_PRE)),
    ),
    (
        "Post-hoc prompt",
        ai_counts(AI_POST, "supported"),
        ai_counts(AI_POST, "insufficient"),
        ai_counts(AI_POST, "irrelevant"),
        str(ai_unsupported(AI_POST)),
    ),
]
tbl = s.shapes.add_table(3, 5, Inches(6.85), Inches(4.58), Inches(5.9), Inches(1.15)).table
for j, wv in enumerate([1.6, 1.0, 1.1, 1.0, 1.2]):
    tbl.columns[j].width = Inches(wv)
for i, row in enumerate(rows6):
    for j, v in enumerate(row):
        cell = tbl.cell(i, j)
        cell.text = v
        for para in cell.text_frame.paragraphs:
            para.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            for run in para.runs:
                run.font.size, run.font.name = Pt(11), BODY
                run.font.bold = i == 0 or j == 0
                run.font.color.rgb = WHITE if i == 0 else INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK if i == 0 else (MIST if i % 2 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.05)
text(
    s,
    6.85,
    5.8,
    5.9,
    1.1,
    [
        [
            ("Read with care: ", {"bold": True}),
            (
                "the pre-registered result is the measured one; the post-hoc row used a clearer "
                "prompt written after seeing it, and BL-01's response comes from that run. "
                "10 cases written by the system's author (not independent); a raw count, not a "
                "model accuracy claim.",
                {},
            ),
        ]
    ],
    size=11,
    color=GREY,
)
footer(s, 6, "[BUILT] [MEASURED] [POST-HOC]")
notes(
    s,
    f"Pre-registered run artifacts/ai_runs/{AI_PRE_RUN}/ (prompt aodcl-prompt-2, amendment 1 "
    "committed before any call): "
    f"{AI_PRE['counts']['all']['correct']}/{AI_PRE['counts']['all']['n']}. POST-HOC run "
    f"artifacts/ai_runs/{AI_POST_RUN}/ (prompt-3: DSL examples and a scope note, amendment 2): "
    f"{AI_POST['counts']['all']['correct']}/{AI_POST['counts']['all']['n']}. Cases: "
    "data/ai_corpus/blinded_v1.yaml (frozen by hash, H-6). BL-01 end to end: "
    "artifacts/ai_runs/bl01-demo-20261122-192133/ (source passage, model response, gates, "
    "reviewer decision, reviewed rule, impact, redline, release and trace); RA/QA steps there "
    "were scripted demo users. Rule EU-MFR-NAME-ADDRESS lives in data/curated_rules/proposed/ "
    "and enters only through a rule_add change. Benchmark and seeded labels unchanged.",
)

# ---------------------------------------------------------------- 7 benchmark


def bars(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    cats: list[str],
    series: list[tuple[str, list[float]]],
    head: str,
) -> None:
    data = CategoryChartData()
    data.categories = cats
    for name, values in series:
        data.add_series(name, values)
    gf = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), data
    )
    ch = gf.chart
    ch.has_title = True
    ch.chart_title.text_frame.text = head
    tp = ch.chart_title.text_frame.paragraphs[0].runs[0].font
    tp.size, tp.bold, tp.name, tp.color.rgb = Pt(14), True, BODY, INK
    ch.has_legend = True
    ch.legend.position = XL_LEGEND_POSITION.BOTTOM
    ch.legend.include_in_layout = False
    ch.legend.font.size = Pt(11)
    ch.legend.font.name = BODY
    va = ch.value_axis
    va.maximum_scale, va.minimum_scale = 1.18, 0.0  # headroom so "100%" labels fit
    va.has_major_gridlines = False
    va.tick_label_position = XL_TICK_LABEL_POSITION.NONE
    va.major_tick_mark = XL_TICK_MARK.NONE
    va.format.line.fill.background()
    ca = ch.category_axis
    ca.tick_labels.font.size = Pt(11)
    ca.tick_labels.font.name = BODY
    ca.reverse_order = True
    plot = ch.plots[0]
    plot.gap_width = 60
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = "0%", False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.name = Pt(10), BODY
    for ser, col in zip(plot.series, (INK, AMBER, GREY)[: len(series)], strict=True):
        ser.format.fill.solid()
        ser.format.fill.fore_color.rgb = col


def r(d: dict[str, Any]) -> float:
    return float(d["x"]) / float(d["n"])


s = new()
title(
    s,
    "Benchmark: Same Inputs, Fair Baselines",
    "Accuracy & validation · held-out, pre-registered (B3 bars post-hoc)",
)
bars(
    s,
    0.5,
    1.45,
    6.2,
    3.25,
    [
        f"Impacted variants (n={T2['variant_recall_F']['n']})",
        f"Existing elements (n={T2['existing_element_recall_F']['n']})",
        f"New elements (n={T2['primary_newly_unmet_recall_F']['n']}, 1 event)",
    ],
    [
        (
            "VariantSafe",
            [
                r(T2["variant_recall_F"]),
                r(T2["existing_element_recall_F"]),
                r(T2["primary_newly_unmet_recall_F"]),
            ],
        ),
        (
            "Where-used B2",
            [
                r(T2["variant_recall_B2"]),
                r(T2["existing_element_recall_B2"]),
                r(T2["primary_newly_unmet_recall_B2"]),
            ],
        ),
        (
            "Rules re-run B3 (post-hoc)",
            [
                r(B3["variant_recall_B3"]),
                r(B3["existing_element_recall_B3"]),
                r(B3["primary_newly_unmet_recall_B3"]),
            ],
        ),
    ],
    "T2 change impact: recall, 20 held-out events",
)
stale_n = int(STALE["n"])
bars(
    s,
    6.85,
    1.45,
    6.0,
    3.25,
    [
        f"Faults caught (n={T1['F_label_blocking_recall']['n']})",
        f"Stale artwork caught (n={stale_n})",
        f"Correct labels wrongly flagged (n={T1['F_false_alarm_rate']['n']})",
    ],
    [
        (
            "VariantSafe verifier",
            [
                r(T1["F_label_blocking_recall"]),
                int(STALE["f_blocked"]) / stale_n,
                r(T1["F_false_alarm_rate"]),
            ],
        ),
        (
            "Artwork diff B1",
            [
                r(T1["B1_flag_recall"]),
                int(STALE["b1_flagged"]) / stale_n,
                r(T1["B1_flags_on_clean"]),
            ],
        ),
    ],
    "T1 artwork faults: 246 held-out labels",
)
card(s, 0.6, 4.85, 6.05, 1.95, MIST)
text(
    s,
    0.75,
    4.92,
    5.8,
    1.85,
    [
        [
            ("Raw counts · ", {"bold": True}),
            (
                f"T2 key disagreements 0 · variants {xn(T2['variant_recall_F'])} vs "
                f"{xn(T2['variant_recall_B2'])} (B3 {xn(B3['variant_recall_B3'])}) · existing elements "
                f"{xn(T2['existing_element_recall_F'])} vs {xn(T2['existing_element_recall_B2'])} "
                f"(B3 {xn(B3['existing_element_recall_B3'])}) · new elements "
                f"{xn(T2['primary_newly_unmet_recall_F'])} vs {xn(T2['primary_newly_unmet_recall_B2'])} · "
                f"T1 {xn(T1['F_label_blocking_recall'])} vs {xn(T1['B1_flag_recall'])} · governance "
                f"{S['T4']['passed']}/{S['T4']['tests']}",
                {},
            ),
        ],
        [
            ("Clustered 95% CI · ", {"bold": True}),
            (
                f"T1 {xn(T1_CLUSTER)}: {cci(T1_CLUSTER)} over {T1_CLUSTER['clusters']} base labels "
                f"(Wilson {ci(T1['F_label_blocking_recall'])[7:]}) · T2 variants "
                f"{xn(CX['T2']['variants_impacted_recall_F'])}: "
                f"{cci(CX['T2']['variants_impacted_recall_F'])} over "
                f"{CX['T2']['variants_impacted_recall_F']['clusters']} events · new elements: "
                "one event, no interval",
                {},
            ),
        ],
        [
            ("Run ", {"bold": True}),
            (
                f"{RUN} · pre-registration {PRE['sha256'][:19]}… · seed 20261122 "
                "· rerun byte-identical · B3 and clustered CIs post-hoc",
                {},
            ),
        ],
    ],
    size=11,
)
card(s, 6.85, 4.85, 5.9, 1.95, WHITE, RED)
text(
    s,
    7.0,
    4.92,
    5.65,
    1.85,
    [
        [
            ("One miss, shown: ", {"bold": True, "color": RED}),
            (
                "a removed lot number passed as “misplaced” because the same code is printed in the "
                "barcode text (D-003). Fixed afterwards; post-hoc rerun "
                f"{xn(SP['T1']['F_label_blocking_recall'])}, exactly 1 of 246 predictions changed. "
                f"The measured result stays {xn(T1['F_label_blocking_recall'])}.",
                {},
            ),
        ],
        [
            ("Limits: ", {"bold": True}),
            (
                "the benchmark covers one synthetic family (the WR-83 second-family check, 0/8, then 8/8 after a fix, is a separate, "
                "unfrozen exercise); the new-element result rests on one event; key, fault injector "
                "and verifier share one author. A blinded outside second-family challenge is "
                "prepared; its results are not in yet.",
                {},
            ),
        ],
    ],
    size=11,
)
footer(s, 7, "[MEASURED] [SYNTHETIC]")
notes(
    s,
    f"All numbers read from artifacts/evaluation/{RUN}/ci_summary.json. Wilson 95% CIs in "
    "benchmark.md §10. Where-used scores 0 on new elements by construction (it cannot name an "
    "absent element); the fairer comparisons are impacted variants and existing elements. "
    f"POST-HOC (not pre-registered, benchmark.md §11): B3 from {EXTRAS}; clustered intervals "
    "are the wider of a cluster bootstrap and Wilson with each cluster as one unit; the T1 one "
    f"is computed from {RUN}'s own files, the T2 one from {EXTRAS} (T2 outputs are identical "
    "across both runs).",
)

# ---------------------------------------------------------------- 8 failure + trace

s = new()
title(s, "Failure, Recovery, and Why-Am-I-Here Trace", "Traceability & auditability")
card(s, 0.6, 1.5, 7.6, 2.3, MIST)
image_or_gap(
    s, "shot_judge.png", 0.7, 1.58, 7.4, 2.14, "Judge mode: CORRUPT_GTIN → release refused"
)
text(
    s,
    8.45,
    1.55,
    4.3,
    2.25,
    [
        [
            ("Bad input, safe stop. ", {"bold": True}),
            (
                "A judge corrupts the GTIN check digit in a sandbox copy. The barcode decoded from the "
                "rendered image is invalid (UDI_INVALID), so the gate refuses release. Sandbox copies can "
                "never be signed or released.",
                {},
            ),
        ],
    ],
    size=14,
)
chain = [
    ("Element", "MR_CONDITIONS_STATEMENT · “MR Conditional. See the MRI Safety Information…”"),
    ("Obligation", "phrase MR_CONDITIONAL_STATEMENT (EN), blocking"),
    ("Rule", f"{TRACE['rules'][0]['rule']} · FDA MR guidance 2023 (non-binding: demo policy)"),
    (
        "Source",
        "saved official text, hash-pinned; AI source check, signed off by the project author",
    ),
    ("Fact", "mri_safety = “MR Conditional” (synthetic product record)"),
    ("Approvals", "RA and QA signed the same artifact hash"),
    ("ECO", f"{TRACE['eco']['eco_id']} linked to every affected variant"),
]
for i, (h, b) in enumerate(chain):
    col, row = (0, i) if i < 4 else (1, i - 4)
    x, y = 0.6 + col * 6.15, 4.0 + row * 0.66
    card(s, x, y, 5.95, 0.56, INK if i == 0 else MIST)
    text(
        s,
        x + 0.15,
        y + 0.03,
        1.25,
        0.5,
        h,
        size=13,
        bold=True,
        color=AMBER if i == 0 else INK,
        anchor=MSO_ANCHOR.MIDDLE,
    )
    text(
        s,
        x + 1.4,
        y + 0.03,
        4.45,
        0.5,
        b,
        size=11,
        color=WHITE if i == 0 else INK,
        anchor=MSO_ANCHOR.MIDDLE,
    )
text(
    s,
    6.75,
    5.98,
    5.95,
    0.85,
    [
        [
            ("Audit ledger: ", {"bold": True}),
            (
                "every state change, work order and line scan is hash-chained in the same transaction; "
                "an edited event is detected. Tamper-evident only: a database admin could rebuild it.",
                {},
            ),
        ]
    ],
    size=11,
    color=GREY,
)
footer(s, 8, "[BUILT] [SYNTHETIC]")
notes(
    s,
    f"Trace of revision rev-59dd0f48bf, element MR_CONDITIONS_STATEMENT: missing links "
    f"{TRACE['missing_links']}. Signatures are Part 11-style demonstration controls on "
    "simulated accounts, not validated electronic signatures. Judge screen captured 6 Dec: "
    "CORRUPT_GTIN on sandbox rev-sbx-9e401cee83, a copy of rev-2d78a314c6.",
)

# ---------------------------------------------------------------- 9 feasibility + economics

s = new()
title(
    s,
    "What It Saves: Missed Labels First, Time Later",
    "Measure & evaluate · error reduction · time · cost",
)


def _miss(d: dict[str, Any]) -> int:
    return int(d["n"]) - int(d["x"])


_b1_clean = T1["B1_flags_on_clean"]
err_rows = [
    (
        f"{_miss(T2['variant_recall_B2'])} → {_miss(T2['variant_recall_F'])}",
        f"affected label variants missed (where-used, of {T2['variant_recall_F']['n']})",
    ),
    (
        f"{_miss(T2['primary_newly_unmet_recall_B2'])} → "
        f"{_miss(T2['primary_newly_unmet_recall_F'])}",
        f"new required elements missed (where-used, of "
        f"{T2['primary_newly_unmet_recall_F']['n']}, one event)",
    ),
    (
        f"{_miss(T1['B1_flag_recall'])} → {_miss(T1['F_label_blocking_recall'])}",
        f"seeded label defects passed (artwork diff, of {T1['F_label_blocking_recall']['n']})",
    ),
    (
        f"{_b1_clean['x']} → {T1['F_false_alarm_rate']['x']}",
        f"correct labels flagged by mistake (artwork diff, of {_b1_clean['n']})",
    ),
]
card(s, 0.6, 1.55, 6.0, 3.45, INK)
text(
    s,
    0.85,
    1.65,
    5.6,
    0.62,
    [
        [("ERROR REDUCTION · MEASURED, HELD-OUT RUN", {"bold": True, "color": AMBER, "size": 13})],
        [("Same inputs: missed by today's method → missed by VariantSafe", {"color": MIST})],
    ],
    size=12,
    color=WHITE,
)
for k, (big, lbl) in enumerate(err_rows):
    y = 2.4 + k * 0.56
    text(s, 0.85, y, 1.75, 0.5, big, size=24, bold=True, color=AMBER, font=HEAD, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 2.65, y, 3.85, 0.5, lbl, size=12, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
text(
    s,
    0.85,
    4.62,
    5.6,
    0.36,
    "Baselines are automated stand-ins for today's practice, not measured human error rates. "
    "One synthetic family.",
    size=10,
    color=MIST,
    italic=True,
)
if TIMING:
    by_method: dict[str, list[str]] = {}
    all_correct = True
    for row in TIMING:
        if row["minutes"] is not None:
            by_method.setdefault(row["method"], []).append(f"{row['minutes']}")
            all_correct = all_correct and row["labels_correct"] == row["labels_expected"]
    n_task = TIMING[0]["labels_expected"]
    body9 = [
        [(f"Reviewer time · MEASURED, n=2 per method, {n_task}-label task", {"bold": True})],
        [
            ("By hand: ", {"bold": True}),
            (", ".join(by_method.get("manual", ["n/a"])) + " min   ", {}),
            ("With VariantSafe: ", {"bold": True}),
            (", ".join(by_method.get("labeltwin", ["n/a"])) + " min", {}),
            (f"   ·   all {n_task}/{n_task} correct" if all_correct else "", {}),
        ],
        [
            (
                "No time saving and no misses either way on a task this small. The gain we can "
                "measure is coverage across a whole portfolio; a pilot would time real changes.",
                {"italic": True, "color": GREY},
            )
        ],
    ]
    card(s, 0.6, 5.15, 6.0, 1.4, WHITE, GREEN)
else:
    body9 = [
        [("Reviewer time: PENDING", {"bold": True, "color": RED})],
        [("Crossover study protocol ready; measured minutes go here, nothing extrapolated.", {})],
    ]
    shp9 = card(s, 0.6, 5.15, 6.0, 1.4, WHITE, RED)
    shp9.line.dash_style = MSO_LINE_DASH_STYLE.DASH
text(s, 0.8, 5.22, 5.65, 1.3, body9, size=12)
facts9 = [
    ("₹0", "software cost: open source, runs locally"),
    ("2.5 s", "one full change via the API (p50, n=5)"),
    ("218 MB", "peak memory: a laptop is enough"),
]
for i, (big, lbl) in enumerate(facts9):
    x = 6.85 + i * 2.0
    card(s, x, 1.55, 1.9, 1.1, MIST)
    text(s, x + 0.1, 1.58, 1.7, 0.5, big, size=20, bold=True, color=INK, font=HEAD)
    text(s, x + 0.1, 2.05, 1.75, 0.58, lbl, size=10, color=INK)
pill(s, 6.85, 2.85, "SCENARIO · inputs ASSUMED, NOT MEASURED", AMBER, INK)
scen = [  # (manual min, assisted min, ₹/hour, correction min/change, fixed upkeep h/month)
    ("Low", 120, 60, 1200, 15, 8),
    ("Base", 360, 120, 2000, 30, 16),
    ("High", 900, 240, 3000, 60, 32),
]
rows9 = [
    (
        "Scenario",
        "Manual\nmin",
        "Assisted\nmin",
        "₹/hour",
        "Net ₹ per\nchange",
        "Break-even\n/month",
    )
]
for name, man, asst, rate, corr, fixed in scen:
    net = (man - asst) / 60 * rate - corr / 60 * rate
    be = (fixed * rate) / net
    rows9.append((name, str(man), str(asst), f"{rate:,}", f"{net:,.0f}", f"{be:.1f}"))
tbl = s.shapes.add_table(4, 6, Inches(6.85), Inches(3.3), Inches(5.9), Inches(1.6)).table
for i, row in enumerate(rows9):
    for j, v in enumerate(row):
        cell = tbl.cell(i, j)
        cell.text = v
        cell.margin_top = cell.margin_bottom = Inches(0.02)
        for para in cell.text_frame.paragraphs:
            para.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
            for run in para.runs:
                run.font.size, run.font.name = Pt(11), BODY
                run.font.bold = i == 0
                run.font.color.rgb = WHITE if i == 0 else INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = INK if i == 0 else (MIST if i % 2 else WHITE)
text(
    s,
    6.85,
    5.1,
    5.9,
    1.8,
    [
        [
            ("Net per change", {"bold": True}),
            (
                " = (manual − assisted min) / 60 × rate − correction min / 60 × rate − compute "
                "(₹0).  ",
                {},
            ),
            ("Break-even", {"bold": True}),
            (" = monthly rule upkeep (h × rate) / net per change.", {}),
        ],
        [
            ("Also assumed (low / base / high): ", {"bold": True}),
            (
                "correction "
                + " / ".join(str(sc[4]) for sc in scen)
                + " min per change; rule upkeep "
                + " / ".join(str(sc[5]) for sc in scen)
                + " h per month.",
                {},
            ),
        ],
        [
            (
                "An illustration for a pilot conversation, not proof of savings.",
                {"italic": True},
            )
        ],
    ],
    size=11,
    color=GREY,
)
footer(s, 9, "[MEASURED] [ASSUMED]")
notes(
    s,
    f"Error reduction: read from {RUN} (ci_summary.json). Misses = n − x per method on the same "
    "held-out inputs: T2 variant recall (where-used B2 vs VariantSafe), T2 newly unmet elements "
    "(one event, so no interval), T1 blocking recall (artwork diff B1 vs verifier) and T1 flags on "
    "the 54 clean labels. B2 and B1 are automated baselines standing in for a where-used search "
    "and a visual artwork comparison; they are not measured human error rates. Timing: run "
    "artifacts/timing_study/20261201-103831 (two CSE students, crossed order, 8-label tasks, "
    "facilitator = project author); both methods were 8/8 correct, so the task was too small to "
    "show coverage differences. Scenario formula from PROJECT.md §10; low/base/high inputs are the "
    "assistant's stated assumptions (user chose a labelled scenario, 22 Nov). Measured items: ₹0 "
    "software cost, 2.5 s happy path (perf_probe_api.py), 218 MB peak memory.",
)

# ---------------------------------------------------------------- 10 ten approaches: built / simulated / roadmap

s = new(dark=True)
text(
    s,
    0.6,
    0.32,
    12.1,
    0.4,
    "END-TO-END COVERAGE · THE CASE STUDY'S TEN APPROACHES",
    size=12,
    color=AMBER,
    bold=True,
)
text(
    s,
    0.6,
    0.62,
    12.1,
    0.8,
    "Ten Approaches: 8 Built, 1 Simulated, 1 Roadmap",
    size=34,
    color=WHITE,
    bold=True,
    font=HEAD,
)
approaches = [
    ("#", "Case study approach", "What VariantSafe does", "Screen", "Status"),
    (
        "1",
        "GenAI authoring assistant",
        "AI drafts one phrase from the cited clause; fixed checks; an RA approves it",
        "Wording Assistant",
        "BUILT · AI, live run",
    ),
    (
        "2",
        "AI compliance checker",
        "Uploaded label PDF: each required element looked for; GS1 barcode decoded from pixels",
        "Compliance Check",
        "BUILT · rule-based",
    ),
    (
        "3",
        "Smart change impact engine",
        "Recompiles every variant from facts × approved rules; names missing and stale elements",
        "Impact Workspace",
        f"BUILT · {xn(T2['variant_recall_F'])} found",
    ),
    (
        "4",
        "CV artwork validation",
        "Approved vs revised PDF: text, barcode, layout (> 0.5 mm) and graphic changes marked",
        "Artwork Compare",
        "BUILT · image + text",
    ),
    (
        "5",
        "Regulatory intelligence bot",
        "Fetched eCFR and EU MDR text vs the cited copy; 6 Dec: MDR Annex I 23.2(h) changed",
        "Source Re-check",
        "BUILT · on request",
    ),
    (
        "6",
        "Translation validation",
        "EN/DE/FR: missing or unapproved text, numbers, codes, glossary; AI back-translation",
        "Translation Check",
        "BUILT · AI + rules",
    ),
    (
        "7",
        "Voice / prompt to label",
        "A typed request picks the label to draft; a fixed reading checks the AI; injections ignored",
        "Label Studio",
        "BUILT · typed, no voice",
    ),
    (
        "8",
        "Predictive label quality",
        "Ranks every variant before release on visible signals: a triage order, not a probability",
        "Release Risk",
        "BUILT · rule-based",
    ),
    (
        "9",
        "AR label verification",
        "Work-order scan of a captured pack image; a 9 Fr pouch in a 7 Fr carton is held",
        "Line Check",
        "SIMULATED · no AR",
    ),
    (
        "10",
        "Agentic AI ecosystem",
        "AI proposes rules with quoted evidence; people decide; no agent approves or releases",
        "AI Obligation Lab",
        "ROADMAP · 1 step built",
    ),
]
widths = [0.45, 2.35, 5.85, 1.6, 1.85]
tbl_shape = s.shapes.add_table(
    len(approaches),
    5,
    Inches(0.6),
    Inches(1.5),
    Inches(sum(widths)),
    Inches(0.36 * len(approaches)),
)
tbl = tbl_shape.table
for j, wd in enumerate(widths):
    tbl.columns[j].width = Inches(wd)
for i, row in enumerate(approaches):
    tbl.rows[i].height = Inches(0.36)
    status = row[4]
    for j, v in enumerate(row):
        cell = tbl.cell(i, j)
        cell.text = v
        cell.margin_top = cell.margin_bottom = Inches(0.03)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        if i == 0:
            fill, fg = INK2, AMBER
        elif j == 4:
            fill, fg = (
                (GREEN, WHITE)
                if status.startswith("BUILT")
                else (AMBER, INK)
                if status.startswith("SIMULATED")
                else (GREY, WHITE)
            )
        else:
            fill, fg = (MIST if i % 2 else WHITE), INK
        cell.fill.solid()
        cell.fill.fore_color.rgb = fill
        for para in cell.text_frame.paragraphs:
            para.alignment = PP_ALIGN.CENTER if j == 0 else PP_ALIGN.LEFT
            for run in para.runs:
                run.font.size, run.font.name = Pt(11), BODY
                run.font.bold = i == 0 or j in (1, 4)
                run.font.color.rgb = fg
text(
    s,
    0.6,
    5.55,
    12.1,
    1.4,
    [
        [
            ("AI where it helps, never where it decides: ", {"bold": True, "color": AMBER}),
            (
                "approaches 1, 6, 7 and 10 call a live model (recorded runs on synthetic "
                "data) and a fixed check follows every answer; the rest are rule-based so each "
                "finding traces to a rule. Also simulated: product data and PLM/ERP feeds, demo "
                "users and signatures (not validated e-signatures), schematic symbols (not ISO "
                "artwork).",
                {"color": WHITE},
            ),
        ],
        [
            ("Pilot plan: ", {"bold": True, "color": AMBER}),
            (
                "1. An outside preparer and an RA test the rules on a second family (kit ready).  "
                "2. Repeat reviewer timing with more people (n=2 so far, no time saving seen).  "
                "3. One real, non-confidential product family.  4. Only then discuss savings.  "
                "Demo video: link added at submission.",
                {"color": WHITE},
            ),
        ],
    ],
    size=12,
)
footer(s, 10, "[BUILT] [SIMULATED] [ROADMAP]", dark=True)
notes(
    s,
    "Approach map sources (6 Dec): 1 FR-64/ADR-034, live run artifacts/ai_runs/20261205-165056-…-phrase-MR_CONDITIONAL_STATEMENT-de; 2 FR-45/ADR-029; 3 compiler + closure, held-out run "
    + RUN
    + "; 4 FR-46/ADR-030; 5 FR-48/ADR-032, fetched versions in data/sources/versions/ (eCFR unchanged; MDR 23.2(h) Annex VII -> Annex VI, not yet decided); 6 FR-47/ADR-031 + FR-65/ADR-035, live run 20261205-194401-…-back-SINGLE_USE-de, glossary AI-provisional (H-8); 7 FR-66/ADR-036, live run 20261206-052547-…-prompt-lp-…; 8 FR-49/ADR-033, weights not calibrated (H-9); 9 ADR-025 line check from captured images, no AR device; 10 AI Obligation Lab (ADR-018/023), live runs of 22 Nov on 10 frozen cases. Roadmap items no longer listed on the slide: independent RA review, rule gaps (MDR 23.2 d/i/q, Rx, serial, EO only), validated e-signature, external ledger anchoring, production effectivity and inventory (step 18), in-app rule approval, product import, OCR. "
    "Status words follow CLAUDE.md §6. Rule citations: AI source check, signed off by the "
    "project author on 23 Nov (H-1, H-7 closed; not an independent RA). Still open and disclosed "
    "here: ISO/ASTM symbol reference numbers (H-4) and the AI demo interpretations (H-5); see "
    "docs/humanisation-backlog.md. Answer key (H-2, 6 random events, 6/6) and the 10 AI test cases "
    "(H-6, 10/10) peer-reviewed on 1 Dec by a CSE student outside the team; T2 impact compares "
    "required elements only, not barcode lot/expiry or header text (D-005). "
    "Phrase wording (H-3): peer-reviewed on 1 Dec by a student reviewer who has seen the project "
    "code (not independent; French checked with Google Translate); not a qualified translation. "
    "Outside clause review (1 Dec): an AI data labeler (2 years; not an RA) reviewed 3 of 11 rules; its "
    "findings are disclosed as known gaps (requirement.md M-13): the Rx rule ignores the 21 CFR "
    "801.109(b) surgical-instrument exclusion and accepts only 'Rx only'; serial-only devices get "
    "no serial-number requirement and the printed batch value is not matched; sterile indication "
    "exists for EO only (no steam, radiation or missing-method case). Second family WR-83 "
    "(1 Dec): the prototype (then LabelTwin) missed a printed device-name change on all 8 long-ruler labels (D-004), "
    "as recorded at the time. Slide 3 shows the subsequent fix on the reconstructed rename case. "
    "That regression checks printed impact. Broader rule coverage remains a separate issue. "
    "Added 5-6 Dec, all advisory (they never approve, block or release): compliance check of an "
    "uploaded PDF (FR-45), artwork compare (FR-46), translation check (FR-47), source re-check "
    "(FR-48), release-risk triage order (FR-49), AI wording drafts (FR-64), AI back-translation "
    "(FR-65) and prompt to label (FR-66). Still open, written by Claude and marked "
    "ai_provisional: translation glossary (H-8), release-risk weights, not calibrated (H-9), "
    "claim-word list (H-10), back-translation negation words (H-11), prompt-to-label word lists "
    "and fixtures (H-12). Source re-check on 6 Dec: eCFR 21 CFR 801 unchanged as of 3 Dec; the "
    "EU MDR consolidated text of 1 Jan 2026 reads 'Part C of Annex VI' in Annex I 23.2(h) where "
    "the cited 2017 text reads 'Annex VII'; marked for review, not yet decided.",
)

prs.core_properties.title = "VariantSafe medical device labeling"
prs.core_properties.subject = "TELIPORT Season 4, Case Study 4, Round 2"
prs.save(OUT)
print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB, {len(prs.slides)} slides)")
missing = [
    n
    for n in ("shot_impact.png", "shot_validation.png", "shot_review.png", "shot_judge.png")
    if not (ASSETS / n).is_file()
]
if missing:
    print("screenshots still to capture:", ", ".join(missing))
