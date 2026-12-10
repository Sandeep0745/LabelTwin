# ruff: noqa: E501  (slide text)
"""Build the optimized submission deck: docs/deck/VariantSafe_Final_Optimized.pptx (10 slides, TELIPORT S4 template).

Presentation only: it reads repository evidence and changes no prototype code or result file. Besides
scripts/verify_claims.py (run first), this builder checks the numbers it adds itself (see EXTRA CHECKS).

VariantSafe is the product; LabelTwin is the name of its repository and Python packages. Every number on the
slides is published in docs/EVIDENCE.md and checked against its result file by scripts/verify_claims.py, which
this builder runs first: if any number differs, no deck is written. The previous version is kept in
docs/deck/archive-20261210/.

Usage: uv run python docs/deck/build_deck_final.py
"""

import io
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(__file__).resolve().parent
ASSETS = DECK / "assets"
OUT = DECK / "VariantSafe_Final_Optimized.pptx"
TESTS = "1,145"  # full suite at the commit of this deck (see docs/deck/DECK_REPORT.md)
REPO = "https://github.com/Sandeep0745/VariantSafe"
EVIDENCE = REPO + "/blob/main/docs/EVIDENCE.md"


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


NAVY, TEAL, BLUE, GREEN, AMBER, RED, GREY, MIST, WHITE, LINE, SOFT = (
    rgb("102B46"), rgb("007C83"), rgb("2A63A8"), rgb("27865A"), rgb("B7790F"), rgb("C0332B"),
    rgb("56626E"), rgb("EEF4F8"), rgb("FFFFFF"), rgb("C9D6E2"), rgb("F5F8FC"),
)  # fmt: skip
TINT = {
    TEAL: rgb("E3F3F3"),
    BLUE: rgb("E6EEF8"),
    GREEN: rgb("E5F2EA"),
    AMBER: rgb("FBF1DE"),
    RED: rgb("FBE9E7"),
    NAVY: rgb("E7ECF2"),
    GREY: rgb("EEF1F3"),
}
FONT = "Calibri"

if (
    subprocess.call(
        [sys.executable, str(ROOT / "scripts" / "verify_claims.py")], stdout=subprocess.DEVNULL
    )
    != 0
):  # noqa: S603
    raise SystemExit(
        "a published number differs from its result file: run scripts/verify_claims.py; deck not built"
    )

prs = Presentation(str(DECK / "teliport-s4-template.pptx"))
cover, sample = prs.slides[0], prs.slides[1]
LOGOS = [
    (
        s.image.blob,
        (s.left, s.top, s.width, s.height),
        (s.crop_left, s.crop_top, s.crop_right, s.crop_bottom),
    )
    for s in sample.shapes
    if s.shape_type == MSO_SHAPE_TYPE.PICTURE
]
TITLE_ONLY = next(x for x in prs.slide_layouts if x.name == "Title Only")
sld = prs.slides._sldIdLst
second = list(sld)[1]
prs.part.drop_rel(
    second.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
)
sld.remove(second)


# ---------------------------------------------------------------- helpers


def box(slide: Any, x: float, y: float, w: float, h: float, fill: RGBColor | None = None, line: RGBColor | None = None,
        shape: Any = MSO_SHAPE.ROUNDED_RECTANGLE, dash: bool = False, radius: float = 0.07, width: float = 1.0) -> Any:  # fmt: skip
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / max(0.01, min(w, h)))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(width)
        if dash:
            s.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    s.shadow.inherit = False
    return s


def write(shape: Any, lines: list[Any], size: float, color: RGBColor = NAVY, bold: bool = False,
          align: Any = PP_ALIGN.LEFT, anchor: Any = MSO_ANCHOR.TOP, margin: float = 0.04, space: float = 0) -> Any:  # fmt: skip
    """`lines`: each item a string, or a list of (text, {size, color, bold, italic, link}) runs."""
    tf = shape.text_frame
    tf.word_wrap = True
    tf.auto_size = None
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(margin)
    tf.margin_top = tf.margin_bottom = Inches(0.01)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space)
        for text, o in [(line, {})] if isinstance(line, str) else line:
            r = p.add_run()
            r.text = text
            f = r.font
            f.name = FONT
            f.size = Pt(o.get("size", size))
            f.bold = o.get("bold", bold)
            f.italic = o.get("italic", False)
            f.color.rgb = o.get("color", color)
            if o.get("link"):
                r.hyperlink.address = o["link"]
    return shape


def text(
    slide: Any, x: float, y: float, w: float, h: float, lines: Any, size: float = 13, **kw: Any
) -> Any:
    s = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    return write(s, [lines] if isinstance(lines, str) else lines, size, **kw)


def card(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    head: str,
    color: RGBColor = TEAL,
    size: float = 14,
    tint: bool = False,
) -> None:
    """A titled content card: soft fill, thin border, heading in the accent colour."""
    box(slide, x, y, w, h, TINT[color] if tint else SOFT, LINE, radius=0.1)
    text(slide, x + 0.14, y + 0.08, w - 0.28, 0.3, head, size, bold=True, color=color)


def pill(
    slide: Any,
    x: float,
    y: float,
    w: float,
    label: str,
    fill: RGBColor,
    size: float = 9,
    h: float = 0.23,
    fg: RGBColor = WHITE,
) -> None:
    write(
        box(slide, x, y, w, h, fill, radius=h / 2),
        [label],
        size,
        fg,
        True,
        PP_ALIGN.CENTER,
        MSO_ANCHOR.MIDDLE,
        margin=0.02,
    )


def dot(
    slide: Any,
    x: float,
    y: float,
    d: float,
    fill: RGBColor,
    label: str = "",
    size: float = 11,
    ring: RGBColor | None = None,
) -> None:
    s = box(slide, x, y, d, d, fill, ring, MSO_SHAPE.OVAL, width=2.25)
    if label:
        write(s, [label], size, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)


def arrow(
    slide: Any,
    x: float,
    y: float,
    w: float = 0.22,
    h: float = 0.24,
    color: RGBColor = NAVY,
    down: bool = False,
) -> None:
    box(slide, x, y, w, h, color, shape=MSO_SHAPE.DOWN_ARROW if down else MSO_SHAPE.RIGHT_ARROW)


def table(slide: Any, x: float, y: float, widths: list[float], rows: list[list[Any]], size: float = 11, row_h: float = 0.3,
          colors: dict[tuple[int, int], RGBColor] | None = None, head: RGBColor = NAVY) -> None:  # fmt: skip
    g = slide.shapes.add_table(
        len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows))
    )
    tbl = g.table
    tbl._tbl.tblPr.set("bandRow", "0")
    tbl._tbl.tblPr.set("firstRow", "0")
    for i, w in enumerate(widths):
        tbl.columns[i].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h)
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = head if r == 0 else (WHITE if r % 2 else MIST)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.0)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            run = tf.paragraphs[0].add_run()
            run.text = str(value)
            f = run.font
            f.name = FONT
            f.size = Pt(size)
            f.bold = r == 0 or c == 0
            f.color.rgb = WHITE if r == 0 else (colors or {}).get((r, c), NAVY)


def picture(
    slide: Any,
    name: str,
    x: float,
    y: float,
    w: float,
    h: float,
    border: bool = True,
    jpeg: bool = False,
) -> tuple[float, float, float, float]:
    """The asset fitted in the box (aspect kept). Returns the drawn box (x, y, w, h) in inches."""
    im = Image.open(ASSETS / name).convert("RGB")
    k = min(w / im.width, h / im.height)
    pw, ph = im.width * k, im.height * k
    scale = min(1.0, (pw * 220) / im.width)  # never store more than ~220 dpi
    if scale < 1.0:
        im = im.resize(
            (max(1, int(im.width * scale)), max(1, int(im.height * scale))),
            Image.Resampling.LANCZOS,
        )
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88) if jpeg else im.save(buf, "PNG", optimize=True)
    buf.seek(0)
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    p = slide.shapes.add_picture(buf, Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        p.line.color.rgb = LINE
        p.line.width = Pt(0.75)
    return px, py, pw, ph


def link(
    slide: Any,
    x: float,
    y: float,
    w: float,
    h: float,
    label: str,
    url: str,
    size: float = 11,
    color: RGBColor = BLUE,
    bold: bool = True,
) -> None:
    text(slide, x, y, w, h, [[(label, {"link": url, "color": color, "bold": bold})]], size)


def bar_chart(slide: Any, x: float, y: float, w: float, h: float, cats: list[str], series: list[tuple[str, list[float], RGBColor, list[str]]],
              legend: bool = True, size: float = 11, gap: int = 45, overlap: int = -10, vmax: float = 1.18) -> None:  # fmt: skip
    data = CategoryChartData()
    data.categories = cats
    for name, values, _, _ in series:
        data.add_series(name, values)
    ch = slide.shapes.add_chart(
        XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), data
    ).chart
    ch.has_title = False
    ch.has_legend = legend
    if legend:
        ch.legend.position = XL_LEGEND_POSITION.BOTTOM
        ch.legend.include_in_layout = False
        ch.legend.font.size = Pt(size)
    ch.font.size, ch.font.name = Pt(size), FONT
    ch.category_axis.reverse_order = True
    ch.category_axis.format.line.color.rgb = LINE
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, vmax
    pl = ch.plots[0]
    pl.gap_width, pl.overlap = gap, overlap
    for s, (_, _, color, labels) in zip(pl.series, series, strict=True):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = color
        for i, label in enumerate(labels):
            dl = s.points[i].data_label
            dl.has_text_frame = True
            dl.text_frame.text = label
            dl.position = XL_LABEL_POSITION.OUTSIDE_END
            for p in dl.text_frame.paragraphs:
                for r in p.runs:
                    r.font.size, r.font.bold, r.font.name = Pt(size), True, FONT
                    r.font.color.rgb = color


STAGES = ["1 PROBLEM", "2 SOLUTION", "3 ARCHITECTURE", "4 VALIDATION", "5 IMPACT AND ROADMAP"]


def new(
    stage: int, heading: str, sub: str, source: str, tags: list[tuple[str, RGBColor]], number: int
) -> Any:
    s = prs.slides.add_slide(TITLE_ONLY)
    for blob, pos, crop in LOGOS:
        p = s.shapes.add_picture(io.BytesIO(blob), *pos)
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
    for i, name in enumerate(STAGES):
        on = i == stage
        shape = box(s, 2.75 + i * 1.89, 0.16, 1.93, 0.4, NAVY if on else MIST, None if on else LINE,
                    MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON)  # fmt: skip
        write(
            shape,
            [name],
            9.5,
            WHITE if on else GREY,
            True,
            PP_ALIGN.CENTER,
            MSO_ANCHOR.MIDDLE,
            margin=0,
        )
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.35), Inches(0.78), Inches(12.65), Inches(0.52)
    t.text = heading
    tf = t.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    for r in p.runs:
        r.font.name, r.font.size, r.font.bold = FONT, Pt(29), True
        r.font.color.rgb = NAVY
    text(s, 0.35, 1.3, 12.6, 0.3, sub, 14, color=TEAL)
    text(s, 0.35, 7.12, 8.6, 0.24, source, 8.5, color=GREY)
    x = 12.45
    for label, color in reversed(tags):
        w = 0.3 + 0.07 * len(label)
        x -= w + 0.08
        pill(s, x + 0.08, 7.11, w, label, color, 8.5, 0.23)
    pill(s, 12.62, 7.11, 0.36, str(number), NAVY, 9.5, 0.23)
    return s


# ================================================================ EXTRA CHECKS (numbers this deck adds)


def load(rel: str) -> Any:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


E2E = load("artifacts/e2e/20261210-000359/record.json")
CW = load("artifacts/e2e/20261210-004931-conflict-watch/record.json")
LAY = load("artifacts/evaluation/20261210-001315-everyday-layouts-LIVE/result.json")
READERS = load("docs/independent-test/results/20261209-081912/results.json")
SENTENCE = "All catheters are sterilised by irradiation from now on"
C2 = next(r for r in LAY["rows"] if r["id"] == "C2")
TIMING = {
    (m.group(1), m.group(2)): float(m.group(3))
    for m in re.finditer(r"^\| (R\d) \| \d \| [CD] \| (By hand|With LabelTwin) \| [\d:-]+ \| ([\d.]+) \|",
                         (ROOT / "docs/timing-study-v2/RESULTS-REPORT.md").read_text(encoding="utf-8"), re.M)
}  # fmt: skip
TESTERS = {"R1": (40.0, 13.0), "R2": (54.0, 18.0), "R3": (37.0, 14.0), "R4": (34.0, 15.0)}
CHECKS = {
    "recorded sentence": (E2E["sentence"], SENTENCE),
    "released variant": (E2E["variant"], "CVC-7020-20-3L:unit:EU-de"),
    "IFU documents": (
        [x["document"] for x in E2E["impact"]["ifu_impact"]],
        ["EU-de", "EU-en", "EU-fr", "US-en"],
    ),
    "UDI-DI packs": (E2E["impact"]["udi_di"], {"status": "REVIEW_REQUIRED", "packs": 8}),
    "wording gate": (E2E["wording_gate"]["first_commit"], "WORDING_MISSING"),
    "refusals": (
        E2E["refused"],
        {
            "stale_artifact_hash": [409, "STALE_ARTIFACT"],
            "ra_account_signs_qa_step": [409, "WRONG_STAGE"],
        },
    ),
    "revision audit events": (len(E2E["release"]["audit_events"]), 10),
    "whole audit chain": (
        (E2E["release"]["audit_chain"]["ok"], E2E["release"]["audit_chain"]["events_checked"]),
        (True, 52),
    ),
    "C2 refusal": (
        "needs 186.1 pt of 183.9 pt at 6.0 pt"
        in C2["tries"][0]["options"][0]["problems"][0]["detail"],
        True,
    ),
    "C2 repaired": (
        (C2["followed_ai_first_try"], C2["followed_ai"], len(C2["tries"])),
        (False, True, 2),
    ),
    "AI answers new vs replayed": (
        dict(Counter(t["kind"] for r in LAY["rows"] for t in r["tries"])),
        {"RECORDED": 16, "LIVE": 4},
    ),
    "missed wishes": ([r["id"] for r in LAY["rows"] if not r["followed_ai"]], ["C1", "C3", "C9"]),
    "reader-set false alarms": (
        (READERS["app_counts"]["false_alarms"], READERS["app_counts"]["correct_labels"]),
        (0, 4),
    ),
    "tester minutes": (
        {r: (TIMING[(r, "By hand")], TIMING[(r, "With LabelTwin")]) for r in TESTERS},
        TESTERS,
    ),
    "conflict labels": (CW["conflict"]["labels_affected"], 8),
}
_bad = {k: v for k, (v, want) in CHECKS.items() if v != want}
if _bad:
    raise SystemExit(f"deck number differs from its file: {_bad}; deck not built")


# ================================================================ 1  cover

for shape in list(cover.shapes):
    if shape.name in ("Title 1", "Subtitle 2") or shape.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
        shape._element.getparent().remove(shape._element)
text(
    cover,
    1.5,
    1.98,
    10.33,
    0.3,
    "Case Study No. 4 (HLS) · End-to-End Medical Device Labeling Automation Management",
    15,
    bold=True,
    align=PP_ALIGN.CENTER,
)
box(cover, 0.35, 2.38, 12.63, 4.34, WHITE, TEAL, radius=0.12)
text(
    cover,
    0.6,
    2.42,
    4.6,
    0.75,
    [[("Variant", {"color": NAVY}), ("Safe", {"color": TEAL})]],
    46,
    bold=True,
)
text(
    cover,
    0.6,
    3.16,
    4.7,
    0.3,
    "AI-powered medical device labeling digital twin",
    14.5,
    color=TEAL,
    bold=True,
)
text(cover, 0.6, 3.5, 4.6, 1.08, ["One product change.", "Every affected label identified.", "Every required element computed.", "Every release governed."], 14, bold=True)  # fmt: skip
text(
    cover,
    0.6,
    4.6,
    4.6,
    0.5,
    "AI proposes · fixed rules verify · RA and QA sign the same file. Powered by LabelTwin.",
    11,
    color=GREY,
)
text(cover, 0.6, 5.16, 3.5, 0.27, [[("Team Zenith", {"bold": True}), (" · IIIT Kottayam", {})]], 13)
text(
    cover,
    0.6,
    5.44,
    3.6,
    0.25,
    [
        [
            ("Sandeep Singh", {"bold": True}),
            (" (Lead) · ", {}),
            ("github.com/Sandeep0745", {"color": BLUE, "link": "https://github.com/Sandeep0745"}),
        ]
    ],
    10.5,
)
text(
    cover,
    0.6,
    5.68,
    3.6,
    0.25,
    [
        [
            ("Pranjal Tyagi", {"bold": True}),
            (" · ", {}),
            (
                "github.com/Pranjaltyagi76",
                {"color": BLUE, "link": "https://github.com/Pranjaltyagi76"},
            ),
        ]
    ],
    10.5,
)
box(cover, 0.6, 6.02, 3.55, 0.58, MIST, LINE, radius=0.08)
text(cover, 0.68, 6.05, 3.45, 0.52, [[("github.com/Sandeep0745/VariantSafe", {"link": REPO, "bold": True, "color": NAVY, "size": 11.5})],
                                   [("Evidence index: docs/EVIDENCE.md", {"link": EVIDENCE, "color": BLUE, "size": 10.5})]], 11)  # fmt: skip
picture(cover, "qr_repo.png", 4.22, 5.2, 0.98, 1.4, border=False)
text(cover, 4.2, 6.42, 1.0, 0.2, "repository", 8, color=GREY, align=PP_ALIGN.CENTER)
METRICS = [("100%", "affected labels found", "262/262 · frozen 20-change benchmark, team key", BLUE), ("99.5%", "seeded defects blocked", "191/192 · 0 of 54 false blocks, team faults", BLUE),
           ("62.3%", "less task time", "38.5 → 14.5 min median · 4 outside testers", GREEN), ("8,000", "label variants scale-tested", "1,000 cloned SKUs · impact ≤ 13.3 s", TEAL)]  # fmt: skip
for i, (big, label, small, color) in enumerate(METRICS):
    x = 5.45 + i * 1.88
    box(cover, x, 2.52, 1.8, 1.5, TINT[color], None, radius=0.1)
    text(cover, x + 0.1, 2.54, 1.65, 0.58, big, 32, bold=True, color=color)
    text(cover, x + 0.1, 3.13, 1.65, 0.45, label, 12, bold=True)
    text(cover, x + 0.1, 3.56, 1.65, 0.42, small, 9.5, color=GREY)
box(cover, 5.45, 4.15, 7.38, 2.45, SOFT, LINE, radius=0.1)
text(
    cover,
    5.6,
    4.2,
    7.1,
    0.28,
    [
        [
            ("One sentence: ", {"bold": True}),
            (f"“{SENTENCE}”", {"italic": True}),
            ("  (recorded run)", {"color": GREY, "size": 9.5}),
        ]
    ],
    11.5,
)
COLS = [
    "US\npouch",
    "US\nbox",
    "EN\npouch",
    "EN\nbox",
    "DE\npouch",
    "DE\nbox",
    "FR\npouch",
    "FR\nbox",
]
for c, name in enumerate(COLS):
    text(cover, 7.05 + c * 0.55, 4.5, 0.55, 0.38, name, 8.5, color=GREY, align=PP_ALIGN.CENTER)
for r, sku in enumerate(
    ["15 cm · 1-lumen", "15 cm · 3-lumen", "20 cm · 1-lumen", "20 cm · 3-lumen"]
):
    text(cover, 5.6, 4.95 + r * 0.34, 1.45, 0.28, sku, 9.5)
    for c in range(8):
        box(
            cover,
            7.12 + c * 0.55,
            4.95 + r * 0.34,
            0.42,
            0.27,
            TEAL if c >= 2 else rgb("D5DDE5"),
            None,
            radius=0.04,
        )
text(
    cover,
    11.55,
    4.92,
    1.3,
    1.6,
    [
        [("24 of 32", {"bold": True, "size": 17, "color": TEAL})],
        "EU labels: 4 SKUs × 3 languages × 2 packs",
        [
            (
                "US: no encoded US rule uses the method; RA reviews US IFU and UDI-DI",
                {"color": GREY, "size": 8.5},
            )
        ],
    ],
    10,
)

# ================================================================ 2  problem

s = new(0, "One product change puts dozens of labels at risk",
        "Where the 18-stage lifecycle fails · the 10 pain points, grouped by cause · where automation removes the risk",
        "Sources: Case Study 4 brief; openFDA recall database, data of 3 Dec 2026, re-run 6 Dec (docs/reviews/2026-12-06-openfda-recheck.md). RPN = severity × occurrence × detection: team estimates; targets are design goals, not measurements.",
        [("PUBLIC DATA", NAVY), ("TEAM ESTIMATE", AMBER)], 2)  # fmt: skip
card(s, 0.3, 1.7, 4.55, 2.6, "The 18-stage labeling lifecycle")
STEPS = ["Product info", "Product study", "Markets", "Reg. assess", "Gap assess", "Find gaps", "Close gaps", "Content", "Redline",
         "Review", "RA / QA", "Revision", "Change order", "Doc control", "Final QC", "Release", "Line print", "Production"]  # fmt: skip
KIND = {4: BLUE, 8: BLUE, 10: BLUE, 11: GREEN, 15: GREEN, 17: GREY, 18: AMBER}
RISK = {4, 5, 6, 7, 9, 15}
for i, name in enumerate(STEPS):
    n, row, col = i + 1, i // 6, i % 6
    x, y = 0.45 + col * 0.72, 2.1 + row * 0.62
    dot(s, x + 0.16, y, 0.38, KIND.get(n, TEAL), str(n), 11, RED if n in RISK else None)
    text(s, x - 0.05, y + 0.38, 0.8, 0.2, name, 8.5, align=PP_ALIGN.CENTER)
for i, (color, label) in enumerate(
    [
        (TEAL, "11 automated"),
        (BLUE, "3 AI-assisted"),
        (GREEN, "2 human sign-off"),
        (GREY, "1 simulated"),
        (AMBER, "1 roadmap"),
    ]
):
    dot(s, 0.45 + (i % 3) * 1.45, 3.97 + (i // 3) * 0.17, 0.12, color)
    text(s, 0.6 + (i % 3) * 1.45, 3.9 + (i // 3) * 0.17, 1.3, 0.2, label, 9)
text(s, 3.38, 4.05, 1.45, 0.2, "red ring = high miss risk", 9, color=RED)
card(s, 5.0, 1.7, 5.15, 2.6, "Example: EO → radiation sterilisation", RED)
FAN = [
    ("1", "product\nchange"),
    ("24", "EU labels\naffected"),
    ("3", "languages\nDE · EN · FR"),
    ("2", "pack levels\npouch · box"),
]
for i, (big, what) in enumerate(FAN):
    x = 5.15 + i * 1.25
    box(
        s,
        x,
        2.08,
        1.0,
        1.08,
        WHITE,
        RED if i == 1 else LINE,
        radius=0.08,
        width=1.5 if i == 1 else 1.0,
    )
    text(s, x, 2.1, 1.0, 0.45, big, 24, bold=True, color=RED, align=PP_ALIGN.CENTER)
    text(s, x, 2.57, 1.0, 0.55, what, 9.5, align=PP_ALIGN.CENTER)
    if i < 3:
        arrow(s, x + 1.03, 2.52, 0.18, 0.2, RED)
text(
    s,
    5.15,
    3.22,
    4.9,
    0.45,
    [
        [
            ("Each label: ", {"bold": True}),
            (
                "STERILE EO → STERILE R symbol, new wording, IFU sterile-barrier section, UDI-DI review.",
                {},
            ),
        ]
    ],
    10.5,
)
CONSEQ = [
    "Patient safety",
    "Compliance",
    "Line delays",
    "Rework",
    "Recalls",
    "Scrapped stock",
    "Expert-bound",
]
for i, c in enumerate(CONSEQ):
    pill(s, 5.13 + i * 0.715, 3.88, 0.68, c, RED if i < 2 else rgb("8A3B35"), 7.5, 0.3)
card(s, 10.3, 1.7, 2.7, 2.6, "Why it matters", RED, tint=True)
text(s, 10.45, 2.02, 2.45, 0.6, "1,550", 36, bold=True, color=RED)
text(s, 10.45, 2.66, 2.45, 1.62, ["unique FDA device recall events with a labeling root cause (5 openFDA labeling categories, whole database).",
                                  [("Search of old labels cannot find a warning no label carries yet.", {"bold": True})]], 10.5, space=3)  # fmt: skip
card(
    s,
    0.3,
    4.45,
    9.0,
    2.6,
    "Automation opportunity matrix: activity → root cause → technology → control → risk target",
)
table(s, 0.42, 4.82, [1.8, 1.5, 1.45, 2.2, 1.15, 0.65],
      [["Manual activity", "Root cause", "Technology", "VariantSafe control", "RPN est. → target", "Status"],
       ["Find affected labels", "manual search", "rules engine", "recompile every variant", "336 → 48", "built"],
       ["Add new obligations", "old-vs-new compare", "rules engine", "UNMET detection", "360 → 54", "built"],
       ["Write and translate text", "copy and paste", "GenAI + read-back", "approved phrases, AI drafts", "192 → 48", "built"],
       ["Redline and proofread", "eyes on every label", "OCR · vision · decode", "read-back of PDF and barcode", "216 → 18", "built"],
       ["Approve and release", "manual file handling", "signatures, hashing", "RA + QA sign one file hash", "120 → 16", "built"],
       ["Check the line", "visual inspection", "computer vision", "line check vs approved art", "224 → 32", "simul."]], 10.5, 0.3,
      colors={(6, 5): AMBER} | {(r, 5): GREEN for r in range(1, 6)})  # fmt: skip
card(s, 9.45, 4.45, 3.55, 2.6, "All 10 pain points, by root cause", TEAL)
GROUPS = [("Data", "many sources of truth · variant explosion"), ("Regulation", "regulatory updates · symbol management · expertise dependency"),
          ("Process", "manual process · manual redlining · repetitive review"), ("Control", "traceability · human error")]  # fmt: skip
for i, (g, items) in enumerate(GROUPS):
    y = 4.83 + i * 0.55
    pill(s, 9.58, y + 0.04, 0.92, g.upper(), TEAL, 8.5)
    text(s, 10.56, y, 2.38, 0.52, items, 10)

# ================================================================ 3  core innovation

s = new(1, "Computing what every label must carry, even what is missing",
        "Search looks at what labels already say · VariantSafe compiles what the rules require · four pillars, 8 stakeholders, 10 approaches",
        "Comparison is against the implemented where-used search baseline on the frozen benchmark (same inputs), not against commercial products. BUILT = in the application with tests; RULES = rule-based; SIMULATED = simulated input.",
        [("FROZEN BENCHMARK", BLUE), ("BUILT", TEAL)], 3)  # fmt: skip
box(s, 0.3, 1.7, 3.65, 2.4, rgb("EEF1F3"), LINE, radius=0.1)
text(s, 0.44, 1.78, 3.4, 0.3, "Today: where-used search", 14, bold=True, color=GREY)
text(
    s,
    0.44,
    2.13,
    3.4,
    1.0,
    [
        "Looks for the changed field in the text labels already carry.",
        "An element no label carries yet has nothing to match.",
    ],
    11.5,
    color=NAVY,
    space=4,
)
text(s, 0.44, 3.15, 1.2, 0.6, "0/4", 32, bold=True, color=RED)
text(s, 1.62, 3.22, 2.25, 0.8, "new required elements named (implemented baseline)", 11, color=GREY)
box(s, 4.1, 1.7, 8.9, 2.4, WHITE, TEAL, radius=0.1, width=1.75)
text(
    s,
    4.24,
    1.78,
    6.0,
    0.3,
    "VariantSafe: compile the obligations of every variant",
    14,
    bold=True,
    color=TEAL,
)
for i, inp in enumerate(
    ["Product facts  F", "Regulatory rules  R", "Variant v: market · pack · language"]
):
    write(
        box(s, 4.24, 2.17 + i * 0.6, 2.3, 0.5, TINT[BLUE], None, radius=0.06),
        [inp],
        11,
        NAVY,
        True,
        PP_ALIGN.CENTER,
        MSO_ANCHOR.MIDDLE,
    )
arrow(s, 6.6, 2.85, 0.24, 0.28, TEAL)
write(box(s, 6.9, 2.17, 2.05, 1.7, NAVY, radius=0.08), [[("Obligation compiler", {"bold": True, "size": 13})], [("O(v) = Compile(F, R, v)", {"color": rgb("8FE3E8"), "size": 11})],
      [("compared with A(v), what the artwork prints", {"size": 10})]], 11, WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.08)  # fmt: skip
arrow(s, 9.0, 2.85, 0.24, 0.28, TEAL)
for i, (tag, what, color) in enumerate(
    [
        ("UNMET", "missing element", RED),
        ("VALUE DRIFT", "outdated value", AMBER),
        ("ORPHAN", "unjustified element", BLUE),
    ]
):
    write(box(s, 9.3, 2.17 + i * 0.6, 2.05, 0.5, TINT[color], color, radius=0.06), [[(tag, {"bold": True, "color": color, "size": 11})], [(what, {"size": 9.5})]], 11,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip
box(s, 11.5, 2.17, 1.38, 1.7, GREEN, None, radius=0.08)
text(s, 11.5, 2.27, 1.38, 0.6, "4/4", 32, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
text(
    s,
    11.53,
    2.9,
    1.32,
    0.95,
    "new required elements named (frozen benchmark)",
    10,
    color=WHITE,
    align=PP_ALIGN.CENTER,
)
PILLARS = [
    ("Regulatory intelligence", TEAL, "regulation watch · obligation compiler · change impact · UDI-DI warning", "RA · product owner"),
    ("Intelligent label design", BLUE, "GenAI wording + read-back · AI layout with repair · translation checks · voice", "labeling engineer · clinical"),
    ("Automated verification", NAVY, "PDF text · OCR EN/DE/FR · symbol finder · barcode decode, 3-way UDI", "quality · supply chain · manufacturing"),
    ("Governed release", GREEN, "RA + QA approval · roles · Ed25519 signatures · release gate · audit ledger", "QA · RA · IT and digital"),
]  # fmt: skip
text(
    s,
    0.3,
    4.2,
    12.7,
    0.26,
    "Four pillars, one platform · all 8 stakeholders served",
    12,
    bold=True,
    color=NAVY,
)
for i, (name, color, items, who) in enumerate(PILLARS):
    x = 0.3 + i * 3.2
    box(s, x, 4.5, 3.08, 1.3, WHITE, color, radius=0.1, width=1.5)
    box(s, x, 4.5, 3.08, 0.36, color, None, radius=0.1)
    text(s, x + 0.1, 4.52, 2.9, 0.32, name, 12.5, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    text(s, x + 0.1, 4.9, 2.9, 0.55, items, 10)
    text(
        s, x + 0.1, 5.47, 2.9, 0.3, [[("Serves: ", {"bold": True, "color": color}), (who, {})]], 10
    )
card(s, 0.3, 5.92, 12.7, 1.13, "The brief's 10 suggested approaches: real status")
APPROACHES = [("GenAI authoring", "built"), ("AI compliance checker", "built"), ("Change impact engine", "built"), ("Vision artwork check", "built"), ("Regulatory bot", "built"),
              ("Translation validation", "built"), ("Voice / prompt to label", "built"), ("Predictive quality", "rules"), ("AR verification", "simulated"), ("Agentic ecosystem", "built")]  # fmt: skip
for i, (name, status) in enumerate(APPROACHES):
    x, y = 0.45 + (i % 5) * 2.52, 6.27 + (i // 5) * 0.37
    pill(s, x, y + 0.03, 0.82, status.upper(), GREEN if status == "built" else AMBER, 8)
    text(s, x + 0.87, y, 1.62, 0.3, name, 10.5)

# ================================================================ 4  end to end

s = new(1, "One sentence to a signed, released label: a recorded run",
        f"Recorded API run, 10 Dec 2026 · the engineer types: “{SENTENCE}”",
        "artifacts/e2e/20261210-000359/record.json · tests/integration/test_e2e_radiation_record.py. Test database and test accounts: the sign-offs are not a professional human review, and only 1 of the 24 labels was released in this run.",
        [("APPLICATION OUTPUT", GREEN), ("TEST ACCOUNTS", AMBER)], 4)  # fmt: skip
FLOW = [
    "Say the change",
    "Find labels",
    "Detect gaps",
    "Draft wording + art",
    "Verify",
    "RA + QA sign",
    "Release gate",
    "Audit + change order",
]
for i, f in enumerate(FLOW):
    x = 0.3 + i * 1.595
    human = i == 5
    write(box(s, x, 1.68, 1.5, 0.42, WHITE if human else TEAL, GREEN if human else None, width=1.75), [f"{i + 1}  {f}"], 11,
          GREEN if human else WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0.02)  # fmt: skip
card(s, 0.3, 2.25, 7.75, 4.8, "Before → after: the released DE pouch (20 cm, 3-lumen)")
text(s, 0.45, 2.6, 3.6, 0.26, "Before: approved, ethylene oxide", 12, bold=True, color=GREY)
bx, by, bw, bh = picture(s, "label_eo_de_before.png", 0.45, 2.9, 3.62, 2.55)
box(
    s,
    bx + 0.02 * bw,
    by + 0.185 * bh,
    0.84 * bw,
    0.085 * bh,
    None,
    RED,
    MSO_SHAPE.RECTANGLE,
    width=2.25,
)
arrow(s, 4.1, 4.0, 0.2, 0.3, GREEN)
text(s, 4.33, 2.6, 3.6, 0.26, "After: released, radiation", 12, bold=True, color=GREEN)
ax, ay, aw, ah = picture(s, "e2e_after_de.png", 4.33, 2.9, 3.62, 2.55)
box(
    s,
    ax + 0.02 * aw,
    ay + 0.185 * ah,
    0.84 * aw,
    0.085 * ah,
    None,
    GREEN,
    MSO_SHAPE.RECTANGLE,
    width=2.25,
)
table(s, 0.45, 5.6, [1.75, 5.75],
      [["What changed", "On every affected EU label (shown: German pouch)"],
       ["Symbol", "STERILE EO → STERILE R"],
       ["Text", "“Sterilisiert mit Ethylenoxid” → “Sterilisiert durch Bestrahlung”"],
       ["Rule · clause", "EU-STERILE-INDICATION · MDR Annex I 23.2(l)"]], 11, 0.33)  # fmt: skip
card(s, 8.2, 2.25, 4.8, 2.05, "What the sentence changes", TEAL)
IMPACT = [
    ("24/32", "labels must change: EU, 3 languages × 2 pack levels; 0 US labels"),
    ("8", "SKU-pack pairs flagged: new UDI-DI? RA decides"),
    ("4", "IFU documents (EU de/en/fr, US en): sterile-barrier section"),
]
for i, (big, what) in enumerate(IMPACT):
    y = 2.6 + i * 0.55
    text(s, 8.32, y, 1.05, 0.45, big, 18, bold=True, color=TEAL)
    text(s, 9.38, y + 0.02, 3.55, 0.5, what, 10.5)
card(s, 8.2, 4.42, 4.8, 2.63, "Same run: one of the 24, governed to release", GREEN)
RUN = [("Wording", "commit refused (WORDING_MISSING) until RA approved EN/DE/FR"), ("Refused", "stale file hash (409) · RA account at the QA step (409)"),
       ("Signed", "RA 00:03:54, QA 00:03:55 UTC · Ed25519 valid · same hash"), ("Revision", "rev-515f3c0481 · sha256:0750136c…"),
       ("Released", "change order eco-20261210-abb736a1"), ("Audit", "10 events for this revision; whole chain (52 events) verified")]  # fmt: skip
for i, (a, b) in enumerate(RUN):
    y = 4.77 + i * 0.37
    text(s, 8.32, y, 0.95, 0.35, a, 10.5, bold=True, color=GREEN if a == "Released" else NAVY)
    text(s, 9.25, y, 3.7, 0.37, b, 10)

# ================================================================ 5  AI design

s = new(1, "AI designs the layout. Fixed checks verify. Humans approve",
        "A real wish from the evaluation set, step by step · results on all 10 wishes, misses included",
        "artifacts/evaluation/20261210-001315-everyday-layouts-LIVE (prompt v4, Gemini 2.5 Flash): 4 new calls in this run, 16 answers replayed from earlier recorded calls. Wishes by an outside student, read by the developer first: not blind. 6 pt = prototype minimum.",
        [("APPLICATION OUTPUT", GREEN), ("MEASURED", GREEN)], 5)  # fmt: skip
card(
    s,
    0.3,
    1.7,
    12.7,
    2.72,
    "Wish C2: “I'd rather see two columns, instead of one long column”",
    BLUE,
)
text(s, 0.45, 2.05, 2.75, 0.25, "1  Standard layout", 11.5, bold=True, color=GREY)
picture(s, "layout_live_standard.png", 0.45, 2.33, 2.75, 1.93)
arrow(s, 3.27, 3.15, 0.16, 0.24)
STEPS5 = [("2  Wish", "two columns instead of one long column (outside student)", NAVY), ("3  AI try 1", "two balanced columns, barcode bottom right", BLUE),
          ("4  Checks refuse", "DOES_NOT_FIT: needs 186.1 pt, the pouch has 183.9 pt at the 6 pt minimum", RED)]  # fmt: skip
for i, (h, b, color) in enumerate(STEPS5):
    y = 2.05 + i * 0.75
    box(s, 3.5, y, 3.1, 0.68, TINT[color], color if color == RED else None, radius=0.06)
    text(s, 3.58, y + 0.02, 2.95, 0.26, h, 11.5, bold=True, color=color)
    text(s, 3.58, y + 0.27, 2.98, 0.42, b, 9.5)
arrow(s, 6.67, 3.15, 0.16, 0.24)
text(s, 6.9, 2.05, 2.75, 0.25, "5  AI try 2: barcode moved", 11.5, bold=True, color=BLUE)
picture(s, "layout_c2_ai.png", 6.9, 2.33, 2.75, 1.93)
arrow(s, 9.72, 3.15, 0.16, 0.24)
box(s, 9.95, 2.05, 2.93, 2.22, TINT[GREEN], GREEN, radius=0.08)
text(s, 10.05, 2.1, 2.75, 0.28, "6  Result", 11.5, bold=True, color=GREEN)
text(s, 10.05, 2.42, 2.78, 1.85, ["Accepted by the fixed checks", "Passed a second check", "Wish met: two columns", [("An engineer picks; RA and QA sign. The AI cannot approve or release.", {"bold": True})]], 10.5, space=3)  # fmt: skip
box(s, 0.3, 4.52, 12.7, 0.42, NAVY, None, radius=0.08)
text(
    s,
    0.42,
    4.55,
    2.0,
    0.36,
    "Five agents, fixed order",
    11,
    bold=True,
    color=WHITE,
    anchor=MSO_ANCHOR.MIDDLE,
)
for i, (name, kind) in enumerate(
    [
        ("Impact", "AI + reader"),
        ("Writer", "AI + checks"),
        ("Designer", "AI + checks"),
        ("Checker", "rules only"),
        ("Audit", "code only"),
    ]
):
    x = 2.45 + i * 1.75
    write(
        box(s, x, 4.58, 1.55, 0.3, WHITE, None, radius=0.06),
        [[(name, {"bold": True, "color": NAVY}), (f" · {kind}", {"color": GREY})]],
        9.5,
        align=PP_ALIGN.CENTER,
        anchor=MSO_ANCHOR.MIDDLE,
        margin=0.02,
    )
    if i < 4:
        arrow(s, x + 1.57, 4.64, 0.15, 0.18, rgb("8FE3E8"))
text(
    s,
    11.2,
    4.55,
    1.75,
    0.36,
    "none can approve, sign or release",
    9.5,
    bold=True,
    color=rgb("8FE3E8"),
    anchor=MSO_ANCHOR.MIDDLE,
)
card(s, 0.3, 5.07, 6.3, 1.98, "Wishes met, of 10", BLUE)
bar_chart(s, 0.4, 5.32, 6.1, 1.7, ["Fixed search, no AI", "Standard layout", "AI, first try", "AI after repairs"],
          [("wishes met", [2, 4, 2, 7], BLUE, ["2", "4", "2", "7 of 10"])], legend=False, size=11, gap=35, vmax=10)  # fmt: skip
card(s, 6.75, 5.07, 3.45, 1.98, "Read the numbers honestly", AMBER)
text(s, 6.88, 5.4, 3.25, 1.62, [[("10/10", {"bold": True, "color": GREEN}), (" accepted layouts passed a second check", {})],
                               [("3", {"bold": True, "color": RED}), (" wishes not met: C1, C3, C9", {})],
                               "Wish met ≠ safety checks passed: both are scored apart",
                               "4 new calls + 16 replayed answers"], 10.5, space=2)  # fmt: skip
card(s, 10.35, 5.07, 2.65, 1.98, "Plain words understood", GREEN)
text(s, 10.48, 5.42, 2.45, 1.6, [[("20/20", {"bold": True, "color": GREEN, "size": 15}), (" requests → right label", {})],
                                [("10/10", {"bold": True, "color": GREEN, "size": 15}), (" sentences → right change", {})],
                                [("0", {"bold": True, "color": GREEN, "size": 15}), (" wrong without a warning", {})]], 10.5)  # fmt: skip

# ================================================================ 6  architecture

s = new(2, "Architecture: AI proposes, rules verify, people approve",
        "Six layers, left to right · solid = implemented, dashed = planned · fail-closed within the encoded rule scope",
        "React + TypeScript · FastAPI · SQLAlchemy (SQLite / PostgreSQL) · PyMuPDF · zxing-cpp · Tesseract · Gemini 2.5 Flash (optional) · Docker (local). Core runs with AI off. Live PLM, ERP, MES and cloud: planned, not built.",
        [("IMPLEMENTED", TEAL), ("PLANNED", GREY)], 6)  # fmt: skip
LAYERS = [
    ("1 INPUTS", GREY, [("PLM / ERP files", 0), ("PLM / ERP live link", 1), ("Regulatory sources", 0), ("Plain-language requests", 0), ("Uploaded artwork", 0)]),
    ("2 VERSIONED TWIN", BLUE, [("Product facts", 0), ("Rules + versions", 0), ("Approved terminology", 0), ("Label revisions", 0), ("Regulation watch", 0)]),
    ("3 AI (ADVISORY)", AMBER, [("Understand requests", 0), ("Write wording", 0), ("Propose layouts", 0), ("Repair after refusal", 0), ("Translate, read back", 0)]),
    ("4 DETERMINISTIC CORE", TEAL, [("Obligation compiler", 0), ("Change impact", 0), ("UDI checks", 0), ("OCR + artwork checks", 0), ("Unknown / conflict hold", 0)]),
    ("5 GOVERNANCE", GREEN, [("RA review", 0), ("QA review", 0), ("Ed25519 signatures", 0), ("Release gate", 0), ("Audit ledger", 0)]),
    ("6 OUTPUTS", NAVY, [("Print-ready PDF", 0), ("Change order", 0), ("Evidence pack", 0), ("Line check (simulated)", 0), ("MES / cloud", 1)]),
]  # fmt: skip
for c, (name, color, items) in enumerate(LAYERS):
    x = 0.3 + c * 2.13
    box(s, x, 1.7, 1.95, 3.35, TINT[color], None, radius=0.1)
    text(s, x, 1.75, 1.95, 0.28, name, 11.5, bold=True, color=color, align=PP_ALIGN.CENTER)
    for i, (it, planned) in enumerate(items):
        y = 2.08 + i * 0.58
        write(box(s, x + 0.1, y, 1.75, 0.48, WHITE, color, dash=bool(planned), width=1.25), [it + (" (planned)" if planned else "")], 11, GREY if planned else NAVY,
              planned == 0, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)  # fmt: skip
    if c < 5:
        arrow(s, x + 1.96, 3.2, 0.16, 0.26, RED if c == 2 else NAVY)
box(s, 0.3, 5.13, 12.7, 0.42, NAVY, None, radius=0.08)
text(s, 0.3, 5.15, 12.7, 0.38, [[("Trust boundary:  ", {"color": rgb("8FE3E8")}), ("AI proposes", {"color": rgb("F2C46B")}), ("  →  ", {}), ("deterministic rules verify", {"color": rgb("8FE3E8")}),
                                 ("  →  ", {}), ("authorized humans approve", {"color": rgb("9BE3B5")}), ("   ·   AI output enters the core only as proposals; only RA and QA can sign", {"size": 11, "bold": False})]],
     14, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip
card(s, 0.3, 5.65, 8.0, 1.4, "Closure · F facts, R rules, v variant, A(v) printed elements")
FORM = [
    ("O(v) = Compile(F,R,v)", "required elements"),
    ("UNMET = O(v) − A(v)", "missing"),
    ("ORPHAN = A(v) − O(v)", "not justified"),
    ("same key, other value", "VALUE DRIFT"),
    ("fact missing", "UNKNOWN: blocks"),
]
for i, (f, tag) in enumerate(FORM):
    write(box(s, 0.42 + i * 1.57, 6.0, 1.5, 0.95, NAVY, radius=0.08), [[(f, {"size": 11})], [(tag, {"color": rgb("8FE3E8"), "bold": True, "size": 10.5})]], 11, WHITE,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.05)  # fmt: skip
card(s, 8.45, 5.65, 4.55, 1.4, "Worked example: a new EU rule", RED)
text(s, 8.6, 5.98, 4.3, 1.05, [[("EU-MD-INDICATION ", {"bold": True}), ("adds MEDICAL_DEVICE_INDICATION to O(v). No EU label prints it, so ", {}),
                               ("UNMET", {"bold": True, "color": RED}), (" names it on all 24 EU labels and blocks them. Search has no text to find.", {})]], 11)  # fmt: skip

# ================================================================ 7  safety and traceability

s = new(2, "Faults blocked, conflicts held, every element traced",
        "Three recorded safety scenarios · one genuine trace from clause to audit record · the controls behind them",
        "artifacts/e2e/20261210-000359 and 20261210-004931-conflict-watch (record.json; test accounts) · trace of rev-59dd0f48bf (docs/deck/assets/trace_*.json; rule from FDA guidance, non-binding). Symbol pictures simulated (8 labels); own symbol drawings, not licensed ISO 15223-1 art.",
        [("APPLICATION OUTPUT", GREEN), ("SIMULATED PHOTO", AMBER)], 7)  # fmt: skip
SCEN = [
    ("A  One wrong barcode digit", RED, ["Copy of the released label, one GTIN check digit changed", "Finding: UDI_INVALID, and nothing else", "The copy is blocked: it can never be signed"], "Original stays RELEASED"),
    ("B  PLM says 20 cm, ERP says 25 cm", AMBER, ["Recorded as CONFLICT; no source wins", "8 labels of the SKU held (NEEDS_CORRECTION)", "Gate: UNRESOLVED_UNKNOWN_OR_CONFLICT"], "Corrected ERP: 0 labels in conflict"),
    ("C  The regulation text changes", BLUE, ["Saved MDR text differs at Annex I 23.2", "1 alert: 13 rules, 24 labels to review", "Engineer acknowledge refused (403); RA allowed (200)"], "Active rules unchanged: nothing auto-activated"),
]  # fmt: skip
for i, (head_, color, steps, result) in enumerate(SCEN):
    x = 0.3 + i * 4.27
    box(s, x, 1.7, 4.15, 2.62, WHITE, color, radius=0.1, width=1.75)
    box(s, x, 1.7, 4.15, 0.42, color, None, radius=0.1)
    text(
        s, x + 0.12, 1.73, 3.95, 0.36, head_, 13.5, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE
    )
    for j, st in enumerate(steps):
        y = 2.24 + j * 0.47
        dot(s, x + 0.14, y + 0.08, 0.24, color, str(j + 1), 9)
        text(s, x + 0.45, y, 3.62, 0.45, st, 11)
    write(
        box(s, x + 0.12, 3.72, 3.91, 0.45, TINT[GREEN], GREEN, radius=0.06),
        [result],
        11.5,
        GREEN,
        True,
        PP_ALIGN.CENTER,
        MSO_ANCHOR.MIDDLE,
    )
card(s, 0.3, 4.45, 12.7, 1.5, "One genuine trace: “Why is this element on the label?”", GREEN)
TRACE = [("Clause", "FDA MR guidance, Oct 2023, p.19-20"), ("Rule", "US-MR-CONDITIONAL-DEMO@1.0"), ("Fact", "mri_safety = MR Conditional"), ("Element", "MR_CONDITIONS_\nSTATEMENT"),
         ("Artwork", "rev-59dd0f48bf · sha256:40f6a643…"), ("Verified", "PDF text read back, barcode decoded"), ("Approved", "RA + QA, 22 Nov 08:55 UTC"),
         ("Released", "through the release gate"), ("Logged", "eco-20261122-32636773 + audit chain")]  # fmt: skip
box(s, 0.6, 4.99, 12.1, 0.04, GREEN, shape=MSO_SHAPE.RECTANGLE)
for i, (a, b) in enumerate(TRACE):
    x = 0.4 + i * 1.4
    dot(s, x + 0.55, 4.86, 0.3, GREEN, str(i + 1), 10)
    text(s, x, 5.18, 1.38, 0.25, a, 11, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
    text(s, x, 5.42, 1.38, 0.5, b, 9, color=NAVY, align=PP_ALIGN.CENTER)
TILES7 = [("Stale file", "approval refused (409)"), ("Wrong role", "RA at QA step refused"), ("Signatures", "Ed25519, same file hash"), ("Audit chain", "52 events verified"),
          ("Barcode", "decoded, UDI matched 3 ways"), ("IFU · UDI-DI", "22/22 · 22/22 vs hand key"), ("Symbol finder", "26/26; turned 8°: 11 → 26")]  # fmt: skip
for i, (a, b) in enumerate(TILES7):
    x = 0.3 + i * 1.82
    box(s, x, 6.07, 1.74, 0.98, SOFT, LINE, radius=0.08)
    text(s, x + 0.08, 6.11, 1.6, 0.3, a, 11.5, bold=True, color=BLUE)
    text(s, x + 0.08, 6.42, 1.62, 0.6, b, 10)

# ================================================================ 8  accuracy

s = new(3, "Measured accuracy, with each result labelled by its source",
        "A · frozen team benchmark   B · outside people on our material   C · regression and governance tests",
        "Run 20261122-ccbe61b (22 Nov 2026): 20 events, 246 label files, one synthetic family. Re-check every number: uv run python scripts/verify_claims.py (docs/EVIDENCE.md). Reader set: docs/independent-test/results/20261209-081912.",
        [("FROZEN BENCHMARK", BLUE), ("OUTSIDE PEOPLE", GREEN)], 8)  # fmt: skip
card(
    s,
    0.3,
    1.7,
    7.45,
    5.35,
    "A · Frozen benchmark: VariantSafe vs implemented baselines (same inputs)",
    BLUE,
)
bar_chart(s, 0.4, 2.0, 7.25, 3.0,
          ["Affected labels found", "Existing elements found", "New elements named", "Seeded defects blocked", "Correct labels passed"],
          [("VariantSafe", [1.0, 1.0, 1.0, 191 / 192, 1.0], NAVY, ["262/262", "352/352", "4/4", "191/192", "54/54"]),
           ("Where-used search / artwork compare", [226 / 262, 276 / 352, 0.0, 157 / 192, 24 / 54], rgb("D9A23A"), ["226/262", "276/352", "0/4", "157/192", "24/54"])],
          size=10.5, gap=30, overlap=-5, vmax=1.22)  # fmt: skip
text(s, 0.45, 5.08, 2.9, 0.22, "Defect confusion matrix (246 labels)", 10, bold=True)
text(s, 1.45, 5.3, 0.95, 0.2, "blocked", 9, color=GREY, align=PP_ALIGN.CENTER)
text(s, 2.42, 5.3, 0.95, 0.2, "passed", 9, color=GREY, align=PP_ALIGN.CENTER)
for r, (lab, cells) in enumerate(
    [
        ("faulty · 192", [("TP 191", GREEN), ("FN 1", RED)]),
        ("correct · 54", [("FP 0", GREEN), ("TN 54", GREEN)]),
    ]
):
    text(s, 0.45, 5.55 + r * 0.45, 1.0, 0.4, lab, 9.5, anchor=MSO_ANCHOR.MIDDLE)
    for c, (v, color) in enumerate(cells):
        write(
            box(s, 1.47 + c * 0.97, 5.53 + r * 0.45, 0.92, 0.4, TINT[color], color, radius=0.05),
            [v],
            11.5,
            color,
            True,
            PP_ALIGN.CENTER,
            MSO_ANCHOR.MIDDLE,
        )
for i, (big, lab) in enumerate(
    [("100%", "precision"), ("99.5%", "recall"), ("100%", "specificity"), ("99.7%", "F1")]
):
    x = 3.55 + i * 1.03
    box(s, x, 5.12, 0.97, 0.85, NAVY, None, radius=0.08)
    text(s, x, 5.15, 0.97, 0.42, big, 17, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    text(s, x, 5.58, 0.97, 0.3, lab, 9.5, color=rgb("8FE3E8"), align=PP_ALIGN.CENTER)
text(s, 0.45, 6.45, 7.2, 0.58, [[("Frozen result 191/192; a later run after a fix gave 192/192 (6 Dec) and is not counted. ", {}),
     ("Artwork compare flags any change, so 30 correct, legitimately changed labels were flagged.", {"color": GREY})]], 9.5)  # fmt: skip
card(s, 7.9, 1.7, 5.1, 2.0, "B · Outside people, our material", GREEN)
text(s, 8.03, 2.03, 4.9, 1.65, [[("23/32", {"bold": True, "color": GREEN, "size": 13}), (" faults found by 4 outside readers", {})],
                               [("7/8 + 1 to review", {"bold": True, "color": GREEN, "size": 13}), (" by VariantSafe on the same 12 labels; 0 false alarms on 4 clean ones", {})],
                               [("5 accept · 13 change", {"bold": True, "color": GREEN, "size": 13}), (" outside RA review of 18 rules", {})],
                               [("Set locked 8 Dec; the app changed after the lock.", {"color": GREY, "size": 9.5})]], 10.5, space=2)  # fmt: skip
card(s, 7.9, 3.82, 5.1, 1.5, "C · Regression and governance", TEAL)
text(s, 8.03, 4.15, 4.9, 1.15, [[(f"{TESTS} tests passed", {"bold": True, "color": TEAL, "size": 13}), (", 0 failed (AI and network off)", {})],
                               [("25/25", {"bold": True, "color": TEAL, "size": 13}), (" published numbers re-checked against their files", {})],
                               [("Outside-written test cases: ", {"bold": True}), ("not done yet (kit ready)", {"color": RED})]], 10.5, space=2)  # fmt: skip
card(s, 7.9, 5.45, 5.1, 1.6, "Stated plainly", RED, tint=True)
text(
    s,
    8.05,
    5.78,
    4.85,
    1.25,
    "The benchmark key, fault injector and checker share one author. Freezing and hashing show no tuning after the fact, not that the key is right. Not independently validated. Next: an outsider writes the key for 10 changes.",
    10.5,
)

# ================================================================ 9  business impact

s = new(4, "62.3% less task time, and 26 → 1 missed labels",
        "Timed whole-task study, 4 outside testers, crossed design · scale test on cloned SKUs · cost model (assumptions, labelled)",
        "docs/timing-study-v2/RESULTS-REPORT.md (4 testers; facilitator not recorded) · artifacts/scale/20261209-161326 · artifacts/cost_model (excludes AI, hosting, integration and validation costs).",
        [("MEASURED", GREEN), ("MODELLED", AMBER)], 9)  # fmt: skip
card(s, 0.3, 1.7, 4.75, 3.38, "Every tester was faster (minutes per 24-label task)", GREEN)
bar_chart(s, 0.4, 2.0, 4.6, 2.48, ["Tester 1", "Tester 2", "Tester 3", "Tester 4"],
          [("By hand", [40, 54, 37, 34], rgb("D9A23A"), ["40", "54", "37", "34"]), ("VariantSafe", [13, 18, 14, 15], GREEN, ["13", "18", "14", "15"])],
          size=10.5, gap=40, overlap=-5, vmax=62)  # fmt: skip
text(
    s,
    0.45,
    4.5,
    4.5,
    0.55,
    [[("Median 38.5 → 14.5 min · −62.3% · 24 min saved · 2.66×", {"bold": True, "color": GREEN})]],
    12,
)
card(s, 5.2, 1.7, 3.6, 3.38, "Quality and usability", GREEN)
TILES = [
    ("26 → 1", "labels missed, total"),
    ("0/4 → 3/4", "error-free sessions"),
    ("42.5 → 81.25", "usability (SUS)"),
    ("3 → 5", "confidence (1-5)"),
]
for i, (big, what) in enumerate(TILES):
    x, y = 5.32 + (i % 2) * 1.72, 2.05 + (i // 2) * 1.5
    box(s, x, y, 1.64, 1.4, TINT[GREEN], None, radius=0.1)
    text(
        s,
        x + 0.06,
        y + 0.15,
        1.55,
        0.55,
        big,
        17 if len(big) > 8 else 20,
        bold=True,
        color=GREEN,
        align=PP_ALIGN.CENTER,
    )
    text(s, x + 0.06, y + 0.78, 1.55, 0.55, what, 11, align=PP_ALIGN.CENTER)
card(s, 8.95, 1.7, 4.05, 3.38, "Scale: one family cloned to 1,000 SKUs", TEAL)
data = CategoryChartData()
data.categories = ["32", "320", "1,600", "3,200", "8,000"]
data.add_series("median seconds", (0.04, 0.85, 4.64, 5.38, 12.88))
ch = s.shapes.add_chart(
    XL_CHART_TYPE.LINE_MARKERS, Inches(9.0), Inches(2.02), Inches(3.95), Inches(2.2), data
).chart
ch.has_legend, ch.has_title = False, False
ch.font.size, ch.font.name = Pt(10.5), FONT
ch.value_axis.has_major_gridlines = False
ch.value_axis.visible = False
ch.value_axis.maximum_scale = 16
ch.category_axis.format.line.color.rgb = LINE
sr = ch.plots[0].series[0]
sr.format.line.color.rgb = TEAL
sr.format.line.width = Pt(2.5)
sr.marker.style = XL_MARKER_STYLE.CIRCLE
sr.marker.format.fill.solid()
sr.marker.format.fill.fore_color.rgb = TEAL
for i, lab in enumerate(["0.04 s", "0.85 s", "4.6 s", "5.4 s", "12.9 s"]):
    dl = sr.points[i].data_label
    dl.has_text_frame = True
    dl.text_frame.text = lab
    dl.position = XL_LABEL_POSITION.ABOVE
    for p in dl.text_frame.paragraphs:
        for r in p.runs:
            r.font.size, r.font.bold, r.font.name = Pt(10.5), True, FONT
            r.font.color.rgb = TEAL
text(
    s,
    9.1,
    4.22,
    3.85,
    0.82,
    "Label variants vs median seconds to find every affected label. Max 13.3 s, 143 MB at 8,000; counts exact at every size.",
    10.5,
)
card(s, 0.3, 5.22, 3.95, 1.83, "Minutes per affected label (median)", GREEN)
table(s, 0.42, 5.57, [1.35, 1.1, 1.25], [["Step", "By hand", "VariantSafe"], ["Impact", "0.48", "0.12"], ["Artwork", "0.75", "0.30"], ["Proofread", "0.38", "0.18"]], 11, 0.35,
      colors={(r, 2): GREEN for r in range(1, 4)})  # fmt: skip
card(s, 4.4, 5.22, 4.75, 1.83, "Annual labour cost: modelled, not measured", AMBER)
table(s, 4.52, 5.57, [0.8, 0.95, 1.6, 1.15],
      [["Scenario", "Time saved", "Cost a year", "Saving"], ["Low", "62.5%", "₹0.51 → 0.19 lakh", "₹0.32 lakh"],
       ["Base", "76.1%", "₹3.35 → 0.80 lakh", "₹2.55 lakh"], ["High", "86.1%", "₹17.3 → 2.40 lakh", "₹14.9 lakh"]], 10.5, 0.35, colors={(2, 3): GREEN})  # fmt: skip
card(s, 9.3, 5.22, 3.7, 1.83, "How it was measured", GREY)
text(
    s,
    9.43,
    5.55,
    3.5,
    1.48,
    "4 outside testers; each did one 24-label task by hand and the other with the app, in crossed order (CE-09, CE-13). Manual redline vs app workflow; answer key by the team. Not a regulatory validation study.",
    10,
)

# ================================================================ 10  readiness and roadmap

s = new(4, "From working prototype to industrial deployment",
        "A · regulatory readiness   B · outside review and our response   C · a gated adoption roadmap",
        "docs/reviews/2026-12-10-raghav-sharma-ra-review(-response).md · docs/reviews/2026-12-10-reconfirmation-packet.md · data/curated_rules. A preliminary review, not a certification.",
        [("OUTSIDE REVIEW", GREEN), ("PLAN", AMBER)], 10)  # fmt: skip
card(s, 0.3, 1.7, 4.3, 2.88, "A · Regulatory scope today", TEAL)
table(s, 0.42, 2.05, [1.6, 2.45],
      [["Source", "Encoded"], ["US 21 CFR 801", "name, Rx only, UDI, date format"], ["EU MDR Annex I 23.2", "UDI, CE, lot, sterile, single use"],
       ["MDR Annex VI C 3.9", "new UDI-DI warning"], ["Reg. (EU) 2025/1234", "eIFU conditions"], ["Rules", "10 active · 14 proposed"]], 10.5, 0.4)  # fmt: skip
card(s, 4.75, 1.7, 4.3, 2.88, "B · Outside RA review → our response", GREEN)
LADDER = [("25", "findings: 13 rule changes, 12 missing items", NAVY), ("7", "implemented in code, with tests", TEAL), ("3", "already met or disclosed in part", BLUE),
          ("0", "confirmed by the reviewer (packet ready)", AMBER), ("15", "still open (6 missing + 9 changes)", RED)]  # fmt: skip
for i, (n, what, color) in enumerate(LADDER):
    y = 2.05 + i * 0.49
    box(s, 4.88, y, 0.68, 0.42, color, radius=0.08)
    text(s, 4.88, y + 0.04, 0.68, 0.34, n, 15, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    text(s, 5.65, y + 0.06, 3.35, 0.36, what, 11)
card(s, 9.2, 1.7, 3.8, 2.88, "Limits, stated", GREY)
text(s, 9.33, 2.03, 3.6, 2.5, ["One synthetic device family; test accounts.", "PLM / ERP: file-based or simulated.", "Line and photo checks: simulated (kit ready).", "UDI-DI: unclear cases go to RA review.",
                              "Cloud: Docker run locally, not hosted.", "AI and Greek wording: unreviewed drafts.", "Own symbol drawings, not licensed ISO art."], 10.5, space=3)  # fmt: skip
card(s, 0.3, 4.7, 9.6, 1.75, "C · Roadmap: each phase passes a gate", NAVY)
PHASES = [("0-3 months", "Regulatory readiness", "reviewer reconfirms; outsider writes the key; licensed symbols", "≥ 90% agreement"),
          ("3-6 months", "Shadow pilot", "one real family, read-only PLM / ERP, beside today's process", "no label missed"),
          ("6-9 months", "Production pilot", "validated e-signatures, QMS controls, line cameras, MES", "QA accepts validation"),
          ("9-12 months", "Enterprise", "more families, markets, languages; cloud; security testing", "cycle time, misses, cost")]  # fmt: skip
for i, (when, name, what, gate) in enumerate(PHASES):
    x = 0.42 + i * 2.37
    box(s, x, 5.08, 2.25, 1.3, WHITE, LINE, radius=0.08)
    text(s, x + 0.08, 5.1, 2.1, 0.22, when, 10, bold=True, color=TEAL)
    text(s, x + 0.08, 5.3, 2.1, 0.27, name, 12, bold=True)
    text(s, x + 0.08, 5.56, 2.12, 0.52, what, 9.5)
    text(
        s,
        x + 0.08,
        6.1,
        2.12,
        0.26,
        [[("Gate: ", {"bold": True, "color": GREEN}), (gate, {"color": GREEN})]],
        10,
    )
box(s, 10.05, 4.7, 2.95, 1.75, TEAL, None, radius=0.1)
text(s, 10.17, 4.75, 2.75, 1.68, [[("Three demonstrated differentiators", {"bold": True})],
                                 [("1 ", {"bold": True}), ("Obligation-first: new elements 4/4 vs 0/4 by search", {})],
                                 [("2 ", {"bold": True}), ("AI designs, fixed checks verify: 0 of 10 accepted layouts fail a re-check", {})],
                                 [("3 ", {"bold": True}), ("Traceable, human-signed release", {})]], 10.5, color=WHITE, space=2)  # fmt: skip
box(s, 0.3, 6.53, 12.7, 0.53, NAVY, None, radius=0.08)
text(
    s,
    0.45,
    6.55,
    8.3,
    0.48,
    [
        [
            ("VariantSafe", {"color": rgb("8FE3E8")}),
            (" — Faster labeling. Traceable decisions. Safer releases.", {}),
        ]
    ],
    18,
    bold=True,
    color=WHITE,
    anchor=MSO_ANCHOR.MIDDLE,
)
box(s, 9.55, 6.58, 2.6, 0.43, WHITE, None, radius=0.06)
text(
    s,
    9.6,
    6.6,
    2.5,
    0.4,
    [
        [
            ("Repository", {"link": REPO, "color": NAVY, "bold": True}),
            ("  ·  ", {"color": GREY}),
            ("Evidence index", {"link": EVIDENCE, "color": NAVY, "bold": True}),
        ]
    ],
    11,
    anchor=MSO_ANCHOR.MIDDLE,
)
picture(s, "qr_evidence.png", 12.4, 6.56, 0.48, 0.48, border=False)

prs.save(str(OUT))
print(f"wrote {OUT} with {len(prs.slides)} slides")
