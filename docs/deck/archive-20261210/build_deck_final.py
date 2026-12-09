# ruff: noqa: E501  (slide text)
"""Build the final deck: docs/deck/VariantSafe_Final.pptx (10 slides, official TELIPORT Season 4 template).

Layout follows the Round 1 reference deck (stage bar, titled panels, status tags); content is the current
prototype. The builder first runs scripts/verify_claims.py and stops if any headline number differs from the
committed result file it comes from.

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
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE, MSO_SHAPE_TYPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
DECK = Path(__file__).resolve().parent
ASSETS = DECK / "assets"
OUT = DECK / "VariantSafe_Final.pptx"
TESTS = "1,135"  # full suite, 10 Dec 2026


def rgb(h: str) -> RGBColor:
    return RGBColor.from_string(h)


NAVY, TEAL, BLUE, GREEN, AMBER, RED, GREY, MIST, WHITE, LINE = (
    rgb("0F2A47"), rgb("00838A"), rgb("2A63A8"), rgb("1C7C43"), rgb("B7790F"), rgb("C0332B"),
    rgb("5B6773"), rgb("EEF4F8"), rgb("FFFFFF"), rgb("C9D6E2"),
)  # fmt: skip
FONT = "Calibri"

if subprocess.call([sys.executable, str(ROOT / "scripts" / "verify_claims.py")]) != 0:  # noqa: S603
    raise SystemExit("a published number differs from its file: deck not built")

prs = Presentation(str(DECK / "teliport-s4-template.pptx"))
cover, sample = prs.slides[0], prs.slides[1]
LOGOS = [
    (s.image.blob, (s.left, s.top, s.width, s.height), (s.crop_left, s.crop_top, s.crop_right, s.crop_bottom))
    for s in sample.shapes
    if s.shape_type == MSO_SHAPE_TYPE.PICTURE
]
TITLE_ONLY = next(x for x in prs.slide_layouts if x.name == "Title Only")
sld = prs.slides._sldIdLst  # remove the template's sample slide
second = list(sld)[1]
prs.part.drop_rel(second.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"))
sld.remove(second)


# ---------------------------------------------------------------- helpers


def box(slide: Any, x: float, y: float, w: float, h: float, fill: RGBColor | None = None, line: RGBColor | None = None,
        shape: Any = MSO_SHAPE.ROUNDED_RECTANGLE, dash: bool = False, radius: float = 0.06, width: float = 1.0) -> Any:  # fmt: skip
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = min(0.5, radius / min(w, h))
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
          align: Any = PP_ALIGN.LEFT, anchor: Any = MSO_ANCHOR.TOP, margin: float = 0.03, space: float = 0) -> Any:  # fmt: skip
    """`lines`: each item is a string, or a list of (text, {size, color, bold, italic}) runs."""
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


def text(slide: Any, x: float, y: float, w: float, h: float, lines: Any, size: float = 11, **kw: Any) -> Any:
    s = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    return write(s, [lines] if isinstance(lines, str) else lines, size, **kw)


def panel(slide: Any, x: float, y: float, w: float, h: float, head: str, color: RGBColor = TEAL, size: float = 13) -> None:
    box(slide, x, y, w, h, WHITE, color, dash=True, radius=0.1)
    text(slide, x + 0.12, y + 0.07, w - 0.24, 0.28, head, size, bold=True)


def pill(slide: Any, x: float, y: float, w: float, label: str, fill: RGBColor, size: float = 9, h: float = 0.23,
         fg: RGBColor = WHITE) -> None:  # fmt: skip
    write(box(slide, x, y, w, h, fill, radius=h / 2), [label], size, fg, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)


def table(slide: Any, x: float, y: float, widths: list[float], rows: list[list[Any]], size: float = 10, row_h: float = 0.27,
          head: RGBColor | None = None, colors: dict[tuple[int, int], RGBColor] | None = None) -> None:  # fmt: skip
    g = slide.shapes.add_table(len(rows), len(widths), Inches(x), Inches(y), Inches(sum(widths)), Inches(row_h * len(rows)))
    tbl = g.table
    tblPr = tbl._tbl.tblPr
    tblPr.set("bandRow", "0")
    tblPr.set("firstRow", "0")
    for i, w in enumerate(widths):
        tbl.columns[i].width = Inches(w)
    for r, row in enumerate(rows):
        tbl.rows[r].height = Inches(row_h)
        for c, value in enumerate(row):
            cell = tbl.cell(r, c)
            cell.fill.solid()
            cell.fill.fore_color.rgb = head if (r == 0 and head) else (MIST if r % 2 else WHITE)
            cell.margin_left = cell.margin_right = Inches(0.05)
            cell.margin_top = cell.margin_bottom = Inches(0.0)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            run = p.add_run()
            run.text = str(value)
            f = run.font
            f.name = FONT
            f.size = Pt(size)
            f.bold = r == 0 or c == 0
            f.color.rgb = (WHITE if head else TEAL) if r == 0 else (colors or {}).get((r, c), NAVY)


def picture(slide: Any, name: str, x: float, y: float, w: float, h: float, crop_bottom: float = 0.0) -> None:
    """The asset fitted inside the box, aspect kept; `crop_bottom` cuts that fraction off first."""
    im = Image.open(ASSETS / name).convert("RGB")
    if crop_bottom:
        im = im.crop((0, 0, im.width, int(im.height * (1 - crop_bottom))))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    buf.seek(0)
    k = min(w / im.width, h / im.height)
    pw, ph = im.width * k, im.height * k
    p = slide.shapes.add_picture(buf, Inches(x + (w - pw) / 2), Inches(y + (h - ph) / 2), Inches(pw), Inches(ph))
    p.line.color.rgb = LINE
    p.line.width = Pt(0.75)


STAGES = ["1 PROBLEM", "2 SOLUTION", "3 ARCHITECTURE", "4 VALIDATION", "5 DEPLOYMENT"]


def new(stage: int, heading: str, sub: str, source: str, tags: list[tuple[str, RGBColor]], number: int) -> Any:
    s = prs.slides.add_slide(TITLE_ONLY)
    for blob, pos, crop in LOGOS:
        p = s.shapes.add_picture(io.BytesIO(blob), *pos)
        p.crop_left, p.crop_top, p.crop_right, p.crop_bottom = crop
    for i, name in enumerate(STAGES):
        on = i == stage
        shape = box(s, 2.75 + i * 1.89, 0.16, 1.93, 0.4, NAVY if on else MIST, None if on else LINE,
                    MSO_SHAPE.PENTAGON if i == 0 else MSO_SHAPE.CHEVRON)  # fmt: skip
        write(shape, [name], 10, WHITE if on else GREY, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE, margin=0)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.35), Inches(0.82), Inches(12.65), Inches(0.46)
    t.text = heading
    tf = t.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = tf.margin_right = Inches(0.03)
    tf.margin_top = tf.margin_bottom = Inches(0)
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.LEFT
    for r in p.runs:
        r.font.name, r.font.size, r.font.bold = FONT, Pt(23), True
        r.font.color.rgb = NAVY
    text(s, 0.35, 1.28, 12.6, 0.25, sub, 12, color=TEAL)
    text(s, 0.35, 7.12, 8.3, 0.22, source, 8, color=GREY)
    x = 12.45
    for label, color in reversed(tags):
        w = 0.28 + 0.068 * len(label)
        x -= w + 0.08
        pill(s, x + 0.08, 7.11, w, label, color, 8, 0.22)
    pill(s, 12.62, 7.11, 0.36, str(number), NAVY, 9, 0.22)
    return s


# ---------------------------------------------------------------- 1 cover

for shape in list(cover.shapes):
    if shape.name in ("Title 1", "Subtitle 2") or shape.shape_type == MSO_SHAPE_TYPE.TEXT_BOX:
        shape._element.getparent().remove(shape._element)
text(cover, 1.5, 1.98, 10.33, 0.3, "Case Study No. 4 (HLS) · End-to-End Medical Device Labeling Automation Management", 15,
     bold=True, align=PP_ALIGN.CENTER)  # fmt: skip
box(cover, 0.35, 2.38, 12.63, 4.34, WHITE, TEAL, radius=0.12)
text(cover, 0.6, 2.5, 4.3, 0.75, [[("Variant", {"color": NAVY}), ("Safe", {"color": TEAL})]], 44, bold=True)
text(cover, 0.6, 3.27, 4.3, 0.3, "A compliance twin for every medical-device label", 14, color=TEAL, bold=True)
text(cover, 0.6, 3.67, 4.2, 1.15,
     "Say what changed. Every affected label is found, redrawn and checked from product facts and cited rules. "
     "People decide and sign.", 14)  # fmt: skip
text(cover, 0.6, 4.95, 4.2, 0.3, [[("Team Zenith", {"bold": True}), (" · IIIT Kottayam", {})]], 13)
GH = rgb("0B5CAD")
text(cover, 0.6, 5.24, 4.25, 0.26, [[("Sandeep Singh", {"bold": True}), (" (Team Leader) · ", {}),
     ("github.com/Sandeep0745", {"color": GH, "link": "https://github.com/Sandeep0745"})]], 11.5)  # fmt: skip
text(cover, 0.6, 5.48, 4.25, 0.26, [[("Pranjal Tyagi", {"bold": True}), (" · ", {}),
     ("github.com/Pranjaltyagi76", {"color": GH, "link": "https://github.com/Pranjaltyagi76"})]], 11.5)  # fmt: skip
write(box(cover, 0.6, 5.83, 4.2, 0.79, MIST, NAVY),
      [[("github.com/Sandeep0745/LabelTwin", {"bold": True, "size": 13})],
       "Source, evidence index and one-command claim check: docs/EVIDENCE.md"], 10, margin=0.12, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip
CARDS = [
    ("HELD-OUT BENCHMARK", BLUE, "262/262", "affected labels found", "where-used search: 226/262"),
    ("HELD-OUT BENCHMARK", BLUE, "191/192", "seeded label defects blocked", "0 of 54 correct labels blocked"),
    ("TIMED, 4 TESTERS", TEAL, "62%", "less time per label", "1.6 → 0.6 min, median"),
    ("SCALE TEST", TEAL, "1,000", "SKUs (8,000 labels)", "impact in ≤ 13.3 s on a laptop"),
    ("REGRESSION", NAVY, TESTS, "automated tests passed", "1 known gap pinned as a failure"),
    ("OUTSIDE REVIEW", GREEN, "18", "rules reviewed by an RA", "5 accepted, 13 to change"),
]
for i, (tag, color, big, label, small) in enumerate(CARDS):
    x, y = 5.05 + (i % 3) * 2.62, 2.5 + (i // 3) * 1.47
    box(cover, x, y, 2.5, 1.37, MIST, LINE)
    pill(cover, x + 0.12, y + 0.09, 1.55, tag, color, 8, 0.2)
    text(cover, x + 0.1, y + 0.3, 2.3, 0.45, big, 26, bold=True)
    text(cover, x + 0.1, y + 0.77, 2.35, 0.26, label, 11, bold=True)
    text(cover, x + 0.1, y + 1.04, 2.35, 0.24, small, 10, color=GREY)
PILLARS = [
    ("Regulatory intelligence", TEAL, "rules with clauses · law watch · forecast"),
    ("AI label design", BLUE, "wording · layout loop · plain-language change"),
    ("Verification", NAVY, "text, symbols, barcode, pictures"),
    ("Release governance", GREEN, "RA + QA signatures · audit ledger"),
]
for i, (name, color, what) in enumerate(PILLARS):
    x = 5.05 + i * 1.965
    box(cover, x, 5.5, 1.88, 1.12, WHITE, color, width=1.5)
    text(cover, x + 0.08, 5.57, 1.72, 0.48, name, 12, bold=True, color=color)
    text(cover, x + 0.08, 6.03, 1.72, 0.55, what, 10)

# ---------------------------------------------------------------- 2 problem

s = new(0, "One product change, dozens of labels: why labeling errors reach the field",
        "Process map · failure modes · automation opportunity · the ten pains the case study asks to address",
        "Sources: Case Study 4 brief; openFDA recall data to 3 Dec 2026 (docs/reviews). Risk numbers are team estimates, not FDA rates.",
        [("PUBLIC DATA", NAVY), ("TEAM ESTIMATE", AMBER)], 2)  # fmt: skip
panel(s, 0.3, 1.6, 5.65, 3.2, "18-step process: where VariantSafe acts")
STEPS = ["Product info", "Product study", "Markets", "Reg. assess", "Gap assess", "Find gaps", "Close gaps", "Content",
         "Redline", "Review", "RA / QA", "Revision", "Change order", "Doc control", "Final QC", "Release", "Line print", "Production"]  # fmt: skip
KIND = {4: BLUE, 8: BLUE, 10: BLUE, 11: GREEN, 15: GREEN, 17: GREY, 18: AMBER}
RISK = {4, 5, 6, 7, 9, 15}
for i, name in enumerate(STEPS):
    n = i + 1
    row, col = i // 6, i % 6
    x, y = 0.55 + col * 0.89, 2.02 + row * 0.7
    box(s, x + 0.17, y, 0.4, 0.4, KIND.get(n, TEAL), RED if n in RISK else None, MSO_SHAPE.OVAL, width=2.25)
    text(s, x + 0.17, y + 0.08, 0.4, 0.25, str(n), 11, color=WHITE, bold=True, align=PP_ALIGN.CENTER)
    text(s, x - 0.07, y + 0.41, 0.88, 0.22, name, 9, align=PP_ALIGN.CENTER)
for i, (color, label) in enumerate([(TEAL, "11 automated"), (BLUE, "3 AI-assisted"), (GREEN, "2 sign-off"), (GREY, "1 simulated"), (AMBER, "1 roadmap")]):
    box(s, 0.5 + i * 1.08, 4.32, 0.13, 0.13, color, shape=MSO_SHAPE.OVAL)
    text(s, 0.66 + i * 1.08, 4.26, 0.95, 0.22, label, 9)
text(s, 0.5, 4.52, 5.3, 0.22, "Red ring = hand-off where misses happen today (high miss risk).", 9, color=RED)

panel(s, 6.1, 1.6, 6.9, 3.2, "FMEA: failure → root cause → control → who decides", RED)
table(s, 6.2, 1.98, [1.75, 1.45, 1.8, 1.0, 0.7],
      [["Failure mode", "Root cause", "VariantSafe control", "Human", "RPN"],
       ["Change misses a label", "manual search", "recompile every variant", "RA confirms", 336],
       ["New obligation never added", "old-vs-new compare only", "UNMET detection", "RA accepts", 360],
       ["Stale content stays", "copy and paste", "ORPHAN detection", "RA resolves", 245],
       ["Barcode ≠ printed text", "UDI data re-keyed", "decode + match 3 ways", "QA reviews", 216],
       ["Pouch and carton differ", "released apart", "joint release + scan", "QA reviews", 224],
       ["Wrong revision released", "manual file handling", "signatures on file hash", "RA + QA sign", 120],
       ["Same UDI-DI after a change", "nobody checks", "MDR VI-C 3.9 check", "RA assigns", "new"]], 10, 0.3, head=NAVY)  # fmt: skip
text(s, 6.2, 4.45, 6.7, 0.25, "RPN = severity × occurrence × detection, team judgement on 1-10 scales.", 9, color=GREY)

panel(s, 0.3, 4.95, 9.35, 2.05, "Pains the solution must address (case study) → what answers each", TEAL)
PAINS = [("Manual process", "plain-language change → drafts"), ("Regulatory updates", "daily law watch + impact"),
         ("Symbol management", "rule-driven symbols, checked"), ("Multiple sources", "versioned facts, CONFLICT blocks"),
         ("Expertise dependency", "clause shown beside each part"), ("Manual redlining", "automatic redline + picture diff"),
         ("Repetitive review", "fixed checks, then people"), ("Traceability", "“Why am I here?” per element"),
         ("Variant explosion", "1,000-SKU scale test"), ("Human error", "no retyping; release gate")]  # fmt: skip
for i, (pain, answer) in enumerate(PAINS):
    x, y = 0.45 + (i % 5) * 1.83, 5.35 + (i // 5) * 0.8
    write(box(s, x, y, 1.76, 0.72, MIST, LINE), [[(f"{i + 1}  {pain}", {"bold": True, "size": 10})], answer], 9.5, margin=0.06)
panel(s, 9.8, 4.95, 3.2, 2.05, "Why it matters", RED)
text(s, 9.95, 5.32, 2.95, 0.5, "1,550", 28, bold=True, color=RED)
text(s, 9.95, 5.82, 2.95, 1.1,
     "FDA device recall events list a labeling cause. A search of old labels cannot find a warning that no label carries yet. "
     "Impact: recalls, holds, scrap and rework, patient risk.", 10)  # fmt: skip

# ---------------------------------------------------------------- 3 stakeholders and coverage

s = new(0, "Eight stakeholders, ten approaches: what works today",
        "Stakeholder pain → capability · all ten potential approaches of the case study, each with its honest status · seven evaluation criteria",
        "Sources: Case Study 4 brief; working application and tests in the repository.", [("BUILT", TEAL), ("SYNTHETIC DATA", GREY)], 3)  # fmt: skip
panel(s, 0.3, 1.6, 4.55, 4.55, "Stakeholder → what they get")
table(s, 0.4, 1.98, [1.25, 1.45, 1.65],
      [["Who", "Their question", "VariantSafe answers"],
       ["Regulatory Affairs", "Which labels does a change hit?", "impact + clause trace"],
       ["Quality Assurance", "Is this the approved file?", "signatures on one hash"],
       ["Labeling engineer", "Many variants, copy-paste", "drafts from approved wording"],
       ["Product owner", "Label work delays launch", "affected list in seconds"],
       ["Manufacturing", "Right artwork on the line?", "print-ready PDF + line check"],
       ["Supply chain", "Do barcodes match?", "3-way UDI match"],
       ["Clinical users", "Safety text missing?", "closure + visibility checks"],
       ["IT / digital", "Facts spread over systems", "one versioned fact store"]], 10, 0.43, head=NAVY)  # fmt: skip
panel(s, 5.0, 1.6, 8.0, 4.55, "The case study's ten potential approaches")
BUILT, PART = GREEN, AMBER
rows = [["#", "Approach", "What works today", "Status"],
        [1, "GenAI label authoring", "AI drafts and repairs missing wording; RA approves", "built"],
        [2, "AI compliance checker", "upload PDF or photo: each required part found, missing or different", "built · rules"],
        [3, "Smart change impact engine", "labels, markets, actions, IFU sections and UDI-DI", "built"],
        [4, "Computer-vision artwork check", "old vs new slider; symbol finder on pictures", "built · tested"],
        [5, "Regulatory intelligence bot", "daily eCFR / EU check; alerts name the labels", "built"],
        [6, "Translation validation", "EN / DE / FR checks, AI read-back; Greek draft", "built · drafts"],
        [7, "Voice / prompt to label", "speak or type; drafts wait for review", "built"],
        [8, "Predictive label quality", "Change Forecast: which labels fail if a rule changes (no ML)", "rules only"],
        [9, "AR label verification", "Live Scanner on a camera view; simulated photos", "simulated"],
        [10, "Agentic AI ecosystem", "five agents in a fixed order; none can sign or release", "built"]]  # fmt: skip
status_color = {r: (PART if rows[r][3] in ("rules only", "simulated") else BUILT) for r in range(1, 11)}
table(s, 5.1, 1.98, [0.35, 2.05, 4.3, 1.1], rows, 10, 0.37, head=NAVY, colors={(r, 3): c for r, c in status_color.items()})
text(s, 0.35, 6.25, 4.0, 0.25, "Evaluation criterion → where to look", 11, bold=True)
CRIT = [("Problem understanding", "2-3"), ("Regulatory awareness", "7, 10"), ("AI label design", "5"), ("AI / automation platform", "5-6"),
        ("End-to-end coverage", "4, 7"), ("Accuracy and validation", "8-9"), ("Traceability, audit", "6-7")]  # fmt: skip
for i, (name, where) in enumerate(CRIT):
    write(box(s, 0.3 + i * 1.815, 6.52, 1.75, 0.52, MIST, TEAL), [[(name, {"bold": True, "size": 10})], f"slide {where}"], 9.5,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip

# ---------------------------------------------------------------- 4 solution

s = new(1, "Where-used searches what exists. VariantSafe computes what must exist",
        "The same change, before and after · one real run in the application: “All catheters are now sterilised by radiation”",
        "Source: screens of the running application (practice run). 6 automated stages; people register, decide exceptions and sign.",
        [("IMPLEMENTED", TEAL), ("APPLICATION OUTPUT", GREEN)], 4)  # fmt: skip
panel(s, 0.3, 1.6, 12.7, 1.62, "Before and after")
BEFORE = ["Product or rule change", "Manual assessment", "Manual label search", "Gap assessment", "Artwork work", "Manual PDF compare", "RA review", "QA review", "Release"]
AFTER = ["Say the change", "Compile obligations", "Find affected labels", "Draft new artwork", "Read-back checks", "Decide exceptions", "RA + QA sign one hash", "Release gate", "Trace + audit"]
for i, (a, b) in enumerate(zip(BEFORE, AFTER, strict=True)):
    x = 0.45 + i * 1.39
    write(box(s, x, 1.97, 1.31, 0.46, MIST, LINE), [a], 10, GREY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    human = i in (0, 5, 6)
    write(box(s, x, 2.62, 1.31, 0.5, WHITE if human else TEAL, GREEN if human else None, width=1.75), [b], 10,
          GREEN if human else WHITE, True, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)  # fmt: skip
SHOTS = [("shot_sentence.png", "1  Say it", "The sentence is read twice (fixed reader and AI). Old and new values are shown; nothing changes yet."),
         ("shot_agent_run.jpg", "2  Impact", "24 of 32 labels must change. New wording is needed, so the run stops for an RA."),
         ("label_radiation_de.png", "3  New label", "AI-drafted wording, approved by an RA account; the sterile symbol changes. German pouch shown."),
         ("shot_signatures.jpg", "4  Two signatures", "RA and QA sign the same file; a changed file needs new signatures.")]  # fmt: skip
for i, (img, head_, body) in enumerate(SHOTS):
    x = 0.3 + i * 3.19
    box(s, x, 3.35, 3.1, 3.65, MIST, LINE, radius=0.1)
    text(s, x + 0.12, 3.42, 2.9, 0.28, head_, 13, bold=True, color=TEAL)
    picture(s, img, x + 0.12, 3.76, 2.86, 2.3)
    text(s, x + 0.12, 6.12, 2.88, 0.85, body, 11)

# ---------------------------------------------------------------- 5 AI label design

s = new(1, "AI designs and writes; fixed checks refuse; AI repairs; people decide",
        "Label layout loop · five agents · what live Gemini 2.5 Flash actually did, misses included",
        "Sources: artifacts/evaluation (saved live answers); docs/scorecard.md D2; plain-language runs of 8 Dec. Not blind tests: the developer had read the wishes.",
        [("BUILT", TEAL), ("MEASURED", GREEN)], 5)  # fmt: skip
panel(s, 0.3, 1.6, 7.0, 3.55, "Layout from a plain wish: lot and use-by together, barcode bottom right", BLUE, 12)
text(s, 0.45, 1.98, 3.2, 0.24, "Standard layout: wish not met", 11, bold=True, color=GREY)
picture(s, "layout_standard.png", 0.45, 2.25, 3.25, 2.35)
text(s, 3.95, 1.98, 3.2, 0.24, "AI after one refusal: passes every check", 11, bold=True, color=GREEN)
picture(s, "layout_c1_ai.png", 3.95, 2.25, 3.25, 2.35)
text(s, 0.45, 4.65, 6.75, 0.45, "Checks never change: nothing missing, pairs stay together, clear space around the barcode, text ≥ 6 pt. The refusal reasons go back to the model (3 rounds).", 10)
panel(s, 7.45, 1.6, 5.55, 3.55, "Wishes met (of 10, written by an outside student)", BLUE, 12)
data = CategoryChartData()
data.categories = ["Fixed search, no AI", "Standard layout", "AI, first try", "AI after repairs"]
data.add_series("wishes met", (2, 4, 2, 7))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(7.55), Inches(1.95), Inches(5.3), Inches(2.1), data)
ch = gf.chart
ch.has_legend = False
ch.has_title = False
ch.font.size, ch.font.name = Pt(10), FONT
ch.category_axis.reverse_order = True
ch.value_axis.visible = False
ch.value_axis.has_major_gridlines = False
ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, 10
pl = ch.plots[0]
pl.gap_width = 45
pl.has_data_labels = True
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
pl.data_labels.font.size, pl.data_labels.font.bold = Pt(11), True
pl.series[0].format.fill.solid()
pl.series[0].format.fill.fore_color.rgb = BLUE
text(s, 7.6, 4.05, 5.3, 1.05,
     ["Prompt v3 (shown): 7 of 10. Newer prompt v4: 5 of the 7 answered so far, 3 still to be asked.",
      "Our target is 8 of 10 and it is not met yet. Every accepted AI layout passed the checks."], 10.5, space=3)  # fmt: skip
panel(s, 0.3, 5.28, 9.0, 1.74, "Five agents in a fixed order. The run stops for people", TEAL, 12)
AGENTS = [("Impact", "AI + fixed reader", "finds every label that must change"), ("Writer", "AI + checks", "drafts missing wording, reads it back"),
          ("Designer", "AI + checks", "proposes and repairs layouts"), ("Checker", "fixed rules", "reads the finished PDF and barcode"),
          ("Audit", "fixed code", "confirms every step is in the log")]  # fmt: skip
for i, (name, kind, does) in enumerate(AGENTS):
    x = 0.45 + i * 1.76
    write(box(s, x, 5.66, 1.64, 1.25, MIST, LINE), [[(name, {"bold": True, "size": 12})], [(kind, {"color": BLUE, "bold": True, "size": 9.5})], does], 10, margin=0.07)
panel(s, 9.45, 5.28, 3.55, 1.74, "It understands plain words", GREEN, 12)
for i, (big, what) in enumerate([("20/20", "requests picked the right label"), ("10/10", "sentences gave the right change"), ("0", "wrong answers without a warning")]):
    text(s, 9.6, 5.65 + i * 0.43, 0.85, 0.32, big, 16, bold=True, color=GREEN)
    text(s, 10.5, 5.7 + i * 0.43, 2.45, 0.36, what, 10)

# ---------------------------------------------------------------- 6 architecture

s = new(2, "Architecture: AI proposes, a fixed core decides, people authorise release",
        "React + TypeScript · FastAPI · SQLAlchemy (SQLite or PostgreSQL) · PyMuPDF · zxing-cpp · Tesseract · Gemini (optional) · Docker (local)",
        "The core path needs no AI and no internet. PLM / ERP feeds are file-based or simulated; cloud hosting is not deployed.",
        [("IMPLEMENTED", TEAL), (TESTS + " TESTS", NAVY)], 6)  # fmt: skip
COLS = [("SOURCES", GREY, [("PLM · ERP records", "synthetic; conflicts block"), ("Regulatory texts", "eCFR, MDR, FDA, saved + hashed"), ("Plain-language request", "typed or spoken"), ("Printed label", "PDF, image or camera view")]),
        ("GOVERNED INPUTS", BLUE, [("Versioned facts", "typed schema, no guessing"), ("Law watch", "daily check, impact named"), ("AI proposals", "wording, layout, rules: advisory"), ("Governed rules", "versioned, clause-cited")]),
        ("DETERMINISTIC CORE", TEAL, [("Obligation compiler", "what each label must carry"), ("Closure", "UNMET · ORPHAN · DRIFT · UNKNOWN"), ("Change impact", "labels · IFU · UDI-DI"), ("Artwork + verification", "symbols, GS1, read-back")]),
        ("HUMAN AUTHORISATION", GREEN, [("Review findings", "people decide exceptions"), ("RA + QA sign", "Ed25519 over one file hash"), ("Release gate", "one transaction"), ("Audit ledger", "hash chain + anchors")])]  # fmt: skip
for c, (name, color, items) in enumerate(COLS):
    x = 0.3 + c * 2.42
    box(s, x, 1.6, 2.28, 4.25, MIST, color, dash=True, radius=0.1)
    text(s, x, 1.66, 2.28, 0.25, name, 11, bold=True, color=color, align=PP_ALIGN.CENTER)
    for i, (a, b) in enumerate(items):
        y = 2.0 + i * 0.95
        write(box(s, x + 0.12, y, 2.04, 0.8, WHITE, color), [[(a, {"bold": True, "size": 11})], [(b, {"size": 9.5, "color": GREY})]], 10,
              align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip
        if i < 3:
            box(s, x + 1.07, y + 0.8, 0.14, 0.15, color, shape=MSO_SHAPE.DOWN_ARROW)
    if c < 3:
        box(s, x + 2.27, 3.62, 0.16, 0.2, NAVY, shape=MSO_SHAPE.RIGHT_ARROW)
panel(s, 10.05, 1.6, 2.95, 2.2, "Digital release gate", GREEN, 12)
for i, g in enumerate(["Revision approved?", "File, rules, facts current?", "Nothing blocking or unknown?", "RA and QA signatures valid?", "Pouch and carton together?"]):
    write(box(s, 10.17, 1.98 + i * 0.355, 2.7, 0.31, MIST, LINE), [[(g, {}), ("   no → HOLD", {"color": RED, "bold": True})]], 9.5, anchor=MSO_ANCHOR.MIDDLE, margin=0.07)
panel(s, 10.05, 3.92, 2.95, 1.93, "Safe by construction", NAVY, 12)
text(s, 10.17, 4.28, 2.75, 1.55,
     ["No agent can approve, sign or release.", "With AI off, rules, checks and release still work.", "Signatures use a private key wrapped with the signer's password.",
      "A broken signature blocks release.", "AI calls have a daily cap; secrets stay in .env."], 10, space=3)  # fmt: skip
panel(s, 0.3, 5.97, 12.7, 1.05, "Closure: the algorithm", TEAL, 12)
for i, (f, tag) in enumerate([("O(v) = Compile(facts, rules, v)", "required"), ("U = keys(O) − keys(A)", "UNMET"), ("P = keys(A) − keys(O)", "ORPHAN"),
                              ("same key, value differs", "VALUE DRIFT"), ("missing fact", "UNKNOWN → blocks")]):  # fmt: skip
    write(box(s, 0.45 + i * 2.5, 6.34, 2.42, 0.58, NAVY), [[(f, {"size": 11})], [(tag, {"color": rgb("8FE3E8"), "bold": True, "size": 10})]], 11, WHITE,
          align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)  # fmt: skip

# ---------------------------------------------------------------- 7 working prototype

s = new(2, "Working prototype: every element can explain itself",
        "Trace from clause to released label · checks on real files · features added since Round 1",
        "Sources: screens of the running application; tests in the repository. Symbols are the project's own drawings, not licensed ISO 15223-1 artwork.",
        [("APPLICATION OUTPUT", GREEN), ("SIMULATED PHOTO", AMBER)], 7)  # fmt: skip
panel(s, 0.3, 1.6, 3.35, 5.42, "1  Clause → released label", GREEN, 12)
CHAIN = [("Official clause", "21 CFR 801 / EU MDR, saved text, hashed"), ("Versioned rule", "who checked it is recorded"), ("Product fact", "e.g. mri_safety = MR Conditional"),
         ("Required element", "text, symbol or UDI carrier"), ("Artwork", "PDF drawn by fixed code"), ("Verification", "text and barcode read back"),
         ("Approval", "RA and QA on one SHA-256"), ("Release", "gate + audit event + change order")]  # fmt: skip
for i, (a, b) in enumerate(CHAIN):
    write(box(s, 0.45, 2.0 + i * 0.62, 3.05, 0.55, MIST, TEAL), [[(a, {"bold": True, "size": 11})], [(b, {"size": 9.5, "color": GREY})]], 10, margin=0.08, anchor=MSO_ANCHOR.MIDDLE)
panel(s, 3.8, 1.6, 4.5, 2.75, "2  A printed label is checked part by part", RED, 12)
picture(s, "shot_scanner.jpg", 3.92, 1.97, 4.26, 2.28)
panel(s, 3.8, 4.45, 4.5, 2.57, "3  A planted fault cannot be released", RED, 12)
picture(s, "shot_judge.png", 3.92, 4.8, 4.26, 1.15)
text(s, 3.92, 6.02, 4.28, 0.95, "A judge corrupts the barcode's check digit in a sandbox copy: the code read back is invalid (UDI_INVALID) and the gate refuses release.", 10.5)
panel(s, 8.45, 1.6, 4.55, 5.42, "4  Beyond the label", BLUE, 12)
NEW = [("IFU twin", "instructions-for-use sections affected by a change: 22/22 events vs hand key"),
       ("New UDI-DI warning", "MDR Annex VI Part C 3.9: flags packs that need a new identifier; never invents a GTIN"),
       ("Print-ready PDF", "bleed, crop marks and preflight: fonts embedded, 300 dpi, barcode module size"),
       ("Symbol finder", "finds the project's symbols in a picture: 26/26 clean; 17/26 when turned 3°"),
       ("Greek labels + fonts", "added as an overlay; unprintable scripts block instead of printing empty boxes"),
       ("Change Forecast", "every possible fact or rule change against every label, before it happens"),
       ("eIFU check", "Reg. (EU) 2025/1234: electronic instructions allowed only where the text allows")]  # fmt: skip
for i, (a, b) in enumerate(NEW):
    write(box(s, 8.58, 1.98 + i * 0.715, 4.3, 0.65, MIST, LINE), [[(a, {"bold": True, "size": 11.5, "color": BLUE})], b], 10, margin=0.08, anchor=MSO_ANCHOR.MIDDLE)

# ---------------------------------------------------------------- 8 validation

s = new(3, "Validation: 262/262 impacts, 191/192 defects, and who wrote each answer key",
        "Held-out benchmark fixed before scoring · outside people · what is not yet independent, stated first",
        "Sources: artifacts/evaluation/20261122-ccbe61b-20261122-heldout; docs/EVIDENCE.md. Re-check: uv run python scripts/verify_claims.py (16 claims).",
        [("HELD-OUT BENCHMARK", BLUE), ("OUTSIDE PEOPLE", GREEN)], 8)  # fmt: skip
panel(s, 0.3, 1.6, 6.25, 3.5, "A · Change impact and artwork defects (share found)", BLUE, 12)
data = CategoryChartData()
data.categories = ["Affected labels (262)", "Elements to update (352)", "New elements (4)", "Label defects (192)"]
data.add_series("VariantSafe", (1.0, 1.0, 1.0, 0.995))
data.add_series("Today's method, automated", (0.863, 0.784, 0.0, 0.818))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(0.4), Inches(1.95), Inches(6.05), Inches(2.75), data)
ch = gf.chart
ch.has_title = False
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.font.size, ch.font.name = Pt(10), FONT
ch.category_axis.reverse_order = True
ch.value_axis.visible = False
ch.value_axis.has_major_gridlines = False
ch.value_axis.minimum_scale, ch.value_axis.maximum_scale = 0, 1.15
pl = ch.plots[0]
pl.gap_width, pl.overlap = 40, -5
pl.has_data_labels = True
pl.data_labels.number_format, pl.data_labels.number_format_is_linked = '[=0.995]"99.5%";0%', False
pl.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
for series, color in zip(pl.series, (NAVY, rgb("E3A72F")), strict=True):
    series.format.fill.solid()
    series.format.fill.fore_color.rgb = color
text(s, 0.45, 4.72, 5.95, 0.35, "0 of 54 correct labels blocked. 95% interval: defects 0.97-1.00. One miss: a removed lot number, fixed after the run.", 10, color=GREY)
panel(s, 6.7, 1.6, 6.3, 3.5, "B · Evidence by who wrote the answer", TEAL, 12)
table(s, 6.8, 1.98, [2.65, 1.65, 1.8],
      [["Result", "Value", "Who set the answer"],
       ["Affected labels (20 held-out events)", "262/262", "team, frozen first"],
       ["Seeded defects blocked", "191/192", "team fault injector"],
       ["UDI-DI check · IFU twin", "22/22 · 22/22", "team, frozen first"],
       ["4 outside readers on planted faults", "23/32 found", "outside people"],
       ["Same faults, VariantSafe", "7 + 1 to review / 8", "outside people's set"],
       ["Timed study, 4 testers", "0.6 vs 1.6 min", "outside testers"],
       ["RA review of 18 rules", "5 accept · 13 change", "outside RA"]], 10, 0.37, head=NAVY)  # fmt: skip
text(s, 6.82, 4.98 - 0.02, 6.1, 0.1, "", 8)
panel(s, 0.3, 5.22, 6.25, 1.8, "C · What the benchmark does not show", RED, 12)
text(s, 0.45, 5.6, 5.95, 1.4,
     ["The answer keys, fault injector and verifier share one author (the team with an AI assistant). Freezing and hashing show no tuning after the fact, not that the key is right.",
      "One synthetic device family. A second family scored 20/20, but its preparer had seen the project, so it is not counted as independent."], 11, space=6)  # fmt: skip
panel(s, 6.7, 5.22, 6.3, 1.8, "D · How we close it", GREEN, 12)
text(s, 6.85, 5.6, 6.05, 1.4,
     ["Next gate: an outside person writes the expected impact of 10 changes by hand, before running the app. Kit ready: data/independent_challenge.",
      "Every number has its file, command and independence class in docs/EVIDENCE.md; one command re-checks them offline."], 11, space=6)  # fmt: skip

# ---------------------------------------------------------------- 9 time, errors, cost, scale

s = new(3, "Time, errors, cost and scale: measured first, assumptions labelled",
        "Timed study: 4 testers, 2 change tasks of 24 labels, by hand and with VariantSafe, crossed · cost model · scale test",
        "Sources: docs/timing-study-v2/RESULTS-REPORT.md; artifacts/cost_model; artifacts/scale. Testers had seen the labels before; facilitator not recorded.",
        [("MEASURED", GREEN), ("ASSUMPTION", AMBER)], 9)  # fmt: skip
panel(s, 0.3, 1.6, 6.9, 3.55, "Timed whole-task study (medians, 4 sessions per method)", GREEN, 12)
table(s, 0.42, 1.98, [2.9, 1.85, 1.9],
      [["Measure", "By hand", "With VariantSafe"],
       ["Minutes per task (24 labels)", "38.5", "14.5"],
       ["Minutes per label", "1.6", "0.6"],
       ["Labels missed", "6", "0"],
       ["Sessions with no error at all", "0 of 4", "3 of 4"],
       ["Confidence (1-5)", "3", "5"],
       ["Usability score (SUS, 0-100)", "42.5", "81"]], 11, 0.36, head=NAVY)  # fmt: skip
text(s, 0.45, 4.62, 6.6, 0.48, "62% less time on the timed steps. All 4 testers were faster. A small study (n = 4): observations, not statistics.", 11, bold=True, color=GREEN)
panel(s, 7.35, 1.6, 5.65, 3.55, "Cost model (assumption-driven, not a result)", AMBER, 12)
table(s, 7.47, 1.98, [1.5, 1.35, 2.55],
      [["Scenario", "Time saved", "People cost a year, hand → tool"],
       ["Low", "62%", "₹0.51 lakh → ₹0.19 lakh"],
       ["Base", "76%", "₹3.35 lakh → ₹0.80 lakh"],
       ["High", "86%", "₹17.3 lakh → ₹2.40 lakh"]], 11, 0.38, head=NAVY)  # fmt: skip
text(s, 7.5, 3.62, 5.4, 1.45,
     ["Measured inside it: step times above and 0.72 s machine time per label.",
      "Assumed: redrawing a label by hand (10-40 min), RA/QA approval 6 min in both arms, changes per year, cost per hour.",
      "Software licences: ₹0. Runs on a laptop."], 10.5, space=5)  # fmt: skip
panel(s, 0.3, 5.28, 6.9, 1.74, "Scale: 4 SKUs cloned to 1,000 (8,000 labels)", TEAL, 12)
for i, (big, what) in enumerate([("≤ 13.3 s", "to find every affected label"), ("143 MB", "peak memory"), ("exact", "counts at every size"), ("0.72 s", "per label: draw and check")]):
    x = 0.45 + i * 1.68
    text(s, x, 5.7, 1.6, 0.45, big, 22, bold=True, color=TEAL)
    text(s, x, 6.2, 1.55, 0.6, what, 10.5)
panel(s, 7.35, 5.28, 5.65, 1.74, "Quality, safety and sustainability", GREEN, 12)
text(s, 7.5, 5.65, 5.4, 1.35,
     ["Fewer missed and wrong labels reaching print means fewer holds, reprints and scrapped stock (not yet measured).",
      "Unknown or conflicting data blocks release instead of guessing.",
      "A new UDI-DI warning prevents misidentification after a change."], 10.5, space=4)  # fmt: skip

# ---------------------------------------------------------------- 10 regulatory, review, roadmap

s = new(4, "From prototype to pilot: outside review in hand, gates still to pass",
        "Regulatory scope · what an outside RA reviewer found and what we did · pilot gates · limits",
        "Sources: docs/reviews (review, response); data/curated_rules; docs/hosted-demo.md. The review is preliminary, not a certification.",
        [("OUTSIDE REVIEW", GREEN), ("PLAN", AMBER)], 10)  # fmt: skip
panel(s, 0.3, 1.6, 4.1, 3.15, "Regulatory scope today", TEAL, 12)
table(s, 0.4, 1.98, [1.45, 2.45],
      [["Source", "Covered"],
       ["US 21 CFR 801", "name and place, Rx only, UDI, date format"],
       ["FDA MR guidance", "MR Unsafe / Conditional (guidance)"],
       ["EU MDR Annex I 23.2", "UDI, CE, lot, sterile, single use + 10 proposed"],
       ["MDR Annex VI C 3.9", "new UDI-DI check"],
       ["EU 2025/1234", "eIFU conditions"],
       ["ISO 15223-1, 20417", "not licensed: own symbol drawings"]], 10, 0.35, head=NAVY)  # fmt: skip
text(s, 0.42, 4.46, 3.9, 0.25, "10 active rules · 12 proposed, entered only by a governed change.", 10, color=GREY)
panel(s, 4.55, 1.6, 4.7, 3.15, "RA review → response", GREEN, 12)
table(s, 4.65, 1.98, [2.5, 2.0],
      [["Reviewer found", "What we did"],
       ["New UDI-DI when sterility changes", "check built; section confirmed"],
       ["US date: split law and policy", "two rules (engine limit noted)"],
       ["Missing storage, warning, trial wording", "3 proposed rules, draft wording"],
       ["Name and EU rep vs master data", "already blocked; now tested"],
       ["Investigational CE / UDI exemptions", "open, pinned by a failing test"],
       ["8 of 12 missing requirements", "open"]], 10, 0.35, head=NAVY, colors={(5, 1): RED, (6, 1): RED})  # fmt: skip
text(s, 4.67, 4.46, 4.5, 0.25, "Adding the warning showed a real limit: the unit pouch is full.", 10, color=RED)
panel(s, 9.4, 1.6, 3.6, 3.15, "Still simulated or missing", RED, 12)
text(s, 9.55, 1.98, 3.4, 2.75,
     ["PLM / ERP links: file or synthetic data", "Line scan and photos: simulated", "Users and e-signatures: demo accounts, not a validated Part 11 system",
      "One device family", "Cloud: container built and run locally; not hosted", "No ML model; forecasting is rule-based", "AI wording and Greek: unreviewed drafts"], 10.5, space=5)  # fmt: skip
panel(s, 0.3, 4.88, 12.7, 2.14, "Roadmap: each phase has a gate", NAVY, 12)
PHASES = [("Months 0-3 · Prove the rules", "RA re-reviews the changes; outsider writes the answer key; licensed symbols", "Gate: ≥ 90% agreement with the outsider"),
          ("Months 3-6 · Shadow pilot", "one real product family, read-only PLM / ERP link, beside today's process", "Gate: no affected label missed"),
          ("Months 6-9 · Regulated readiness", "validated e-signatures, single sign-on, cloud hosting, validation file, line cameras", "Gate: QA accepts the validation"),
          ("Months 9-12 · Scale", "more families, languages and markets (Japan, China, Middle East); phone / AR check", "Measure: cycle time, misses, cost")]  # fmt: skip
for i, (head_, body, gate) in enumerate(PHASES):
    x = 0.45 + i * 3.13
    box(s, x, 5.28, 3.02, 1.62, MIST, LINE)
    text(s, x + 0.1, 5.34, 2.85, 0.28, head_, 12, bold=True, color=TEAL)
    text(s, x + 0.1, 5.66, 2.85, 0.78, body, 10.5)
    text(s, x + 0.1, 6.47, 2.85, 0.4, gate, 10, bold=True, color=GREEN)
    if i < 3:
        box(s, x + 3.0, 6.0, 0.15, 0.2, NAVY, shape=MSO_SHAPE.RIGHT_ARROW)

prs.save(str(OUT))
print(f"wrote {OUT} with {len(prs.slides)} slides")
_ = Emu
