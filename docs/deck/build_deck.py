"""Build the Round 2 deck (PROJECT.md §10): docs/deck/VariantSafe_Round2.pptx, on the official
TELIPORT Season 4 submission template (teliport-s4-template.pptx: its cover and its two logos).

Every benchmark number is READ from the logged run files (never retyped), and the script fails
if a run file is missing. Latency figures come from performance_review.md (probe runs on the named
hardware). Economics are a labelled scenario (ASSUMED, NOT MEASURED), user decision 22 Nov.

Usage: uv run python docs/deck/build_deck.py
"""

import csv
import io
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
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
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

# Palette from the template: its blue and yellow; red/green only for pass/fail.
INK = RGBColor(0x0B, 0x2F, 0x55)
INK2 = RGBColor(0x0A, 0x6F, 0xB0)
MIST = RGBColor(0xE9, 0xF4, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
AMBER = RGBColor(0xFD, 0xC0, 0x2F)
RED = RGBColor(0xB8, 0x32, 0x27)
GREEN = RGBColor(0x2E, 0x7D, 0x4F)
GREY = RGBColor(0x5A, 0x67, 0x6C)
HEAD, BODY = "Calibri", "Calibri"
TESTS = 1001  # full run of 9 Dec 2026
INSTITUTE = ""  # the team's college, shown on the cover when filled in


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


# The AI results of 8 Dec, read from their result files.
EV = ROOT / "artifacts" / "evaluation"
LABELS_BEFORE = load(EV / "20261208-070840-everyday-AI_OFF" / "result.json")
LABELS_LIVE = load(EV / "20261208-074046-everyday-LIVE" / "result.json")
CHANGES_LIVE = load(EV / "20261208-084903-everyday-changes-LIVE" / "result.json")
LAYOUTS = load(EV / "20261208-120212-everyday-layouts-REPLAY" / "result.json")


def of(d: dict[str, Any], key: str = "correct") -> str:
    return f"{d[key]}/{d['total']}"


prs = Presentation(str(DECK / "teliport-s4-template.pptx"))
COVER, SAMPLE = prs.slides[0], prs.slides[1]
TITLE_ONLY = next(
    x for x in SAMPLE.slide_layout.slide_master.slide_layouts if x.name == "Title Only"
)
LOGOS = [
    (
        p.image.blob,
        (p.left, p.top, p.width, p.height),
        (p.crop_left, p.crop_top, p.crop_right, p.crop_bottom),
    )
    for p in SAMPLE.shapes
    if p.shape_type == MSO_SHAPE_TYPE.PICTURE
]
assert len(LOGOS) == 2, "the template's content slide has two logos"
prs.part.drop_rel(prs.slides._sldIdLst[1].rId)  # the empty sample slide: ours replace it
del prs.slides._sldIdLst[1]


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
    """Between the two template logos, so the whole slide below stays free."""
    k = text(slide, 2.75, 0.1, 9.4, 0.3, kicker.upper(), size=11, color=INK2, bold=True)
    ph = slide.shapes.title
    ph.left, ph.top, ph.width, ph.height = Inches(2.75), Inches(0.34), Inches(9.4), Inches(0.55)
    tf = ph.text_frame
    tf.margin_left = Inches(0.05)
    tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.text = t
    f = tf.paragraphs[0].runs[0].font
    f.size, f.bold, f.name, f.color.rgb = Pt(28), True, HEAD, INK
    k.name, ph.name = "fixed kicker", "fixed title"


def footer(slide: Any, n: int, labels: str) -> None:
    for x, w, t, kw in (
        (0.45, 9.6, SAFETY, {"italic": True}),
        (9.95, 2.5, labels, {"bold": True, "align": PP_ALIGN.RIGHT}),
        (12.45, 0.45, str(n), {"align": PP_ALIGN.RIGHT}),
    ):
        text(slide, x, 7.14, w, 0.3, t, size=9, color=GREY, **kw).name = "fixed footer"


def shift(slide: Any, dy: float) -> None:
    """Move a slide's body up or down; title, logos and footer stay."""
    for shp in slide.shapes:
        if not shp.name.startswith("fixed"):
            shp.top = shp.top + Inches(dy)


def arrow(slide: Any, x: float, y: float) -> None:
    arr = slide.shapes.add_shape(
        MSO_SHAPE.RIGHT_ARROW, Inches(x), Inches(y), Inches(0.17), Inches(0.26)
    )
    arr.fill.solid()
    arr.fill.fore_color.rgb = AMBER
    arr.line.fill.background()


def bullets(slide: Any, x: float, y: float, w: float, h: float, items: list[str], **kw: Any) -> None:
    mark = kw.pop("mark", INK2)
    text(slide, x, y, w, h, [[("▸ ", {"color": mark, "bold": True}), (t, {})] for t in items], **kw)


def table(
    slide: Any,
    x: float,
    y: float,
    widths: list[float],
    row_h: float,
    rows: list[tuple[str, ...]],
    size: float = 11,
    bold_cols: tuple[int, ...] = (0,),
) -> Any:
    shp = slide.shapes.add_table(
        len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows))
    )
    tb = shp.table
    for j, wd in enumerate(widths):
        tb.columns[j].width = Inches(wd)
    for i, row in enumerate(rows):
        tb.rows[i].height = Inches(row_h)
        for j, v in enumerate(row):
            cell = tb.cell(i, j)
            cell.text = v
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            cell.fill.fore_color.rgb = INK if i == 0 else (MIST if i % 2 else WHITE)
            for para in cell.text_frame.paragraphs:
                for run in para.runs:
                    run.font.size, run.font.name = Pt(size), BODY
                    run.font.bold = i == 0 or j in bold_cols
                    run.font.color.rgb = WHITE if i == 0 else INK
    return tb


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


def notes(slide: Any, t: str) -> None:
    slide.notes_slide.notes_text_frame.text = t


def new() -> Any:
    s = prs.slides.add_slide(TITLE_ONLY)
    for blob, pos, crop in LOGOS:
        p = s.shapes.add_picture(io.BytesIO(blob), *pos)
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
        p.name = "fixed logo"
    return s


# ---------------------------------------------------------------- 1 cover (the template's own slide)

_t2v, _t2v_b = T2["variant_recall_F"], T2["variant_recall_B2"]
_t2n, _t2n_b = T2["primary_newly_unmet_recall_F"], T2["primary_newly_unmet_recall_B2"]
_t1, _t1_fa = T1["F_label_blocking_recall"], T1["F_false_alarm_rate"]


def fill(shape: Any, box: tuple[float, ...], lines: list[tuple[str, int, bool, RGBColor]]) -> None:
    shape.left, shape.top, shape.width, shape.height = (Inches(v) for v in box)
    tf = shape.text_frame
    tf.word_wrap = True
    tf.clear()
    for i, (t, size, bold, color) in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.CENTER
        run = p.add_run()
        run.text = t
        f = run.font
        f.size, f.bold, f.name, f.color.rgb = Pt(size), bold, HEAD, color


_case = next(x for x in COVER.shapes if x.has_text_frame and x.text_frame.text.startswith("Case"))
fill(
    _case,
    (1.7, 1.98, 9.9, 0.6),
    [("Case Study No. 4: Medical Device Labeling Automation", 22, False, INK)],
)
fill(
    COVER.shapes.title,
    (1.7, 2.6, 9.9, 1.8),
    [
        ("VariantSafe", 54, True, INK),
        ("Say what changed. Every affected label is found, redrawn and checked.", 22, False, INK),
        ("People decide and sign.", 22, True, INK2),
    ],
)
fill(
    COVER.placeholders[1],
    (3.2, 4.65, 6.9, 1.3),
    [
        ("Team Zenith", 26, True, INK),
        ("Sandeep Singh  ·  Pranjal Tyagi", 20, False, INK),
        *([(INSTITUTE, 16, False, INK)] if INSTITUTE else []),
    ],
)
notes(
    COVER,
    "Official TELIPORT Season 4 cover. VariantSafe is the current name of the prototype first called "
    "LabelTwin; the benchmark runs and some file names carry the earlier name. " + SAFETY,
)

# ---------------------------------------------------------------- chart helper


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


def share(d: dict[str, Any]) -> float:
    return float(d["x"]) / float(d["n"])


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
        "4 Reg. assessment: a timer watches the law, AI proposes a rule, RA approves",
        "15 Final QC: auto gate, then QA signs",
        "—",
    ),
    (
        "Lower miss risk",
        "1 Product info · 2 Understanding\n3 Markets · 12 Revision\n"
        "13 Change order · 14 Doc control\n16 Release",
        "8 Content: AI drafts wording, layout\n10 Review: risk-ranked queue",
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
shift(s, -0.45)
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

# ---------------------------------------------------------------- 3 the gap

s = new()
title(s, "The Gap: You Cannot Search for What Is Not There", "Understanding the problem · our idea")
# The raw openFDA pages are git-ignored; their record in docs/reviews is not.
_record = (ROOT / "docs/reviews/2026-12-06-openfda-recheck.md").read_text(encoding="utf-8")
RECALLS = next(x for x in _record.splitlines() if x.startswith("| Unique recall events")).split("|")[3]
assert "`meta.last_updated` 2026-12-03" in _record
card(s, 0.45, 1.1, 12.4, 1.0, MIST)
text(
    s,
    0.65,
    1.15,
    12.0,
    0.9,
    [
        [
            ("Why it matters: ", {"bold": True}),
            (
                f"FDA's open data lists a labeling cause for {RECALLS.strip()} device recall "
                "events (data to 3 Dec 2026). Today teams look up where a changed "
                "field is used. That finds old text to correct. It cannot find a new warning or symbol "
                "that no label carries yet.",
                {},
            ),
        ]
    ],
    size=16,
)
gap = [
    (
        "Today: where-used search",
        GREY,
        [
            "Looks for the changed field on old labels",
            "Finds only what is already printed",
            "A new requirement is found only if an expert thinks of it",
        ],
    ),
    (
        "VariantSafe: what must be there",
        INK,
        [
            "Works out what every label must carry, from product facts and cited rules",
            "Compares that with the approved labels, both ways",
            "Names what is missing, what is out of date, and why",
        ],
    ),
    (
        "And the right label on the right pack",
        INK2,
        [
            "Pouch and carton of one change are released together",
            "A new 9 Fr pouch is compared with its 7 Fr sibling",
            "A line scan (simulated) holds an old or wrong pack",
        ],
    ),
]
for i, (h, col, items) in enumerate(gap):
    x = 0.45 + i * 4.18
    card(s, x, 2.3, 4.04, 2.3, col)
    text(s, x + 0.2, 2.38, 3.7, 0.45, h, size=17, bold=True, color=WHITE if col == GREY else AMBER)
    bullets(s, x + 0.2, 2.87, 3.7, 1.7, items, size=13.5, color=WHITE, mark=AMBER)
stats = [
    (xn(_t2v), "affected labels found", f"where-used search: {xn(_t2v_b)}"),
    (
        xn(_t2n),
        "new required elements named",
        f"where-used search: {xn(_t2n_b)} (one change event)",
    ),
    (
        xn(_t1),
        "seeded label defects blocked",
        f"{_t1_fa['x']} of {_t1_fa['n']} correct labels wrongly flagged",
    ),
]
for i, (big, lab, small) in enumerate(stats):
    x = 0.45 + i * 4.18
    card(s, x, 4.8, 4.04, 1.72, WHITE, INK2)
    text(s, x + 0.2, 4.82, 3.7, 0.8, big, size=40, bold=True, color=INK2)
    text(s, x + 0.2, 5.58, 3.7, 0.4, lab, size=16, bold=True)
    text(s, x + 0.2, 5.96, 3.7, 0.5, small, size=13, color=GREY)
text(
    s,
    0.45,
    6.6,
    12.4,
    0.45,
    "Measured on change events kept aside and registered before scoring: one made-up catheter family, 32 US "
    "and EU labels in English, German and French. Details and the one miss: slide 8.",
    size=11.5,
    color=GREY,
    italic=True,
)
footer(s, 3, "[MEASURED] [SYNTHETIC]")
notes(
    s,
    "openFDA re-run on 6 Dec (docs/reviews/2026-12-06-openfda-recheck.md). The recall count says labeling "
    "recalls are common; it does not say how many this prototype would have prevented. Benchmark numbers "
    f"are read from run {RUN}. Where-used scores 0 on new elements by construction: it cannot name an "
    "absent element. The sibling comparison thresholds are design heuristics, no reduction in picking "
    "errors is claimed, and the line check is SIMULATED (ADR-025, ADR-037).",
)

# ---------------------------------------------------------------- 4 end to end

s = new()
title(s, "One Sentence Updates 24 Labels", "End-to-end coverage · working prototype")
shots = [
    (
        "shot_agent_run.jpg",
        "1  Say it",
        "“All catheters are now sterilised by radiation instead of ethylene oxide.” 24 of 32 labels "
        "must change. The wording is new, so the run waits until an RA approves it.",
    ),
    (
        "label_radiation_de.png",
        "2  New label",
        "AI drafted the wording, an RA account approved it, the symbol changed. 24 labels were "
        "drafted; this German one has 0 blocking findings.",
    ),
    (
        "shot_scanner.jpg",
        "3  Checked in print",
        "Live Scanner compares a printed label with the approved artwork, part by part. One symbol "
        "is wrong: do not use. (Simulated photo; no AI.)",
    ),
    (
        "shot_signatures.jpg",
        "4  Two signatures",
        "RA and QA sign the same file: both cards show its fingerprint. A changed file needs new "
        "signatures. (Shown: the MRI change.)",
    ),
]
for i, (img, h, cap) in enumerate(shots):
    x, y = 0.45 + (i % 2) * 6.26, 1.1 + (i // 2) * 2.68
    card(s, x, y, 6.14, 2.56, MIST)
    image_or_gap(s, img, x + 0.1, y + 0.1, 3.75, 2.36, h)
    text(s, x + 3.93, y + 0.1, 2.15, 0.4, h, size=15, bold=True, color=INK2)
    text(s, x + 3.93, y + 0.5, 2.15, 2.0, cap, size=12.5)
text(
    s,
    0.45,
    6.48,
    12.4,
    0.6,
    [
        [
            ("Covers the case study's 18 steps: ", {"bold": True}),
            (
                "from product data to release. The line scan (step 17) is simulated and the production "
                "switch-over (step 18) is on the roadmap. Each change gets a change order, each released "
                "label an evidence pack.",
                {},
            ),
        ]
    ],
    size=13,
)
footer(s, 4, "[BUILT] [SYNTHETIC]")
notes(
    s,
    "Screens 1, 3 and 4 were taken on 9 Dec on a test copy of the clean demo start, with AI requests off. "
    "Screen 1: Agent Run waiting for wording approval; its English draft is the saved real Gemini answer "
    "(RECORDED). Screen 2: hand run of 8 Dec (artifacts/evaluation/20261208-hand-run-P2-D3/): Gemini drafts in "
    "EN, DE and FR, adopted as engineer, approved with the demo RA account by the project author (not a "
    "regulatory professional or translator); the CVC-7020-20-3L unit pouch, EU German: 0 blocking and 4 review "
    "findings, the four being EU rules added by a separate change (H-13); those 24 labels were not signed or "
    "released. Screen 3: Live Scanner (FR-78, ADR-048) with its simulated photo 'One symbol is wrong' of the "
    "US shelf box CVC-7020-20-3L; fixed rules, no AI, nothing stored; not yet tried with a real camera and "
    "print. Screen 4: Review & Evidence of that shelf box (rev-624e7fb934) after 'All catheters are now MR "
    "Conditional' was signed with the demo RA and QA accounts and released with its pouch on the test copy. "
    "The MRI symbol is a placeholder, not the standard artwork. Signatures are Part 11-style demonstration "
    "controls on simulated accounts, not validated electronic signatures.",
)

# ---------------------------------------------------------------- 5 agents

s = new()
title(s, "Five Agents Do the Work, People Decide", "Agentic AI platform · automation workflow")
card(s, 0.45, 1.08, 12.4, 0.62, INK)
text(
    s,
    0.65,
    1.1,
    12.0,
    0.58,
    [
        [
            ("Typed or spoken request:  ", {"color": AMBER, "bold": True}),
            ("“The 20 cm triple lumen catheter now has a shelf life of 30 months”", {}),
        ]
    ],
    size=17,
    color=WHITE,
    anchor=MSO_ANCHOR.MIDDLE,
)
agents = [
    (
        "1  Impact",
        "AI + fixed reader",
        "Reads the request and finds every label that must change",
        "24 → 30 months; 8 of 32 labels",
    ),
    (
        "2  Writer",
        "AI + fixed checks",
        "Drafts missing wording, translates it, reads it back, repairs it",
        "No new wording needed here",
    ),
    (
        "3  Designer",
        "AI + fixed checks",
        "Proposes a layout and repairs it when the checks refuse it",
        "Layouts shown side by side",
    ),
    (
        "4  Checker",
        "Fixed rules, no AI",
        "Reads the finished PDF: text, symbols, barcode decoded",
        "8 of 8 labels: no blocking problem",
    ),
    (
        "5  Audit",
        "Fixed code, no AI",
        "Checks that every step is in the tamper-evident log",
        "36 events, chain intact",
    ),
]
for i, (h, who, job, result) in enumerate(agents):
    x = 0.45 + i * 2.51
    card(s, x, 1.9, 2.36, 2.95, MIST)
    text(s, x + 0.1, 1.97, 2.2, 0.42, h, size=18, bold=True)
    text(s, x + 0.1, 2.38, 2.2, 0.32, who, size=12, bold=True, color=INK2 if "AI +" in who else GREY)
    text(s, x + 0.1, 2.72, 2.2, 1.1, job, size=13.5)
    text(s, x + 0.1, 3.88, 2.2, 0.28, "In this practice run", size=11, color=GREY, bold=True)
    text(s, x + 0.1, 4.14, 2.2, 0.65, result, size=13.5, bold=True)
    if i < len(agents) - 1:
        arrow(s, x + 2.35, 3.2)
text(
    s, 0.45, 5.0, 12.4, 0.35, "The run stops and waits for a person, every time:", size=15, bold=True
)
stops = [
    ("New wording", "RA approves it"),
    ("The change", "Engineer confirms old and new values"),
    ("The layout", "Engineer picks one"),
    ("Every label", "RA signs, then a different QA person"),
]
for i, (h, t) in enumerate(stops):
    x = 0.45 + i * 3.13
    card(s, x, 5.38, 3.0, 0.82, WHITE, AMBER)
    text(s, x + 0.12, 5.4, 2.8, 0.36, h, size=14, bold=True)
    text(s, x + 0.12, 5.74, 2.85, 0.42, t, size=12.5)
text(
    s,
    0.45,
    6.33,
    12.4,
    0.75,
    [
        [
            ("Why a company can trust it: ", {"bold": True, "color": INK2}),
            (
                "the program fixes the order of the steps, so no model plans its own way. No agent can "
                "approve wording, confirm a change, sign or release. With AI or the internet off, the fixed "
                "parts still work.",
                {},
            ),
        ]
    ],
    size=14,
)
footer(s, 5, "[BUILT] [SYNTHETIC]")
notes(
    s,
    "Agent Run screen (FR-76, ADR-045). The example is a practice run of 8 Dec with live AI off "
    "(artifacts/evaluation/20261208-practice-run-P3-P4/). Its AI layout came from a stand-in written for the "
    "screen test, so this slide claims no AI layout result; the real Gemini layouts are on slide 6. Checker in "
    "that run: 2 labels passed the selected checks, 6 have points for a person to look at, 0 blocked. "
    "Nothing in a run signs or releases: tests/integration/test_agent_runs_api.py. Writer loop: ADR-047, at "
    "most 3 tries; in live runs of 8 Dec two French texts were rejected and repaired on try 2. Voice uses the "
    "browser's speech recognition; Chrome may send the sound to Google.",
)

# ---------------------------------------------------------------- 6 AI label design

s = new()
title(s, "AI Designs the Label and Repairs Its Own Layout", "Innovation in label design using AI")
_c1 = next(x for x in LAYOUTS["rows"] if x["id"] == "C1")
assert _c1["followed_ai"] and not _c1["followed_standard"] and not _c1["followed_search"]
assert not any(o["accepted"] for o in _c1["tries"][0]["options"]) and len(_c1["tries"]) == 2
card(s, 0.45, 1.08, 12.4, 0.62, INK)
text(
    s,
    0.65,
    1.1,
    12.0,
    0.58,
    [
        [
            ("A user's wish:  ", {"color": AMBER, "bold": True}),
            (f"“{_c1['wish'].rstrip('.')}”", {}),
        ]
    ],
    size=15,
    color=WHITE,
    anchor=MSO_ANCHOR.MIDDLE,
)
card(s, 0.45, 1.88, 3.95, 3.0, MIST)
text(s, 0.55, 1.93, 3.75, 0.35, "Standard layout: wish not met", size=14, bold=True, color=GREY)
image_or_gap(s, "layout_standard.png", 0.55, 2.3, 3.75, 2.5, "standard layout")
card(s, 4.55, 1.88, 3.9, 3.0, WHITE, RED)
text(s, 4.68, 1.93, 3.7, 0.35, "AI try 1: refused by fixed checks", size=14, bold=True, color=RED)
text(
    s,
    4.68,
    2.35,
    3.65,
    2.5,
    [
        [("It did not fit on the pouch at the smallest allowed text size (6 pt).", {})],
        [("The reason and the measured sizes go back to the model. It may try 3 times.", {})],
        [
            (
                "The checks never change: nothing missing, nothing apart that belongs together, clear "
                "space around the barcode.",
                {"bold": True},
            )
        ],
    ],
    size=13.5,
)
card(s, 8.6, 1.88, 4.25, 3.0, WHITE, GREEN)
text(s, 8.7, 1.93, 4.05, 0.35, "AI try 2: passes, wish met", size=14, bold=True, color=GREEN)
image_or_gap(s, "layout_c1_ai.png", 8.75, 2.3, 3.95, 2.5, "AI layout")
text(
    s,
    0.45,
    4.98,
    6.0,
    0.35,
    f"Wishes met, of {LAYOUTS['total']} written by an outside student",
    size=14,
    bold=True,
)
methods = [
    ("Fixed search, no AI", "followed_by_fixed_search", GREY),
    ("Standard layout", "followed_by_standard_layout", GREY),
    ("AI, first try", "followed_by_ai_after_first_try", INK2),
    ("AI after its repairs", "followed_by_ai", INK2),
]
for i, (lab, key, col) in enumerate(methods):
    y, got = 5.36 + i * 0.41, LAYOUTS[key]
    text(s, 0.45, y, 1.95, 0.36, lab, size=13, bold=i == 3, anchor=MSO_ANCHOR.MIDDLE)
    bar = s.shapes.add_shape(
        MSO_SHAPE.RECTANGLE,
        Inches(2.45),
        Inches(y + 0.05),
        Inches(3.3 * got / LAYOUTS["total"]),
        Inches(0.27),
    )
    bar.fill.solid()
    bar.fill.fore_color.rgb = col
    bar.line.fill.background()
    bx = 2.5 + 3.3 * got / LAYOUTS["total"]
    text(s, bx, y, 0.9, 0.36, f"{got}", size=15, bold=True, anchor=MSO_ANCHOR.MIDDLE)
assert LABELS_LIVE["wrong_without_warning"] == CHANGES_LIVE["wrong_without_warning"] == 0
plain = [
    (of(LABELS_LIVE), f"everyday requests pick the right label (first version: {of(LABELS_BEFORE)}, no AI)"),
    (of(CHANGES_LIVE), "everyday sentences give the right product change"),
    ("0", "wrong answers without a warning in these 30"),
]
text(
    s, 6.6, 4.98, 6.25, 0.35, "It understands plain words (live Gemini 2.5 Flash)", size=14, bold=True
)
for i, (big, lab) in enumerate(plain):
    y = 5.33 + i * 0.4
    text(s, 6.6, y, 0.95, 0.4, big, size=18, bold=True, color=INK2, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 7.5, y, 5.35, 0.4, lab, size=12.5, anchor=MSO_ANCHOR.MIDDLE)
text(
    s,
    6.6,
    6.55,
    6.25,
    0.58,
    "Not a blind test: the developer had read the sentences and improved the layout prompt once after seeing "
    "answers. Missed: two wrong heights, one larger word (not possible in our app).",
    size=11,
    color=GREY,
    italic=True,
)
footer(s, 6, "[BUILT] [MEASURED]")
notes(
    s,
    "Layout loop: ADR-044, artifacts/evaluation/20261208-120212-everyday-layouts-REPLAY/ (live gemini-2.5-flash "
    f"answers, replayed), label {LAYOUTS['label']}. Accepted AI layouts: {LAYOUTS['accepted_ai_layouts']}, of "
    f"which {LAYOUTS['accepted_ai_layouts_that_fail_a_second_check']} fail a second check. Missed: C3, C6, C9. "
    "The target we set ourselves was 8 of 10 and is not reached. The AI only places approved elements here; it "
    "never writes them. Everyday requests and changes: 20261208-074046-everyday-LIVE and "
    "20261208-084903-everyday-changes-LIVE. With AI off, the improved fixed reader also gets 20/20 and 10/10, so "
    "these two results do not show that the model is needed. All sentences and expected answers are in "
    "data/ai_corpus/everyday_v1.txt, by an outside student.",
)

# ---------------------------------------------------------------- 7 platform

s = new()
title(s, "Platform: Rules Decide, AI Proposes", "System architecture · regulatory awareness")
flow = [
    ("Facts", "product data\n(synthetic PLM/ERP)"),
    ("Rules", "cite FDA and\nEU MDR clauses"),
    ("Compiler", "what each label\nmust carry"),
    ("Authoring", "PDF, symbols,\nGS1 barcode"),
    ("Verifier", "reads the PDF,\ndecodes barcode"),
    ("Release gate", "RA + QA sign\nthe same file"),
    ("Evidence", "tamper-evident\nlog, trace, zip"),
]
for i, (h, what) in enumerate(flow):
    x = 0.45 + i * 1.797
    card(s, x, 1.1, 1.62, 1.15, INK)
    text(s, x, 1.14, 1.62, 0.4, h, size=15, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
    text(s, x, 1.54, 1.62, 0.68, what, size=12, color=WHITE, align=PP_ALIGN.CENTER)
    if i < len(flow) - 1:
        arrow(s, x + 1.62, 1.55)
text(
    s,
    0.45,
    2.31,
    12.4,
    0.4,
    "This path uses no AI and needs no internet. The AI agents sit beside it, and what they produce must pass it.",
    size=14.5,
    bold=True,
    color=INK2,
)
WATCH = (EV / "20261208-timer-online-check-P4" / "result.txt").read_text(encoding="utf-8")
assert "same text as of 2026-12-04" in WATCH and "same text as of 2026-11-09" in WATCH
card(s, 0.45, 2.8, 5.25, 3.6, MIST)
text(s, 0.6, 2.87, 5.0, 0.4, "It watches the law and forecasts the change", size=16, bold=True)
image_or_gap(s, "shot_forecast.jpg", 0.57, 3.3, 5.01, 1.21, "Change Forecast heatmap")
bullets(
    s,
    0.6,
    4.58,
    4.98,
    1.8,
    [
        "Once a day the app asks the official US (eCFR) and EU sites for newer text. Real alert: the EU text "
        "in force differs from the 2017 text we cite (Annex I 23.2): 7 rules, 24 labels to review",
        "Change Forecast tries every possible change on every label: the 4 new EU rules would make 24 of 32 "
        "fail. Rules only, no AI, no probability",
    ],
    size=12.5,
)
platform = [
    (
        "AI proposes a rule, with proof",
        [
            "Gemini quoted EU MDR clause 23.2(c) word for word and proposed: show the manufacturer's name "
            "and address",
            "Fixed gates test the quote, the market and counterexamples; then people review it",
            f"10 frozen cases: {ai_unsupported(AI_PRE)} unsupported proposals got through; "
            f"{ai_counts(AI_PRE, 'supported')} real rules found at first, {ai_counts(AI_POST, 'supported')} "
            "with a better prompt (not blind)",
        ],
    ),
    (
        "Fast, small, cheap to run",
        [
            "32 labels re-checked in 89 ms; 1,000 in 1.8 s",
            "One label verified in 87 ms; 218 MB memory, on a laptop",
            "₹0 software licences; a daily cap on AI calls",
            "Python, FastAPI, React; SQLite or PostgreSQL",
            f"{TESTS:,} automated tests pass",
        ],
    ),
]
for i, (h, items) in enumerate(platform):
    x = 5.85 + i * 3.6
    card(s, x, 2.8, 3.45, 3.6, MIST)
    text(s, x + 0.15, 2.87, 3.2, 0.4, h, size=15, bold=True)
    bullets(s, x + 0.15, 3.3, 3.18, 3.05, items, size=12.5)
text(
    s,
    0.45,
    6.47,
    12.4,
    0.62,
    "Scope today: 11 rules from FDA 21 CFR 801, FDA MRI guidance and EU MDR 2017/745, signed off by the project "
    "author, not by an independent regulatory expert; 4 more are drafted and wait for that sign-off. Symbols are our "
    "own drawings, not licensed ISO 15223-1 artwork.",
    size=11.5,
    color=GREY,
    italic=True,
)
footer(s, 7, "[BUILT] [MEASURED]")
notes(
    s,
    "Regulation watch: FR-77, ADR-046, artifacts/evaluation/20261208-timer-online-check-P4/. 21 CFR 801.18 and the "
    "FDA guidance have no online check. The EU difference (a corrected cross-reference) was already in the version "
    "saved on 6 Dec; the check of 8 Dec did not discover it. AI rule proposals: pre-registered run "
    f"{AI_PRE_RUN} ({AI_PRE['counts']['all']['correct']}/{AI_PRE['counts']['all']['n']} correct), post-hoc prompt "
    f"{AI_POST_RUN} ({AI_POST['counts']['all']['correct']}/{AI_POST['counts']['all']['n']}); the quoted 23.2(c) answer "
    "is from the second run; end to end in artifacts/ai_runs/bl01-demo-20261122-192133/. The 10 cases were written "
    "by the system's author. Speed: performance_review.md §1, probe runs of 21-22 Nov on a Windows 11 laptop (p95; "
    "1,000 labels: one run). PostgreSQL: last full run 6 Dec, 674 passed. Tests: full run of 9 Dec on SQLite, "
    f"{TESTS:,} passed. Change Forecast (FR-80, ADR-050): screen of 9 Dec on a test copy of the clean demo start "
    "after the MRI change; 'all 4 new EU rules' = reviewed EU rules not in effect yet; the row 'Today' counts what "
    "the labels in effect already miss (the MRI labels signed but not yet released, and the EU shelf boxes' lot "
    "number). AI calls: the project uses its own Gemini key; no cost per change was measured.",
)

# ---------------------------------------------------------------- 8 accuracy and savings

s = new()
title(s, "Measured: Fewer Misses on the Same Inputs", "Accuracy & validation · error reduction · time · cost")


def _miss(d: dict[str, Any]) -> int:
    return int(d["n"]) - int(d["x"])


bars(
    s,
    0.35,
    1.0,
    6.5,
    3.15,
    [
        f"Affected labels (n={T2['variant_recall_F']['n']})",
        f"Elements to update (n={T2['existing_element_recall_F']['n']})",
        f"New elements (n={T2['primary_newly_unmet_recall_F']['n']}, 1 event)",
        f"Label defects (n={T1['F_label_blocking_recall']['n']})",
    ],
    [
        (
            "VariantSafe",
            [
                share(T2["variant_recall_F"]),
                share(T2["existing_element_recall_F"]),
                share(T2["primary_newly_unmet_recall_F"]),
                share(T1["F_label_blocking_recall"]),
            ],
        ),
        (
            "Today's method (automated stand-in)",
            [
                share(T2["variant_recall_B2"]),
                share(T2["existing_element_recall_B2"]),
                share(T2["primary_newly_unmet_recall_B2"]),
                share(T1["B1_flag_recall"]),
            ],
        ),
    ],
    "Share found: 20 change events, 246 label files",
)
_b1_clean = T1["B1_flags_on_clean"]
table(
    s,
    7.0,
    1.1,
    [3.15, 1.4, 1.3],
    0.46,
    [
        ("Errors that got through", "Today's method", "VariantSafe"),
        (
            "Affected labels missed",
            str(_miss(T2["variant_recall_B2"])),
            str(_miss(T2["variant_recall_F"])),
        ),
        (
            "New elements missed (one event)",
            str(_miss(T2["primary_newly_unmet_recall_B2"])),
            str(_miss(T2["primary_newly_unmet_recall_F"])),
        ),
        (
            "Label defects passed",
            str(_miss(T1["B1_flag_recall"])),
            str(_miss(T1["F_label_blocking_recall"])),
        ),
        (
            "Correct labels flagged by mistake",
            str(_b1_clean["x"]),
            str(T1["F_false_alarm_rate"]["x"]),
        ),
    ],
    size=13,
    bold_cols=(0, 2),
)
text(
    s,
    7.0,
    3.5,
    5.85,
    0.6,
    "Today's method = a where-used search and an artwork comparison, both automated. These are not measured "
    "human error rates.",
    size=12,
    color=GREY,
    italic=True,
)
man, asst, rate, corr, upkeep = 360, 120, 2000, 30, 16  # base scenario, every input ASSUMED
net = (man - asst) / 60 * rate - corr / 60 * rate
by_method: dict[str, list[str]] = {}
assert TIMING and all(x["labels_correct"] == x["labels_expected"] for x in TIMING)
for x in TIMING:
    by_method.setdefault(x["method"], []).append(f"{x['minutes']:g}")
panels = [
    (
        "The one miss, shown",
        RED,
        "A removed lot number was not blocked, because the same code is also printed beside the barcode. We "
        f"fixed it afterwards ({xn(SP['T1']['F_label_blocking_recall'])} in a later rerun). The measured result "
        f"stays {xn(T1['F_label_blocking_recall'])}.",
    ),
    (
        "Time: no saving shown yet",
        INK2,
        f"Two people, 8-label tasks: {' and '.join(by_method['manual'])} min by hand, "
        f"{' and '.join(by_method['labeltwin'])} min with VariantSafe, all answers correct. The task was too small "
        "to show a difference; a pilot must time real changes.",
    ),
    (
        "Cost: an assumption, not a result",
        AMBER,
        f"If a change takes {man // 60} h by hand and {asst // 60} h with VariantSafe at ₹{rate:,} an hour, plus "
        f"{corr} min of corrections, one change saves ₹{net:,.0f}. With {upkeep} h of rule upkeep a month it pays "
        f"off from {upkeep * rate / net:.1f} changes a month.",
    ),
]
for i, (h, col, body) in enumerate(panels):
    px = 0.45 + i * 4.18
    card(s, px, 4.25, 4.04, 2.0, WHITE, col)
    text(s, px + 0.15, 4.3, 3.8, 0.38, h, size=15, bold=True, color=INK if col == AMBER else col)
    text(s, px + 0.15, 4.7, 3.78, 1.5, body, size=13)
text(
    s,
    0.45,
    6.33,
    12.4,
    0.75,
    [
        [
            ("How we tested: ", {"bold": True}),
            (
                "test plan and answer key fixed before scoring; a rerun gave identical files. 95% intervals "
                f"(the same label is tested many times): defects {cci(T1_CLUSTER)}, affected labels "
                f"{cci(CX['T2']['variants_impacted_recall_F'])}. ",
                {},
            ),
            ("Limits: ", {"bold": True}),
            (
                "one made-up product family; one author wrote the answer key, the fault maker and the checker. "
                "The test prepared by outsiders is not finished.",
                {},
            ),
        ]
    ],
    size=12,
    color=GREY,
)
footer(s, 8, "[MEASURED] [ASSUMED: cost]")
notes(
    s,
    f"All accuracy numbers are read from artifacts/evaluation/{RUN}/ci_summary.json (benchmark.md §10; "
    f"pre-registration {PRE['sha256'][:19]}…). Where-used scores 0 on new elements by construction; affected labels "
    "and existing elements are the fairer comparison. Post-hoc third baseline (rules re-run, B3, "
    f"{EXTRAS}): variants {xn(B3['variant_recall_B3'])}, existing elements {xn(B3['existing_element_recall_B3'])}. "
    "On current code, precision against the original key is 262/310, because the engine now also flags printed "
    "changes the key did not count (benchmark.md §14). Second family WR-83: a device-name change was found on 0 of "
    "8 labels at first and on 8 of 8 after a fix (separate, unfrozen exercise). Clustered intervals are post-hoc. "
    "Timing: artifacts/timing_study/20261201-103831 (two CSE students, facilitator = project author). Cost: base "
    "scenario, every input assumed; the low and high scenarios give ₹900 and ₹30,000 per change.",
)

# ---------------------------------------------------------------- 9 failure + trace

s = new()
title(s, "Every Label Element Can Explain Itself", "Traceability & auditability")
card(s, 0.45, 1.1, 3.6, 5.5, MIST)
image_or_gap(s, "shot_trace.jpg", 0.55, 1.18, 3.4, 5.34, "Review & Evidence: Why am I here?")
text(s, 4.3, 1.08, 8.6, 0.4, "Click any part of the label and ask “Why am I here?”", size=16, bold=True)
chain = [
    ("Element", "MR_CONDITIONS_STATEMENT · “MR Conditional. See the MRI Safety Information…”"),
    ("Obligation", "phrase MR_CONDITIONAL_STATEMENT (EN), blocking: no release without it"),
    ("Rule", f"{TRACE['rules'][0]['rule']} · FDA MR guidance 2023 (non-binding: demo policy)"),
    ("Source", "saved official text, hash-pinned; AI source check, signed off by the project author"),
    ("Fact", "mri_safety = “MR Conditional” (synthetic product record)"),
    ("Approvals", "RA and QA signed the same file: both cards show its SHA-256 fingerprint"),
    ("ECO", "the change order is linked to every affected variant and to the audit trail"),
]
for i, (h, b) in enumerate(chain):
    y = 1.56 + i * 0.5
    card(s, 4.3, y, 8.6, 0.43, INK if i == 0 else MIST)
    text(s, 4.42, y, 1.3, 0.43, h, size=13, bold=True, color=AMBER if i == 0 else INK, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 5.75, y, 7.1, 0.43, b, size=11.5, color=WHITE if i == 0 else INK, anchor=MSO_ANCHOR.MIDDLE)
for i, (h, body, col) in enumerate(
    [
        (
            "Bad input, safe stop. ",
            "A judge corrupts the GTIN check digit in a sandbox copy. The barcode read back from the image is "
            "invalid (UDI_INVALID), so the gate refuses release. Sandbox copies can never be signed or released.",
            INK,
        ),
        (
            "Audit ledger: ",
            "every change, AI step, alert and line scan is hash-chained in the same transaction; “Verify chain” "
            "finds an edited event. Tamper-evident only: a database admin could rebuild it.",
            GREY,
        ),
    ]
):
    text(s, 4.3 + i * 4.4, 5.18, 4.2, 1.4, [[(h, {"bold": True}), (body, {})]], size=12, color=col)
footer(s, 9, "[BUILT] [SYNTHETIC]")
notes(
    s,
    "Screen: Review & Evidence on 9 Dec, test copy of the clean demo start, the released US shelf box "
    "CVC-7020-20-3L (rev-624e7fb934) of the MRI change, element 'MR conditions statement' chosen. Table: trace "
    f"of revision rev-59dd0f48bf, element MR_CONDITIONS_STATEMENT, missing links {TRACE['missing_links']} "
    "(assets/trace_MR_CONDITIONS_STATEMENT.json), change order "
    f"{TRACE['eco']['eco_id']}; the screen shows the MRI change's own order. The fingerprint is a picture of the file's SHA-256, for the eye; "
    "the check is the hash itself. Signatures are Part 11-style demonstration controls on simulated accounts, not "
    "validated electronic signatures. Judge mode refusal: CORRUPT_GTIN on sandbox rev-sbx-9e401cee83, a copy of "
    "rev-2d78a314c6 (6 Dec).",
)

# ---------------------------------------------------------------- 10 ten approaches + roadmap

s = new()
title(s, "Ten Approaches, and the Road to a Pilot", "End-to-end coverage · implementation roadmap")
approaches = [
    ("#", "Case study approach", "What works today", "Status"),
    ("1", "GenAI label authoring", "AI writes and repairs missing wording; an RA approves it", "BUILT · AI"),
    ("2", "AI compliance checker", "Drop a label PDF or photo: each required part found, missing or different", "BUILT · rules"),
    (
        "3",
        "Change impact engine",
        f"Names every affected label and why ({xn(T2['variant_recall_F'])} in our test)",
        "BUILT · rules",
    ),
    ("4", "Computer vision artwork check", "Old and new label, PDF or photo: a slider marks every change", "BUILT · image"),
    ("5", "Regulatory intelligence bot", "Daily check of US and EU law sites; alerts name the labels", "BUILT · timer"),
    ("6", "Translation validation", "EN/DE/FR checks; AI reads a translation back into English", "BUILT · AI"),
    ("7", "Voice / prompt to label", "Speak or type a change; drafts are made and wait for review", "BUILT · AI"),
    ("8", "Predictive label quality", "Change Forecast: which labels fail if a rule or fact changes; no learned model", "BUILT · rules"),
    ("9", "AR label verification", "Live Scanner: boxes on a printed label in the camera view; simulated photos so far", "BUILT · camera"),
    ("10", "Agentic AI ecosystem", "Five agents in a fixed order that stop for people", "BUILT · AI"),
]
tb = table(s, 0.45, 1.1, [0.4, 2.15, 4.0, 1.25], 0.485, approaches, size=11.5, bold_cols=(0, 1, 3))
for i, row10 in enumerate(approaches[1:], 1):
    cell = tb.cell(i, 3)
    built = row10[3].startswith("BUILT")
    cell.fill.fore_color.rgb = GREEN if built else AMBER
    cell.text_frame.paragraphs[0].runs[0].font.color.rgb = WHITE if built else INK
card(s, 8.45, 1.1, 4.4, 0.42, INK)
text(
    s,
    8.55,
    1.1,
    4.2,
    0.42,
    "Implementation roadmap (our plan)",
    size=15,
    bold=True,
    color=AMBER,
    anchor=MSO_ANCHOR.MIDDLE,
)
roadmap = [
    (
        "Months 1–2 · Prove the rules",
        "A regulatory expert reviews every rule; outsiders test a second product family; licensed ISO symbols",
        "Go on if the expert signs the rules",
    ),
    (
        "Months 3–5 · Shadow pilot",
        "One real product family with a read-only PLM/ERP link, beside today's process; every change is timed",
        "Go on if no label is missed",
    ),
    (
        "Months 6–9 · Ready for regulated use",
        "Validated e-signatures, company sign-in, hosting, software validation file, real line cameras",
        "Go on if QA accepts the validation",
    ),
    (
        "Months 10–12 · Scale",
        "More families, languages and markets (Japan, China, Middle East); phone or AR check on the line",
        "Measure cycle time, missed labels, cost",
    ),
]
for i, (h, body, gate) in enumerate(roadmap):
    y = 1.62 + i * 1.21
    card(s, 8.45, y, 4.4, 1.14, MIST)
    text(s, 8.55, y + 0.01, 4.25, 0.3, h, size=13.5, bold=True, color=INK2)
    text(s, 8.55, y + 0.29, 4.25, 0.56, body, size=11.5)
    text(s, 8.55, y + 0.83, 4.25, 0.28, gate, size=11.5, bold=True)
text(
    s,
    0.45,
    6.55,
    12.4,
    0.55,
    [
        [
            ("Our rule for AI: ", {"bold": True, "color": INK2}),
            ("it may read, write and design. Fixed checks test it. People decide.  ", {"bold": True}),
            ("Still simulated: ", {"bold": True, "color": GREY, "size": 12}),
            (
                "product data, PLM/ERP links, users, signatures, line scan.",
                {"color": GREY, "size": 12},
            ),
        ]
    ],
    size=15,
)
footer(s, 10, "[BUILT] [SIMULATED] [PLAN]")
notes(
    s,
    "Sources: 1 FR-64, ADR-034, ADR-047; 2 FR-45, ADR-029, pictures and photos FR-79, ADR-049; 3 held-out run "
    + RUN
    + "; 4 FR-46, ADR-030, FR-79; 5 FR-77, ADR-046 (while the app runs; US eCFR and EU MDR only); 6 FR-47, FR-65; 7 "
    "FR-66, FR-69, ADR-041, ADR-042, browser speech recognition; 8 Change Forecast FR-80, ADR-050 (what would "
    "happen, not how likely), release-risk order FR-49, weights not calibrated (H-9); 9 Live Scanner FR-78, "
    "ADR-048: fixed rules, no AI, nothing stored, not line clearance; tested with simulated photos and a simulated "
    "camera, not yet with a real camera and print; no AR glasses; the line scan of a pack picture stays SIMULATED "
    "(ADR-025); "
    "10 FR-76, ADR-045: a controlled workflow with AI steps, not agents that plan by themselves. Roadmap: months, "
    "gates and scope are the team's plan; nobody outside the team has agreed to them. Open human reviews are in "
    "docs/humanisation-backlog.md: ISO/ASTM symbol reference numbers, no independent RA review, no qualified "
    "translation review. Known rule gaps: prescription exclusions and serial-only devices (requirement.md M-13); the rules "
    "for MDR 23.2 d, i and q and the US date format are drafted but not signed off (H-13).",
)

prs.core_properties.title = "VariantSafe medical device labeling"
prs.core_properties.subject = "TELIPORT Season 4, Case Study 4, Round 2"
prs.core_properties.author = "Team Zenith"
assert len(prs.slides) == 10, "the portal asks for 10 slides"
prs.save(OUT)
assert OUT.stat().st_size < 5_000_000, "the portal limit is 5 MB"
print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KB, {len(prs.slides)} slides)")
