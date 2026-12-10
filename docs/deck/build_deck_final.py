# ruff: noqa: E501  (slide text)
"""Build the submission deck: docs/deck/VariantSafe_Final.pptx (exactly 10 slides, official TELIPORT Season 4 template).

VariantSafe is the product; LabelTwin is the name of its repository and Python packages. Every number on the
slides is published in docs/EVIDENCE.md and checked against its result file by scripts/verify_claims.py, which
this builder runs first: if any number differs, no deck is written. The previous version is kept in
docs/deck/archive-20261210/.

Usage: uv run python docs/deck/build_deck_final.py
"""

import io
import subprocess
import sys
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
OUT = DECK / "VariantSafe_Final.pptx"
TESTS = "1,145"  # full suite at the commit of this deck (see docs/deck/DECK_REPORT.md)
REPO = "https://github.com/Sandeep0745/LabelTwin"
EVIDENCE = REPO + "/blob/main/docs/EVIDENCE.md"


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


NAVY, TEAL, BLUE, GREEN, AMBER, RED, GREY, MIST, WHITE, LINE, SOFT = (
    rgb("0F2A47"), rgb("00838A"), rgb("2A63A8"), rgb("1C7C43"), rgb("B7790F"), rgb("C0332B"),
    rgb("56626E"), rgb("EEF4F8"), rgb("FFFFFF"), rgb("C9D6E2"), rgb("F6F9FB"),
)  # fmt: skip
TINT = {TEAL: rgb("E3F3F3"), BLUE: rgb("E6EEF8"), GREEN: rgb("E5F2EA"), AMBER: rgb("FBF1DE"), RED: rgb("FBE9E7"), NAVY: rgb("E7ECF2"), GREY: rgb("EEF1F3")}
FONT = "Calibri"

if subprocess.call([sys.executable, str(ROOT / "scripts" / "verify_claims.py")], stdout=subprocess.DEVNULL) != 0:  # noqa: S603
    raise SystemExit("a published number differs from its result file: run scripts/verify_claims.py; deck not built")

prs = Presentation(str(DECK / "teliport-s4-template.pptx"))
cover, sample = prs.slides[0], prs.slides[1]
LOGOS = [
    (s.image.blob, (s.left, s.top, s.width, s.height), (s.crop_left, s.crop_top, s.crop_right, s.crop_bottom))
    for s in sample.shapes
    if s.shape_type == MSO_SHAPE_TYPE.PICTURE
]
TITLE_ONLY = next(x for x in prs.slide_layouts if x.name == "Title Only")
sld = prs.slides._sldIdLst
second = list(sld)[1]
prs.part.drop_rel(second.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"))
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


def text(slide: Any, x: float, y: float, w: float, h: float, lines: Any, size: float = 13, **kw: Any) -> Any:
    s = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    return write(s, [lines] if isinstance(lines, str) else lines, size, **kw)


def card(slide: Any, x: float, y: float, w: float, h: float, head: str, color: RGBColor = TEAL, size: float = 14, tint: bool = False) -> None:
    """A titled content card: soft fill, thin border, heading in the accent colour."""
    box(slide, x, y, w, h, TINT[color] if tint else SOFT, LINE, radius=0.1)
    text(slide, x + 0.14, y + 0.08, w - 0.28, 0.3, head, size, bold=True, color=color)


def pill(slide: Any, x: float, y: float, w: float, label: str, fill: RGBColor, size: float = 9, h: float = 0.23, fg: RGBColor = WHITE) -> None:
    write(box(slide, x, y, w, h, fill, radius=h / 2), [label], size, fg, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0.02)


def dot(slide: Any, x: float, y: float, d: float, fill: RGBColor, label: str = "", size: float = 11, ring: RGBColor | None = None) -> None:
    s = box(slide, x, y, d, d, fill, ring, MSO_SHAPE.OVAL, width=2.25)
    if label:
        write(s, [label], size, WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)


def arrow(slide: Any, x: float, y: float, w: float = 0.22, h: float = 0.24, color: RGBColor = NAVY, down: bool = False) -> None:
    box(slide, x, y, w, h, color, shape=MSO_SHAPE.DOWN_ARROW if down else MSO_SHAPE.RIGHT_ARROW)


def table(slide: Any, x: float, y: float, widths: list[float], rows: list[list[Any]], size: float = 11, row_h: float = 0.3,
          colors: dict[tuple[int, int], RGBColor] | None = None, head: RGBColor = NAVY) -> None:  # fmt: skip
    g = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows)))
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


def picture(slide: Any, name: str, x: float, y: float, w: float, h: float, border: bool = True, jpeg: bool = False) -> tuple[float, float, float, float]:
    """The asset fitted in the box (aspect kept). Returns the drawn box (x, y, w, h) in inches."""
    im = Image.open(ASSETS / name).convert("RGB")
    k = min(w / im.width, h / im.height)
    pw, ph = im.width * k, im.height * k
    scale = min(1.0, (pw * 220) / im.width)  # never store more than ~220 dpi
    if scale < 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.Resampling.LANCZOS)
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=88) if jpeg else im.save(buf, "PNG", optimize=True)
    buf.seek(0)
    px, py = x + (w - pw) / 2, y + (h - ph) / 2
    p = slide.shapes.add_picture(buf, Inches(px), Inches(py), Inches(pw), Inches(ph))
    if border:
        p.line.color.rgb = LINE
        p.line.width = Pt(0.75)
    return px, py, pw, ph


def link(slide: Any, x: float, y: float, w: float, h: float, label: str, url: str, size: float = 11, color: RGBColor = BLUE, bold: bool = True) -> None:
    text(slide, x, y, w, h, [[(label, {"link": url, "color": color, "bold": bold})]], size)


def bar_chart(slide: Any, x: float, y: float, w: float, h: float, cats: list[str], series: list[tuple[str, list[float], RGBColor, list[str]]],
              legend: bool = True, size: float = 11, gap: int = 45, overlap: int = -10, vmax: float = 1.18) -> None:  # fmt: skip
    data = CategoryChartData()
    data.categories = cats
    for name, values, _, _ in series:
        data.add_series(name, values)
    ch = slide.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), data).chart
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


def new(stage: int, heading: str, sub: str, source: str, tags: list[tuple[str, RGBColor]], number: int) -> Any:
    s = prs.slides.add_slide(TITLE_ONLY)
    for blob, pos, crop in LOGOS:
        p = s.shapes.add_picture(io.BytesIO(blob), *pos)
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
    for i, name in enumerate(STAGES):
        on = i == stage
        shape = box(s, 2.75 + i * 1.89, 0.16, 1.93, 0.4, NAVY if on else MIST, None if on else LINE,
                    MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON)  # fmt: skip
        write(shape, [name], 9.5, WHITE if on else GREY, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)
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
        r.font.name, r.font.size, r.font.bold = FONT, Pt(27), True
        r.font.color.rgb = NAVY
    text(s, 0.35, 1.3, 12.6, 0.28, sub, 13.5, color=TEAL)
    text(s, 0.35, 7.12, 8.6, 0.24, source, 8.5, color=GREY)
    x = 12.45
    for label, color in reversed(tags):
        w = 0.3 + 0.07 * len(label)
        x -= w + 0.08
        pill(s, x + 0.08, 7.11, w, label, color, 8.5, 0.23)
    pill(s, 12.62, 7.11, 0.36, str(number), NAVY, 9.5, 0.23)
    return s


# ================================================================ 1  cover

for shape in list(cover.shapes):
    if shape.name in ("Title 1", "Subtitle 2") or shape.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
        shape._element.getparent().remove(shape._element)
text(cover, 1.5, 1.98, 10.33, 0.3, "Case Study No. 4 (HLS) · End-to-End Medical Device Labeling Automation Management", 15, bold=True, align=PP_ALIGN.CENTER)
box(cover, 0.35, 2.38, 12.63, 4.34, WHITE, TEAL, radius=0.12)
text(cover, 0.6, 2.45, 4.6, 0.72, [[("Variant", {"color": NAVY}), ("Safe", {"color": TEAL})]], 42, bold=True)
text(cover, 0.6, 3.15, 4.6, 0.3, "A governed compliance twin · powered by LabelTwin", 13.5, color=TEAL, bold=True)
text(cover, 0.6, 3.55, 4.55, 1.05,
     "Search finds the content labels already carry. VariantSafe computes what each label must carry, including what is missing.", 15, bold=True)  # fmt: skip
text(cover, 0.6, 4.62, 4.55, 0.55,
     "Every redrawn label is checked by fixed rules and released only after two human signatures on the same file.", 11.5, color=GREY)  # fmt: skip
text(cover, 0.6, 5.22, 3.5, 0.27, [[("Team Zenith", {"bold": True}), (" · IIIT Kottayam", {})]], 13)
text(cover, 0.6, 5.5, 3.6, 0.25, [[("Sandeep Singh", {"bold": True}), (" (Lead) · ", {}), ("github.com/Sandeep0745", {"color": BLUE, "link": "https://github.com/Sandeep0745"})]], 10.5)
text(cover, 0.6, 5.74, 3.6, 0.25, [[("Pranjal Tyagi", {"bold": True}), (" · ", {}), ("github.com/Pranjaltyagi76", {"color": BLUE, "link": "https://github.com/Pranjaltyagi76"})]], 10.5)
box(cover, 0.6, 6.05, 3.55, 0.55, MIST, LINE, radius=0.08)
text(cover, 0.68, 6.08, 3.45, 0.5, [[("github.com/Sandeep0745/LabelTwin", {"link": REPO, "bold": True, "color": NAVY, "size": 11.5})],
                                   [("Evidence index: docs/EVIDENCE.md", {"link": EVIDENCE, "color": BLUE, "size": 10.5})]], 11)  # fmt: skip
picture(cover, "qr_repo.png", 4.22, 5.2, 0.98, 1.4, border=False)
text(cover, 4.2, 6.42, 1.0, 0.2, "repository", 8, color=GREY, align=PP_ALIGN.CENTER)
METRICS = [("100%", "affected labels found", "262/262 · frozen 20-change benchmark, team key", BLUE), ("99.5%", "seeded defects blocked", "191/192 · 0 of 54 false blocks, team faults", BLUE),
           ("62.3%", "less task time", "38.5 → 14.5 min · 1 study, 4 testers", GREEN), ("8,000", "label variants scale-tested", "1,000 cloned SKUs · impact ≤ 13.3 s", TEAL)]  # fmt: skip
for i, (big, label, small, color) in enumerate(METRICS):
    x = 5.45 + i * 1.88
    box(cover, x, 2.52, 1.8, 1.5, TINT[color], None, radius=0.1)
    text(cover, x + 0.1, 2.56, 1.65, 0.55, big, 30, bold=True, color=color)
    text(cover, x + 0.1, 3.13, 1.65, 0.45, label, 12, bold=True)
    text(cover, x + 0.1, 3.56, 1.65, 0.42, small, 9.5, color=GREY)
# one change propagating across markets, languages and pack levels (CE-08, held-out event)
box(cover, 5.45, 4.15, 7.38, 2.45, SOFT, LINE, radius=0.1)
text(cover, 5.6, 4.2, 7.1, 0.28, [[("One change: ", {"bold": True}), ("“All catheters are now sterilised by radiation instead of ethylene oxide”", {"italic": True})]], 11.5)
COLS = ["US\npouch", "US\nbox", "EN\npouch", "EN\nbox", "DE\npouch", "DE\nbox", "FR\npouch", "FR\nbox"]
for c, name in enumerate(COLS):
    text(cover, 7.05 + c * 0.55, 4.5, 0.55, 0.38, name, 8.5, color=GREY, align=PP_ALIGN.CENTER)
for r, sku in enumerate(["15 cm · 1-lumen", "15 cm · 3-lumen", "20 cm · 1-lumen", "20 cm · 3-lumen"]):
    text(cover, 5.6, 4.95 + r * 0.34, 1.45, 0.28, sku, 9.5)
    for c in range(8):
        hit = c >= 2
        box(cover, 7.12 + c * 0.55, 4.95 + r * 0.34, 0.42, 0.27, TEAL if hit else rgb("D5DDE5"), None, radius=0.04)
text(cover, 11.55, 4.92, 1.3, 1.6, [[("24 of 32", {"bold": True, "size": 17, "color": TEAL})], "EU labels redrawn in 3 languages", [("US art: no encoded US rule uses the method; RA reviews US IFU and UDI-DI", {"color": GREY, "size": 8.5})]], 10)

# ================================================================ 2  problem

s = new(0, "One product change creates a chain of global labeling risks",
        "18-stage lifecycle · where misses happen · automation opportunity matrix with root causes and FMEA risk",
        "Sources: Case Study 4 brief; openFDA to 3 Dec 2026 (docs/reviews/2026-12-06-openfda-recheck.md). RPN = severity × occurrence × detection: team estimates; targets are design goals.",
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
for i, (color, label) in enumerate([(TEAL, "11 automated"), (BLUE, "3 AI-assisted"), (GREEN, "2 human sign-off"), (GREY, "1 simulated"), (AMBER, "1 roadmap")]):
    dot(s, 0.45 + (i % 3) * 1.45, 3.97 + (i // 3) * 0.17, 0.12, color)
    text(s, 0.6 + (i % 3) * 1.45, 3.9 + (i // 3) * 0.17, 1.3, 0.2, label, 9)
text(s, 3.38, 4.05, 1.45, 0.2, "red ring = high miss risk", 9, color=RED)
card(s, 5.0, 1.7, 5.15, 2.6, "Example: EO → radiation sterilisation", RED)
CHAIN = [("1 fact", "sterilisation method changes"), ("24 labels", "3 languages · pouch and box"), ("2 symbols", "STERILE EO → STERILE R"),
         ("3 texts", "new wording, RA approval"), ("1 IFU", "sterile-barrier section")]  # fmt: skip
for i, (big, what) in enumerate(CHAIN):
    x = 5.13 + i * 1.0
    box(s, x, 2.12, 0.92, 1.25, WHITE, LINE, radius=0.08)
    text(s, x + 0.04, 2.17, 0.84, 0.35, big, 13, bold=True, color=RED, align=PP_ALIGN.CENTER)
    text(s, x + 0.04, 2.55, 0.84, 0.78, what, 9.5, align=PP_ALIGN.CENTER)
text(s, 5.15, 3.47, 4.9, 0.78,
     [[("If one pouch keeps the old method: ", {"bold": True}), ("wrong sterility information at the point of care, a recall or hold, scrapped stock and rework.", {})]], 11.5)  # fmt: skip
card(s, 10.3, 1.7, 2.7, 2.6, "Why it matters", RED, tint=True)
text(s, 10.45, 2.05, 2.45, 0.6, "1,550", 36, bold=True, color=RED)
text(s, 10.45, 2.7, 2.45, 1.55, "FDA device recall events with a labeling root cause (openFDA, 5 labeling categories). Old-label search cannot find a warning no label carries yet.", 11)
card(s, 0.3, 4.45, 9.0, 2.6, "Automation opportunity matrix")
table(s, 0.42, 4.82, [1.85, 1.55, 1.45, 2.15, 1.0, 0.75],
      [["Manual activity", "Root cause", "Technology", "VariantSafe control", "RPN → target", "Status"],
       ["Find affected labels", "manual search", "rules engine", "recompile every variant", "336 → 48", "built"],
       ["Add new obligations", "old-vs-new compare", "rules engine", "UNMET detection", "360 → 54", "built"],
       ["Write and translate text", "copy and paste", "GenAI + read-back", "approved phrases, AI drafts", "192 → 48", "built"],
       ["Redline and proofread", "eyes on every label", "OCR · vision · decode", "read-back of PDF and barcode", "216 → 18", "built"],
       ["Approve and release", "manual file handling", "signatures, hashing", "RA + QA sign one file hash", "120 → 16", "built"],
       ["Check the line", "visual inspection", "computer vision", "line check vs approved art", "224 → 32", "simulated"]], 10.5, 0.3,
      colors={(6, 5): AMBER} | {(r, 5): GREEN for r in range(1, 6)})  # fmt: skip
card(s, 9.45, 4.45, 3.55, 2.6, "The 10 pain points of the brief", TEAL)
PAINS = ["manual process", "regulatory updates", "symbol management", "many sources of truth", "expertise dependency",
         "manual redlining", "repetitive review", "traceability", "variant explosion", "human error"]  # fmt: skip
for i, pain in enumerate(PAINS):
    x, y = 9.58 + (i // 5) * 1.72, 4.85 + (i % 5) * 0.42
    dot(s, x, y + 0.03, 0.26, TEAL, str(i + 1), 9)
    text(s, x + 0.3, y + 0.02, 1.42, 0.3, pain, 10.5)

# ================================================================ 3  four pillars

s = new(1, "Four intelligence pillars. One connected labeling platform",
        "All 8 stakeholders served · how it differs from today's workflow · the brief's 10 suggested approaches and their real status",
        "BUILT = in the application with tests · SIMULATED = simulated input (photos, line) · RULES = rule-based, no trained model · generic workflows, not commercial products.",
        [("BUILT", TEAL), ("SIMULATED", AMBER)], 3)  # fmt: skip
PILLARS = [
    ("Regulatory intelligence", TEAL, ["Daily regulation watch", "Obligation compiler", "Change-impact engine", "New UDI-DI warning", "Change Forecast"], "Regulatory Affairs · Product owner"),
    ("Intelligent label design", BLUE, ["GenAI wording + read-back", "AI layout with repair", "Translation checks", "Voice / typed requests", "Approved phrase library"], "Labeling engineer · Clinical teams"),
    ("Automated verification", NAVY, ["PDF text and visibility", "OCR in EN / DE / FR", "Artwork compare", "Symbol finder", "Barcode decode, 3-way UDI"], "Quality · Supply chain · Manufacturing"),
    ("Governed release", GREEN, ["RA + QA approval", "Role-based access", "Ed25519 signatures", "Release gate", "Audit ledger + change order"], "QA · RA · IT and digital"),
]  # fmt: skip
for i, (name, color, items, who) in enumerate(PILLARS):
    x = 0.3 + i * 3.2
    box(s, x, 1.72, 3.05, 3.1, WHITE, color, radius=0.12, width=1.75)
    box(s, x, 1.72, 3.05, 0.52, color, None, radius=0.12)
    text(s, x + 0.12, 1.78, 2.85, 0.42, name, 15, bold=True, color=WHITE, anchor=MSO_ANCHOR.MIDDLE)
    for j, it in enumerate(items):
        dot(s, x + 0.18, 2.43 + j * 0.37, 0.12, color)
        text(s, x + 0.36, 2.34 + j * 0.37, 2.6, 0.3, it, 13)
    text(s, x + 0.14, 4.3, 2.8, 0.45, [[("Serves: ", {"bold": True, "color": color}), (who, {})]], 11)
card(s, 0.3, 4.98, 6.6, 2.07, "How it differs from today's workflow")
DIFF = [("Find every label a change affects", "partly", "existing text", "yes"), ("Name obligations no label carries yet", "by chance", "no", "yes"),
        ("Generate revised artwork", "by hand", "no", "yes"), ("Trace each element to its clause", "spreadsheets", "no", "yes"),
        ("Release only signed, checked files", "manual", "no", "yes, 2 signatures")]  # fmt: skip
rows = [["Capability", "Manual", "Where-used", "VariantSafe"]] + [list(d) for d in DIFF]
table(s, 0.42, 5.33, [2.85, 1.0, 1.15, 1.45], rows, 10.5, 0.28, colors={(r, 3): GREEN for r in range(1, 6)} | {(r, 2): GREY for r in range(1, 6)} | {(r, 1): GREY for r in range(1, 6)})
card(s, 7.05, 4.98, 5.95, 2.07, "The brief's 10 suggested approaches")
APPROACHES = [("GenAI authoring", "built"), ("AI compliance checker", "built"), ("Change impact engine", "built"), ("Vision artwork check", "built"),
              ("Regulatory bot", "built"), ("Translation validation", "built"), ("Voice / prompt to label", "built"), ("Predictive quality", "rules"),
              ("AR verification", "simulated"), ("Agentic ecosystem", "built")]  # fmt: skip
for i, (name, status) in enumerate(APPROACHES):
    x, y = 7.18 + (i % 2) * 2.92, 5.36 + (i // 2) * 0.33
    color = GREEN if status == "built" else AMBER
    pill(s, x, y + 0.03, 0.82, status.upper(), color, 8)
    text(s, x + 0.88, y, 1.98, 0.3, f"{i + 1}  {name}", 11)

# ================================================================ 4  end to end

s = new(1, "From a product change to a governed label release",
        "One real run in the application: “All catheters are now sterilised by radiation instead of ethylene oxide”",
        "One recorded API run, test database and test accounts (sign-offs not a human review): artifacts/e2e/20261210-000359/record.json; tests/integration/test_e2e_radiation_record.py.",
        [("APPLICATION OUTPUT", GREEN), ("IMPLEMENTED", TEAL)], 4)  # fmt: skip
FLOW = ["Say the change", "Find labels", "Detect gaps", "Draft wording + art", "Verify", "RA + QA sign", "Release gate", "Audit + change order"]
for i, f in enumerate(FLOW):
    x = 0.3 + i * 1.595
    human = i == 5
    write(box(s, x, 1.68, 1.5, 0.42, WHITE if human else TEAL, GREEN if human else None, width=1.75), [f"{i + 1}  {f}"], 11,
          GREEN if human else WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0.02)  # fmt: skip
card(s, 0.3, 2.25, 3.55, 4.8, "1-3  Say it, see the impact")
picture(s, "shot_sentence.png", 0.42, 2.62, 3.3, 1.9, jpeg=True)
picture(s, "shot_agent_run.jpg", 0.42, 4.6, 3.3, 1.72, jpeg=True)
text(s, 0.45, 6.38, 3.3, 0.62, [[("24 of 32 labels", {"bold": True, "color": TEAL}), (" must change; new wording is needed, so the run stops for an RA.", {})]], 11.5)
card(s, 4.0, 2.25, 5.6, 4.8, "4-5  Before and after, drawn and checked")
text(s, 4.15, 2.6, 2.6, 0.25, "Before: approved, EO", 11.5, bold=True, color=GREY)
bx, by, bw, bh = picture(s, "label_eo_de_before.png", 4.15, 2.88, 2.6, 1.85)
box(s, bx + 0.03 * bw, by + 0.19 * bh, 0.82 * bw, 0.075 * bh, None, RED, MSO_SHAPE.RECTANGLE, width=2)
text(s, 6.85, 2.6, 2.6, 0.25, "After: released, radiation", 11.5, bold=True, color=GREEN)
ax, ay, aw, ah = picture(s, "e2e_after_de.png", 6.85, 2.88, 2.6, 1.85)
box(s, ax + 0.03 * aw, ay + 0.19 * ah, 0.82 * aw, 0.075 * ah, None, GREEN, MSO_SHAPE.RECTANGLE, width=2)
table(s, 4.15, 4.85, [1.5, 3.8],
      [["What changed", "On the German pouch"],
       ["Symbol", "STERILE EO → STERILE R"],
       ["Text", "“mit Ethylenoxid” → “durch Bestrahlung”"],
       ["Rule and clause", "EU-STERILE-INDICATION · MDR Annex I 23.2(l)"],
       ["Also reported", "IFU section (EU + US) · UDI-DI: RA decides, 8 packs"]], 11, 0.38)  # fmt: skip
card(s, 9.75, 2.25, 3.25, 4.8, "6-8  Same run: signed, released")
RUN = [("Change", "chg-20261210-abb736a1"), ("Wording", "commit refused until RA approved EN/DE/FR"), ("Revision", "rev-515f3c0481"),
       ("File hash", "sha256:0750136c…"), ("RA signed", "00:03:54 UTC · Ed25519 valid"), ("QA signed", "00:03:55 UTC · same hash"),
       ("Refused", "stale hash · RA at QA step"), ("Change order", "eco-20261210-abb736a1"), ("Audit", "10 events · chain verified")]  # fmt: skip
for i, (a, b) in enumerate(RUN):
    y = 2.62 + i * 0.42
    text(s, 9.87, y, 1.05, 0.4, a, 10, bold=True, color=NAVY)
    text(s, 10.9, y, 2.05, 0.4, b, 9.5)
pill(s, 9.9, 6.45, 1.3, "RELEASED", GREEN, 10, 0.27)
text(s, 11.25, 6.43, 1.7, 0.4, "10 Dec 2026", 10)

# ================================================================ 5  AI design

s = new(1, "AI designs. Deterministic checks verify. Humans authorise",
        "The layout loop on a real wish · five agents in a fixed order · live Gemini 2.5 Flash results, misses included",
        "artifacts/evaluation/20261210-001315-everyday-layouts-LIVE (prompt v4, 10 Dec). Wishes by an outside student, read by the developer first: not blind. 6 pt minimum = prototype design rule.",
        [("BUILT", TEAL), ("MEASURED", GREEN)], 5)  # fmt: skip
LOOP = [("Wish", "“Bring lot and use-by closer; barcode bottom right”", NAVY), ("AI proposes", "a layout as data, not pixels", BLUE),
        ("Checks refuse", "“does not fit the pouch at 6 pt”", RED), ("AI repairs", "reasons and sizes go back; max 3 tries", BLUE),
        ("Checks pass", "nothing missing, pairs together, barcode clear", GREEN), ("Human picks", "an engineer chooses; RA and QA sign", GREEN)]  # fmt: skip
for i, (head_, body, color) in enumerate(LOOP):
    x = 0.3 + i * 2.13
    box(s, x, 1.7, 1.98, 0.95, TINT[color], None, radius=0.1)
    text(s, x + 0.1, 1.73, 1.8, 0.3, head_, 13, bold=True, color=color)
    text(s, x + 0.1, 2.03, 1.82, 0.6, body, 10.5)
    if i < 5:
        arrow(s, x + 1.99, 2.05, 0.13, 0.22)
card(s, 0.3, 2.8, 6.45, 2.65, "The same pouch: standard layout vs AI after one refusal")
text(s, 0.45, 3.15, 3.0, 0.25, "Standard: wish not met", 11.5, bold=True, color=GREY)
picture(s, "layout_standard.png", 0.45, 3.42, 3.0, 1.95)
text(s, 3.6, 3.15, 3.0, 0.25, "AI, try 2: passes every check", 11.5, bold=True, color=GREEN)
picture(s, "layout_c1_ai.png", 3.6, 3.42, 3.0, 1.95)
card(s, 6.9, 2.8, 6.1, 2.65, "Wishes met, of 10 written by an outside student", BLUE)
bar_chart(s, 7.0, 3.12, 5.9, 1.9, ["Fixed search, no AI", "Standard layout", "AI, first try", "AI after repairs"],
          [("wishes met", [2, 4, 2, 7], BLUE, ["2", "4", "2", "7 of 10"])], legend=False, size=11.5, gap=40, vmax=10)  # fmt: skip
text(s, 7.05, 5.02, 5.85, 0.4, "Completed run, prompt v4 (10 Dec); v3 also 7/10. Target 8 not met: C1, C3, C9 missed. 10 of 10 accepted layouts kept every required element and passed a second check.", 10, color=GREY)
card(s, 0.3, 5.6, 9.15, 1.45, "Five agents, fixed order. None can approve, sign or release")
AGENTS = [("Impact", "AI + fixed reader", BLUE), ("Writer", "AI + checks", BLUE), ("Designer", "AI + checks", BLUE), ("Checker", "rules only", NAVY), ("Audit", "code only", NAVY)]
for i, (name, kind, color) in enumerate(AGENTS):
    x = 0.45 + i * 1.8
    box(s, x, 5.98, 1.65, 0.95, WHITE, color, radius=0.08, width=1.5)
    text(s, x + 0.08, 6.02, 1.5, 0.35, name, 14, bold=True, color=color)
    text(s, x + 0.08, 6.4, 1.5, 0.45, kind, 11.5)
    if i < 4:
        arrow(s, x + 1.66, 6.34, 0.13, 0.2)
card(s, 9.6, 5.6, 3.4, 1.45, "It understands plain words", GREEN)
text(s, 9.75, 5.95, 3.2, 1.1, [[("20/20", {"bold": True, "color": GREEN, "size": 16}), ("  requests → right label", {})],
                              [("10/10", {"bold": True, "color": GREEN, "size": 16}), ("  sentences → right change", {})],
                              [("0", {"bold": True, "color": GREEN, "size": 16}), ("  wrong answers without warning", {})]], 11.5)  # fmt: skip

# ================================================================ 6  architecture

s = new(2, "A governed architecture: AI advises, a deterministic core decides",
        "Six layers · solid = implemented, dashed = planned · fail-closed release within the encoded and tested rule scope",
        "React + TypeScript · FastAPI · SQLAlchemy (SQLite / PostgreSQL) · PyMuPDF · zxing-cpp · Tesseract · Gemini 2.5 Flash (optional) · Docker (local). Core runs with AI off.",
        [("IMPLEMENTED", TEAL), ("PLANNED", GREY)], 6)  # fmt: skip
LAYERS = [
    ("1 INPUTS", GREY, [("PLM / ERP files", 0), ("PLM / ERP live link", 1), ("Regulatory sources", 0), ("Plain-language requests", 0), ("Uploaded artwork", 0)]),
    ("2 VERSIONED DATA", BLUE, [("Product facts", 0), ("Rules + versions", 0), ("Source provenance", 0), ("Regulation watch", 0), ("Label revisions", 0)]),
    ("3 AI (ADVISORY)", AMBER, [("Understand requests", 0), ("Write wording", 0), ("Propose layouts", 0), ("Translate, read back", 0), ("Repair after refusal", 0)]),
    ("4 DETERMINISTIC CORE", TEAL, [("Obligation compiler", 0), ("Closure", 0), ("Change impact", 0), ("UDI checks", 0), ("Vision + artwork checks", 0)]),
    ("5 GOVERNANCE", GREEN, [("RA review", 0), ("QA review", 0), ("Signatures", 0), ("Release gate", 0), ("Audit ledger", 0)]),
    ("6 OUTPUTS", NAVY, [("Print-ready PDF", 0), ("Change order", 0), ("Evidence pack", 0), ("Line check", 0), ("MES link", 1)]),
]  # fmt: skip
for c, (name, color, items) in enumerate(LAYERS):
    x = 0.3 + c * 2.13
    box(s, x, 1.7, 1.95, 3.55, TINT[color], None, radius=0.1)
    text(s, x, 1.75, 1.95, 0.28, name, 11.5, bold=True, color=color, align=PP_ALIGN.CENTER)
    for i, (it, planned) in enumerate(items):
        y = 2.1 + i * 0.62
        write(box(s, x + 0.1, y, 1.75, 0.5, WHITE, color, dash=bool(planned), width=1.25), [it], 11.5, GREY if planned else NAVY,
              planned == 0, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)  # fmt: skip
    if c < 5:
        arrow(s, x + 1.96, 3.3, 0.16, 0.26, RED if c == 2 else NAVY)
text(s, 4.55, 5.3, 4.2, 0.28, "AI output enters the core only as proposals that the core checks", 10.5, bold=True, color=AMBER, align=PP_ALIGN.CENTER)
text(s, 8.8, 5.3, 4.2, 0.28, "Only people cross this line: RA and QA sign", 10.5, bold=True, color=GREEN, align=PP_ALIGN.CENTER)
card(s, 0.3, 5.62, 8.0, 1.43, "Closure · F facts, R rules, v variant, A(v) printed elements")
FORM = [("O(v) = Compile(F,R,v)", "required elements"), ("UNMET = O(v) − A(v)", "missing"), ("ORPHAN = A(v) − O(v)", "not justified"), ("same key, other value", "VALUE DRIFT"), ("fact missing", "UNKNOWN: blocks")]
for i, (f, tag) in enumerate(FORM):
    write(box(s, 0.42 + i * 1.57, 5.98, 1.5, 0.95, NAVY, radius=0.08), [[(f, {"size": 11})], [(tag, {"color": rgb("8FE3E8"), "bold": True, "size": 10.5})]], 11, WHITE,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, margin=0.05)  # fmt: skip
card(s, 8.45, 5.62, 4.55, 1.43, "Why it finds what search cannot", RED)
text(s, 8.6, 5.97, 4.3, 1.05, "Where-used searches old labels for the changed field. UNMET starts from what the rules require, so a warning or symbol no label carries yet is still found: 4 of 4 here, 0 of 4 by search.", 11.5)

# ================================================================ 7  traceability

s = new(2, "Every label element has a complete evidence chain",
        "A genuine trace from the application · a fault it blocks · checks beyond the label",
        "Trace of rev-59dd0f48bf (docs/deck/assets/trace_*.json). Rule from FDA guidance (non-binding). Own symbol drawings, not licensed ISO 15223-1 art; photos simulated (artifacts/symbol_detection, 8 labels).",
        [("APPLICATION OUTPUT", GREEN), ("SIMULATED PHOTO", AMBER)], 7)  # fmt: skip
card(s, 0.3, 1.7, 7.3, 5.35, "Click a label element: “Why am I here?”", GREEN)
CHAIN = [("Clause", "FDA MR guidance (Oct 2023), MR Conditional, p.19-20"), ("Rule", "US-MR-CONDITIONAL-DEMO@1.0"), ("Fact", "mri_safety = MR Conditional"),
         ("Element", "MR_CONDITIONS_STATEMENT (blocking)"), ("Artwork", "revision rev-59dd0f48bf, file sha256:40f6a643…"), ("Verified", "text read back from the PDF, barcode decoded"),
         ("Approved", "RA and QA, 22 Nov 2026 08:55 UTC, same file hash"), ("Released", "state RELEASED through the release gate"), ("Logged", "change order eco-20261122-32636773 + audit chain")]  # fmt: skip
for i, (a, b) in enumerate(CHAIN):
    y = 2.08 + i * 0.54
    dot(s, 0.48, y + 0.06, 0.34, GREEN, str(i + 1), 11)
    if i < 8:
        box(s, 0.635, y + 0.4, 0.03, 0.2, GREEN, shape=MSO_SHAPE.RECTANGLE)
    text(s, 0.95, y + 0.06, 1.1, 0.32, a, 13, bold=True, color=GREEN)
    text(s, 2.05, y + 0.06, 5.45, 0.32, b, 12.5)
card(s, 7.75, 1.7, 5.25, 2.35, "Controlled test: one corrupted barcode digit", RED)
table(s, 7.87, 2.07, [0.45, 2.6, 1.95],
      [["", "Artwork (same run as slide 4)", "Blocking findings"],
       ["A", "released label, as signed", "none"],
       ["B", "identical copy, one wrong check digit", "UDI_INVALID only"],
       ["C", "original after the test", "still RELEASED"]], 10.5, 0.33, colors={(2, 2): RED, (3, 2): GREEN})  # fmt: skip
text(s, 7.9, 3.45, 5.0, 0.55, "Copies live in a sandbox: they can never be signed or released. The single changed digit is enough to block.", 10.5, color=GREY)
card(s, 7.75, 4.18, 5.25, 2.87, "Checks beyond the label", BLUE)
BEYOND = [("IFU twin · 22/22", "sections hit by a change, EU and US"), ("UDI-DI check · 22/22", "Annex VI C 3.9; unclear → RA review"), ("PLM ≠ ERP → HOLD", "20 vs 25 cm: 8 labels held, no winner"),
          ("Barcode", "decoded, matched 3 ways"), ("Symbol finder · 26/26", "turned 8°: 11 → 26 with deskew"), ("Regulation watch", "MDR 23.2 change → RA alert, no auto-activation")]  # fmt: skip
for i, (a, b) in enumerate(BEYOND):
    x, y = 7.88 + (i % 2) * 2.56, 4.55 + (i // 2) * 0.82
    box(s, x, y, 2.46, 0.72, WHITE, LINE, radius=0.08)
    text(s, x + 0.08, y + 0.04, 2.3, 0.3, a, 12, bold=True, color=BLUE)
    text(s, x + 0.08, y + 0.34, 2.33, 0.36, b, 10.5)

# ================================================================ 8  accuracy

s = new(3, "Measured accuracy across change-impact and label-defect scenarios",
        "Held-out benchmark, frozen before scoring · each result labelled by who wrote its answer",
        "Run 20261122-ccbe61b (22 Nov 2026): 20 events, 246 label files, one synthetic family. Re-check: uv run python scripts/verify_claims.py (docs/EVIDENCE.md).",
        [("HELD-OUT BENCHMARK", BLUE), ("OUTSIDE PEOPLE", GREEN)], 8)  # fmt: skip
card(s, 0.3, 1.7, 7.0, 5.35, "VariantSafe vs today's automated methods (same inputs)", BLUE)
bar_chart(s, 0.4, 2.0, 6.85, 4.25,
          ["Affected labels found", "Existing elements found", "New elements named", "Seeded defects blocked", "Correct labels passed"],
          [("VariantSafe", [1.0, 1.0, 1.0, 191 / 192, 1.0], NAVY, ["262/262 · 100%", "352/352 · 100%", "4/4 · 100%", "191/192 · 99.5%", "54/54 · 100%"]),
           ("Where-used search / artwork compare", [226 / 262, 276 / 352, 0.0, 157 / 192, 24 / 54], rgb("D9A23A"), ["226/262 · 86%", "276/352 · 78%", "0/4 · 0%", "157/192 · 82%", "24/54 · 44%"])],
          size=11, gap=35, overlap=-5, vmax=1.42)  # fmt: skip
text(s, 0.45, 6.3, 6.85, 0.75, [[("Defects: ", {"bold": True}), ("TP 191 · FN 1 · TN 54 · FP 0 → precision 100%, recall 99.5%, specificity 100%, F1 99.7%. ", {}),
     ("Impact: ", {"bold": True}), ("262 found, 0 extra, 0 missed. ", {}),
     ("Artwork compare flags any change, so 30 correct, legitimately changed labels were flagged. A later run after a fix gave 192/192 (6 Dec); the frozen result stays 191/192.", {"color": GREY})]], 9.5)  # fmt: skip
card(s, 7.45, 1.7, 5.55, 3.62, "Five kinds of evidence", TEAL)
table(s, 7.57, 2.07, [2.1, 1.35, 1.85],
      [["Evidence", "Result", "Who set the answer"],
       ["Frozen benchmark", "above", "team, frozen first"],
       ["Outside readers", "23/32 faults found", "4 people; team-made faults"],
       ["Same faults, VariantSafe", "7 + 1 to review / 8", "team-made faults"],
       ["Outside test cases", "not done yet", "kit ready"],
       ["RA review", "5 accept · 13 change", "outside reviewer"],
       ["Regression tests", f"{TESTS} passed", "automated"]], 10.5, 0.42, colors={(4, 1): RED})  # fmt: skip
card(s, 7.45, 5.45, 5.55, 1.6, "Stated plainly", RED, tint=True)
text(s, 7.6, 5.8, 5.3, 1.25, "The answer keys, fault injector and checker share one author. Freezing and hashing show no tuning after the fact, not that the key is right. Next: an outsider writes the key for 10 changes.", 11.5)

# ================================================================ 9  business impact

s = new(4, "62.3% less task time. Fewer missed labels. Scalable automation",
        "Timed whole-task study, 4 testers, crossed design · scale test · cost model (assumptions labelled)",
        "docs/timing-study-v2/RESULTS-REPORT.md (4 testers; facilitator not recorded) · artifacts/scale · artifacts/cost_model (excludes AI, hosting, integration, validation).",
        [("MEASURED", GREEN), ("MODELLED", AMBER)], 9)  # fmt: skip
card(s, 0.3, 1.7, 4.4, 3.2, "Median time per 24-label task", GREEN)
bar_chart(s, 0.4, 2.05, 4.2, 1.8, ["By hand", "VariantSafe"], [("minutes", [38.5, 14.5], GREEN, ["38.5 min", "14.5 min"])], legend=False, size=13, gap=30, vmax=52)
text(s, 0.45, 3.9, 4.15, 0.95, [[("24 min saved per task · 2.66× faster", {"bold": True, "color": GREEN, "size": 14})], "All 4 testers were faster with VariantSafe."], 12)
TILES = [("26 → 1", "labels missed in total (−96.2%)"), ("0/4 → 3/4", "sessions with no error"), ("42.5 → 81.25", "usability score (SUS, median)"), ("3 → 5", "confidence (1-5, median)")]
for i, (big, what) in enumerate(TILES):
    x, y = 4.85 + (i % 2) * 2.0, 1.7 + (i // 2) * 1.62
    box(s, x, y, 1.9, 1.5, TINT[GREEN], None, radius=0.1)
    text(s, x + 0.1, y + 0.15, 1.75, 0.55, big, 21, bold=True, color=GREEN)
    text(s, x + 0.1, y + 0.75, 1.72, 0.7, what, 11.5)
card(s, 8.95, 1.7, 4.05, 3.2, "Scale: one family cloned to 1,000 SKUs", TEAL)
data = CategoryChartData()
data.categories = ["32", "320", "1,600", "3,200", "8,000"]
data.add_series("median seconds", (0.04, 0.85, 4.64, 5.38, 12.88))
ch = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(9.0), Inches(2.02), Inches(3.95), Inches(2.1), data).chart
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
text(s, 9.1, 4.1, 3.85, 0.78, "Label variants vs median seconds to find every affected label. Max 13.3 s, 143 MB at 8,000; counts exact at every size.", 10.5)
card(s, 0.3, 5.05, 7.45, 2.0, "Annual labor cost (modelled, not measured)", AMBER)
table(s, 0.42, 5.42, [1.2, 1.1, 2.6, 2.25],
      [["Scenario", "Time saved", "People cost a year", "Saving"],
       ["Low", "62.5%", "₹0.51 lakh → ₹0.19 lakh", "₹0.32 lakh"],
       ["Base", "76.1%", "₹3.35 lakh → ₹0.80 lakh", "₹2.55 lakh"],
       ["High", "86.1%", "₹17.3 lakh → ₹2.40 lakh", "₹14.9 lakh"]], 11, 0.38, colors={(2, 3): GREEN})  # fmt: skip
card(s, 7.9, 5.05, 5.1, 2.0, "Sustainability and safety (expected, not measured)", GREEN)
text(s, 8.05, 5.42, 4.85, 1.6, ["Fewer wrong labels reaching print: fewer reprints, less rework, less scrapped and obsolete stock.",
                               "Unknown or conflicting data blocks release instead of guessing.", "Measured inputs in the model: step times above; assumed: redraw and approval minutes."], 11, space=4)  # fmt: skip

# ================================================================ 10  readiness and roadmap

s = new(4, "From working prototype to industrial deployment",
        "Regulatory readiness · outside review and our response · a gated roadmap",
        "docs/reviews/2026-12-10-raghav-sharma-ra-review(-response).md · data/curated_rules. A preliminary review, not a certification.",
        [("OUTSIDE REVIEW", GREEN), ("PLAN", AMBER)], 10)  # fmt: skip
card(s, 0.3, 1.7, 4.15, 3.0, "Regulatory scope today", TEAL)
table(s, 0.42, 2.05, [1.55, 2.35],
      [["Source", "Encoded"], ["US 21 CFR 801", "name, Rx only, UDI, date format"], ["EU MDR Annex I 23.2", "UDI, CE, lot, sterile, single use"],
       ["MDR Annex VI C 3.9", "new UDI-DI warning"], ["Reg. (EU) 2025/1234", "eIFU conditions"], ["Rules", "10 active · 14 proposed"]], 11, 0.4)  # fmt: skip
card(s, 4.6, 1.7, 4.4, 3.0, "Outside RA review → our response", GREEN)
LADDER = [("25", "findings: 13 rule changes, 12 missing items", NAVY), ("7", "implemented in code, with tests", TEAL), ("3", "already met or disclosed in part", BLUE),
          ("0", "confirmed by the reviewer (packet ready, decisions blank)", AMBER), ("15", "still open (6 missing + 9 changes)", RED)]  # fmt: skip
for i, (n, what, color) in enumerate(LADDER):
    y = 2.07 + i * 0.5
    box(s, 4.73, y, 0.68, 0.42, color, radius=0.08)
    text(s, 4.73, y + 0.04, 0.68, 0.34, n, 15, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    text(s, 5.5, y + 0.06, 3.45, 0.34, what, 11.5)
card(s, 9.15, 1.7, 3.85, 3.0, "Scope notes", GREY)
text(s, 9.3, 2.05, 3.6, 2.6, ["One synthetic device family; demo accounts.", "PLM / ERP links: file-based or simulated.", "Line and photo checks: simulated (kit ready).", "UDI-DI: unclear cases go to RA review.",
                              "Cloud: Docker built and run locally, not hosted.", "AI and Greek wording: unreviewed drafts.", "Own symbol drawings, not licensed ISO art."], 11.5, space=3)  # fmt: skip
card(s, 0.3, 4.85, 9.6, 2.2, "Roadmap: each phase has a gate", NAVY)
PHASES = [("0-3 months", "Regulatory readiness", "RA confirms changes; outsider writes the key; licensed symbols", "≥ 90% agreement"),
          ("3-6 months", "Shadow pilot", "one real family, read-only PLM / ERP, beside today's process", "no label missed"),
          ("6-9 months", "Production pilot", "validated e-signatures, SSO, cloud, line cameras, MES", "QA accepts validation"),
          ("9-12 months", "Enterprise", "more families, markets, languages; security and scale", "cycle time, misses, cost")]  # fmt: skip
for i, (when, name, what, gate) in enumerate(PHASES):
    x = 0.42 + i * 2.37
    box(s, x, 5.2, 2.25, 1.78, WHITE, LINE, radius=0.08)
    text(s, x + 0.08, 5.22, 2.1, 0.25, when, 10.5, bold=True, color=TEAL)
    text(s, x + 0.08, 5.45, 2.1, 0.3, name, 13, bold=True)
    text(s, x + 0.08, 5.76, 2.12, 0.78, what, 10.5)
    text(s, x + 0.08, 6.56, 2.12, 0.4, [[("Gate: ", {"bold": True, "color": GREEN}), (gate, {"color": GREEN})]], 10.5)
box(s, 10.05, 4.85, 2.95, 2.2, NAVY, None, radius=0.1)
text(s, 10.17, 4.9, 2.78, 1.45, [[("Three demonstrated advantages", {"bold": True, "color": rgb("8FE3E8")})],
                                 [("1 ", {"bold": True}), ("Obligation-first impact: new elements 4/4 vs 0/4 by search", {})],
                                 [("2 ", {"bold": True}), ("AI designs, fixed checks verify: 0 accepted layouts fail", {})],
                                 [("3 ", {"bold": True}), ("Human-signed, traceable release", {})]], 10.5, color=WHITE, space=2)  # fmt: skip
box(s, 10.15, 6.38, 1.95, 0.6, WHITE, None, radius=0.08)
text(s, 10.22, 6.4, 1.85, 0.55, [[("Repository", {"link": REPO, "color": NAVY, "bold": True})], [("Evidence index", {"link": EVIDENCE, "color": NAVY, "bold": True})]], 11)
picture(s, "qr_evidence.png", 12.2, 6.33, 0.65, 0.65, border=False)

prs.save(str(OUT))
print(f"wrote {OUT} with {len(prs.slides)} slides")
