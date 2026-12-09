"""Engine 2, steps 3–6: lay out slots on the pack template and render a deterministic PDF + PNG
(system_design §3.4; FR-31…FR-35; ADR-003).

Layout rule (FR-31): try the template's max font size, step down by 0.5 pt, and if the content
still does not fit at min_font_pt, BLOCK. Text is never shrunk below the approved minimum.
Coordinates in the layout manifest are PDF points with a TOP-LEFT origin (as PyMuPDF reads them).
"""

import io
import re
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import pymupdf
import reportlab
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.layout_spec import EMPHASIS_PT, HEADER_KEY, LayoutSpec
from labeltwin.authoring.slots import Slot, SlotPlan
from labeltwin.authoring.symbols import CAPTION_GAP, outline, symbol_size
from labeltwin.domain.catalog import LabelTemplate
from labeltwin.domain.hashing import bytes_hash, content_hash

# 0.2.0: distinct schematic patterns (ADR-022); 0.3.0: drawn symbols in rows (ADR-038)
# 0.4.0: emphasis and bottom-standing elements (ADR-051); unchanged output for layouts without them
RENDERER_VERSION = "render-0.4.0"
MM = 72 / 25.4
FONT, FONT_BOLD = "Vera", "VeraBd"  # Bitstream Vera, bundled with ReportLab (proposed ADR-016)
# Phase 5 (ADR-055): for text Vera cannot draw (Greek, Cyrillic). SIL Open Font License 1.1.
WIDE, WIDE_BOLD = "NotoSans", "NotoSansBd"
FONT_DIR = Path(__file__).parent / "fonts"
BARCODE_MM = {"unit": 18.0, "shelf": 24.0}
BARCODE_CLEAR_MM = 2.0  # below the barcode in a column; its own quiet zone is in the image
FOOTER_H = 6.0  # pt above the bottom margin, kept free for the footer line
COLUMN_GAP = 4 * MM
FOOTER = "Prototype - synthetic data - project-drawn symbols - not for clinical use"
PREVIEW_DPI = 300

Box = tuple[float, float, float, float]  # x0, top, x1, bottom (pt, top-left origin)
_fonts_ready = False


def _register_fonts() -> None:
    global _fonts_ready
    if _fonts_ready:
        return
    base = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont(FONT, str(base / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(base / "VeraBd.ttf")))
    pdfmetrics.registerFont(TTFont(WIDE, str(FONT_DIR / "NotoSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont(WIDE_BOLD, str(FONT_DIR / "NotoSans-Bold.ttf")))
    _fonts_ready = True


def _glyphs(name: str) -> dict[int, int]:
    font: TTFont = pdfmetrics.getFont(name)  # type: ignore[assignment]
    glyphs: dict[int, int] = font.face.charToGlyph
    return glyphs


def _face(text: str, bold: bool) -> str:
    """Vera wherever it has every character, so Latin labels print exactly as before; otherwise
    Noto Sans. A character neither font has blocks the label rather than printing an empty box."""
    _register_fonts()
    vera = _glyphs(FONT_BOLD if bold else FONT)
    if all(ord(ch) in vera for ch in text if not ch.isspace()):
        return FONT_BOLD if bold else FONT
    noto = _glyphs(WIDE_BOLD if bold else WIDE)
    missing = sorted({ch for ch in text if not ch.isspace() and ord(ch) not in noto})
    if missing:
        raise LayoutBlocked(f"no bundled font can print {''.join(missing)!r}")
    return WIDE_BOLD if bold else WIDE


class LayoutBlocked(Exception):
    """Content does not fit at the approved minimum font size (FR-31): block, never shrink."""


@dataclass(frozen=True)
class Placed:
    element_key: str
    kind: str
    lines: tuple[str, ...]
    bbox: tuple[float, float, float, float]  # x0, top, x1, bottom (pt, top-left origin)
    font: str
    size: float
    # Where the symbol picture goes; None for elements without one.
    symbol_bbox: tuple[float, float, float, float] | None = None


@dataclass(frozen=True)
class Layout:
    width: float
    height: float
    font_size: float
    placed: tuple[Placed, ...]
    barcode_bbox: tuple[float, float, float, float] | None
    hri_bbox: tuple[float, float, float, float] | None

    def manifest(self) -> dict[str, Any]:
        return {
            "width": self.width,
            "height": self.height,
            "font_size": self.font_size,
            "barcode_bbox": self.barcode_bbox,
            "hri_bbox": self.hri_bbox,
            "placed": [
                {
                    "element_key": p.element_key,
                    "kind": p.kind,
                    "lines": list(p.lines),
                    "bbox": list(p.bbox),
                    "font": p.font,
                    "size": p.size,
                    "symbol_bbox": list(p.symbol_bbox) if p.symbol_bbox else None,
                }
                for p in self.placed
            ],
        }


@dataclass(frozen=True)
class RenderedLabel:
    pdf: bytes
    png: bytes
    layout: Layout
    artifact_hash: str
    preview_hash: str
    template_hash: str
    renderer_version: str = RENDERER_VERSION


def _wrap(text: str, font: str, size: float, width: float) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for word in words:
        trial = f"{cur} {word}".strip()
        if pdfmetrics.stringWidth(trial, font, size) <= width:
            cur = trial
            continue
        if cur:
            lines.append(cur)
        cur = word
        if pdfmetrics.stringWidth(word, font, size) > width:
            raise LayoutBlocked(f"word {word!r} is wider than the label at {size} pt")
    return [*lines, cur] if cur else lines


def layout_label(
    plan: SlotPlan,
    template: LabelTemplate,
    prominent: bool = False,
    header_extra_pt: int = 3,
    spec: LayoutSpec | None = None,
) -> Layout:
    """`spec` is a checked layout choice (FR-67); None is the standard stacked layout."""
    _register_fonts()
    w, h = template.width_mm * MM, template.height_mm * MM
    m = template.margin_mm * MM
    content_w = w - 2 * m
    text_slots = [s for s in plan.slots if s.kind != "barcode"]
    for s in text_slots:  # before the shrink loop, which treats LayoutBlocked as "try smaller"
        _face(s.text, False)
        _face(s.text, True)
    barcode = next((s for s in plan.slots if s.kind == "barcode"), None)
    bc = BARCODE_MM.get(template.pack_level.value, 18.0) * MM if barcode else 0.0
    size = template.max_font_pt
    reason: LayoutBlocked | None = None
    while size >= template.min_font_pt - 1e-9:
        try:
            return _try_layout(
                text_slots,
                barcode,
                size,
                w,
                h,
                m,
                content_w,
                bc,
                FOOTER_H,
                prominent,
                header_extra_pt,
                spec,
            )
        except LayoutBlocked as exc:
            reason = exc
            size = round(size - 0.5, 2)
    raise LayoutBlocked(
        f"content does not fit on {template.key} at the minimum {template.min_font_pt} pt; "
        "shrinking further is not allowed (FR-31)"
    ) from reason


ROW_GAP = 8.0  # pt between neighbouring symbols in a row
# Printed directly after the element before it (MDR Annex I 23.2(l) asks for the number of the
# notified body with the CE marking), so it shares the mark's row.
ROW_FOLLOWERS = {"CE_NOTIFIED_BODY_ID": "CE_MARK"}


def _look(s: Slot, size: float, emphasis: frozenset[str]) -> tuple[str, float]:
    """Font and size of one element: emphasised ones bold and larger, never smaller."""
    if s.element_key in emphasis:
        return _face(s.text, True), size + EMPHASIS_PT
    return _face(s.text, False), size


def _indent(s: Slot) -> float:
    if s.kind != "symbol" or s.symbol_key is None:
        return 0.0
    return symbol_size(s.symbol_key)[0] + (CAPTION_GAP if s.text else 0.0)


def _row_item_size(
    s: Slot, size: float, content_w: float, emphasis: frozenset[str] = frozenset()
) -> tuple[float, float]:
    """(width, height) of a symbol with its text, or of a follower text."""
    indent = _indent(s)
    font, size = _look(s, size, emphasis)
    lines = _wrap(s.text, font, size, content_w - indent)
    text_w = max((pdfmetrics.stringWidth(line, font, size) for line in lines), default=0.0)
    symbol_h = symbol_size(s.symbol_key)[1] if s.symbol_key else 0.0
    return indent + text_w, max(len(lines) * size * 1.25, symbol_h)


def _row_gap(s: Slot) -> float:
    return CAPTION_GAP if s.element_key in ROW_FOLLOWERS.values() else ROW_GAP


def _rows(
    slots: list[Slot],
    size: float,
    content_w: float,
    emphasis: frozenset[str] = frozenset(),
    breaks: frozenset[str] = frozenset(),
) -> list[list[Slot]]:
    """Neighbouring symbols share a line while they fit; every other element has its own."""
    rows: list[list[Slot]] = []
    used = 0.0
    for s in slots:
        prev = rows[-1][-1] if rows else None
        follows = prev is not None and ROW_FOLLOWERS.get(s.element_key) == prev.element_key
        if (s.kind != "symbol" and not follows) or s.element_key in breaks:
            rows.append([s])
            used = _row_item_size(s, size, content_w, emphasis)[0] if s.kind == "symbol" else 0.0
            continue
        item_w = _row_item_size(s, size, content_w, emphasis)[0]
        in_row = prev is not None and (
            follows or prev.kind == "symbol" or prev.element_key in ROW_FOLLOWERS
        )
        # A mark and the text that must follow it move to the next line together.
        need = item_w
        if s.element_key in ROW_FOLLOWERS.values():
            after = slots[slots.index(s) + 1 :][:1]
            if after and ROW_FOLLOWERS.get(after[0].element_key) == s.element_key:
                need += CAPTION_GAP + _row_item_size(after[0], size, content_w, emphasis)[0]
        if in_row and prev is not None and used + _row_gap(prev) + need <= content_w:
            rows[-1].append(s)
            used += _row_gap(prev) + item_w
        else:
            rows.append([s])
            used = item_w
    return rows


def _place_in_row(
    s: Slot,
    x: float,
    y: float,
    item_w: float,
    row_h: float,
    size: float,
    content_w: float,
    emphasis: frozenset[str] = frozenset(),
) -> Placed:
    indent = _indent(s)
    font, size = _look(s, size, emphasis)
    lines = _wrap(s.text, font, size, content_w - indent)
    symbol_bbox = None
    if s.symbol_key is not None:
        w, h = symbol_size(s.symbol_key)
        top = y + (row_h - h) / 2
        symbol_bbox = (x, top, x + w, top + h)
    return Placed(
        s.element_key,
        s.kind,
        tuple(lines),
        (x, y, x + item_w, y + row_h),
        font,
        size,
        symbol_bbox,
    )


def _stack(
    slots: list[Slot],
    x0: float,
    y: float,
    width: float,
    size: float,
    prominent: bool,
    header_extra_pt: int,
    emphasis: frozenset[str] = frozenset(),
    breaks: frozenset[str] = frozenset(),
) -> tuple[list[Placed], float]:
    """Place elements below each other in a column; returns them and the next free top. An
    element in `breaks` starts a new row."""
    gap = size * 0.45
    placed: list[Placed] = []
    for row in _rows(slots, size, width, emphasis, breaks):
        if len(row) > 1 or row[0].kind == "symbol":
            height = max(_row_item_size(s, size, width, emphasis)[1] for s in row)
            x = x0
            for s in row:
                item_w, _ = _row_item_size(s, size, width, emphasis)
                placed.append(_place_in_row(s, x, y, item_w, height, size, width, emphasis))
                x += item_w + _row_gap(s)
            y += height + gap
            continue
        s = row[0]
        header = s.element_key == HEADER_KEY
        font, text_size = (_face(s.text, True), size) if header else _look(s, size, emphasis)
        text_size = size + header_extra_pt if prominent and header else text_size
        lines = _wrap(s.text, font, text_size, width) or [""]
        block_h = len(lines) * text_size * 1.25
        box = (x0, y, x0 + width, y + block_h)
        placed.append(Placed(s.element_key, s.kind, tuple(lines), box, font, text_size))
        y += block_h + gap
    return placed, y


def _try_layout(
    text_slots: list[Slot],
    barcode: Slot | None,
    size: float,
    w: float,
    h: float,
    m: float,
    content_w: float,
    bc: float,
    footer_h: float,
    prominent: bool,
    header_extra_pt: int,
    spec: LayoutSpec | None,
) -> Layout:
    if spec is None:
        placed, y = _stack(text_slots, m, m, content_w, size, prominent, header_extra_pt)
        block = (m, y, content_w)
    else:
        placed, block, ends = _place_columns(
            spec, text_slots, m, content_w, size, prominent, header_extra_pt
        )
    barcode_bbox = hri_bbox = None
    y = block[1]
    if barcode is not None:
        place = spec.barcode if spec else "bottom_left"
        barcode_bbox, hri_bbox, lines, y = _place_barcode(barcode.text, place, block, bc, size)
        placed.append(Placed(barcode.element_key, "barcode", tuple(lines), hri_bbox, FONT, size))
    if spec is not None:  # the column beside the barcode may reach further down
        y = max(y, *(p.bbox[3] for p in placed))
    if y > h - m - footer_h:
        raise LayoutBlocked(f"needs {y:.1f} pt of {h - m - footer_h:.1f} pt at {size} pt")
    if spec is not None and spec.bottom:
        placed, barcode_bbox, hri_bbox = _to_bottom(
            spec, placed, ends, block[1], barcode_bbox, hri_bbox, h - m - footer_h, size
        )
    return Layout(w, h, size, tuple(placed), barcode_bbox, hri_bbox)


def _first_at_bottom(keys: tuple[str, ...], spec: LayoutSpec) -> frozenset[str]:
    return frozenset(next(([k] for k in keys if k in spec.bottom), []))


def _shift(box: Box | None, dy: float) -> Box | None:
    return None if box is None else (box[0], box[1] + dy, box[2], box[3] + dy)


def _to_bottom(
    spec: LayoutSpec,
    placed: list[Placed],
    ends: list[float],
    block_end: float,
    barcode_bbox: Box | None,
    hri_bbox: Box | None,
    limit: float,
    size: float,
) -> tuple[list[Placed], Box | None, Box | None]:
    """Move the elements named in `spec.bottom` (the last ones of their column) down to the lowest
    free place. Nothing grows or shrinks: boxes only move down into empty space, so the text size
    is the one that already fitted. A barcode in a lower corner moves down with them."""
    gap = size * 0.45
    pinned = set(spec.bottom)
    end = max(p.bbox[3] for p in placed)
    if barcode_bbox is not None:  # the picture can reach lower than its readable text
        end = max(end, barcode_bbox[3])
    corner = barcode_bbox is not None and spec.barcode != "second_column"
    if corner:  # the barcode band goes to the bottom; the columns end above it
        dy_code = limit - end
        barcode_bbox, hri_bbox = _shift(barcode_bbox, dy_code), _shift(hri_bbox, dy_code)
        target = [block_end + dy_code - gap] * len(spec.columns)
    else:
        target = [limit] * len(spec.columns)
    moves: dict[str, float] = {}
    for no, keys in enumerate(spec.columns):
        tail = [k for k in keys if k in pinned]
        if not tail:
            continue
        dy = target[no] - (ends[no] - gap)
        if spec.barcode == "second_column" and no == 1 and barcode_bbox is not None:
            dy = limit - end  # the barcode stays below the second column and moves with it
            barcode_bbox, hri_bbox = _shift(barcode_bbox, dy), _shift(hri_bbox, dy)
        moves.update(dict.fromkeys(tail, max(dy, 0.0)))
    out = []
    for p in placed:
        if p.kind == "barcode" and (corner or (spec.barcode == "second_column" and hri_bbox)):
            p = replace(p, bbox=hri_bbox or p.bbox)
        elif p.element_key in moves:
            dy = moves[p.element_key]
            p = replace(p, bbox=_shift(p.bbox, dy) or p.bbox, symbol_bbox=_shift(p.symbol_bbox, dy))
        out.append(p)
    return out, barcode_bbox, hri_bbox


def _place_columns(
    spec: LayoutSpec,
    text_slots: list[Slot],
    m: float,
    content_w: float,
    size: float,
    prominent: bool,
    header_extra_pt: int,
) -> tuple[list[Placed], tuple[float, float, float], list[float]]:
    """Header across the label, then the columns. Also returns (x, next free top, width) of the
    space for the barcode, and where each column ends."""
    by_key = {s.element_key: s for s in text_slots}
    head = [by_key[HEADER_KEY]] if HEADER_KEY in by_key else []
    placed, top = _stack(head, m, m, content_w, size, prominent, header_extra_pt)
    boxes = [(m, content_w)]
    if spec.first_column_percent is not None:
        first = (content_w - COLUMN_GAP) * spec.first_column_percent / 100
        second_x = m + first + COLUMN_GAP
        boxes = [(m, first), (second_x, m + content_w - second_x)]
    ends = []
    for keys, (x0, width) in zip(spec.columns, boxes, strict=True):
        more, end = _stack(
            [by_key[k] for k in keys],
            x0,
            top,
            width,
            size,
            prominent,
            header_extra_pt,
            frozenset(spec.emphasis),
            # What moves to the bottom never shares a row with what stays.
            _first_at_bottom(keys, spec),
        )
        placed += more
        ends.append(end)
    if spec.barcode == "second_column":
        return placed, (boxes[1][0], ends[1], boxes[1][1]), ends
    return placed, (m, max(ends), content_w), ends


def _place_barcode(
    text: str, place: str, block: tuple[float, float, float], bc: float, size: float
) -> tuple[Box, Box, list[str], float]:
    """Barcode and its readable text: side by side, or one below the other inside a column."""
    x, y, width = block
    if bc > width:
        raise LayoutBlocked("the barcode is wider than its column")
    below = place == "second_column"
    hri_w = width if below else width - bc - 3 * MM
    # Allow a line break before each AI "(nn)"; the verifier ignores whitespace in the HRI.
    lines = _wrap(re.sub(r"(?<!^)\(", " (", text), FONT, size, hri_w)
    hri_h = len(lines) * size * 1.25
    top = y + size * 0.45
    if below:
        hri_top = top + bc + BARCODE_CLEAR_MM * MM
        hri = (x, hri_top, x + width, hri_top + hri_h)
        return (x, top, x + bc, top + bc), hri, lines, hri[3]
    end = top + max(bc, hri_h)
    if place == "bottom_right":
        bar_x = x + width - bc
        return (bar_x, top, bar_x + bc, top + bc), (x, top, x + hri_w, top + hri_h), lines, end
    hri = (x + bc + 3 * MM, top, x + width, top + hri_h)
    return (x, top, x + bc, top + bc), hri, lines, end


def _draw_symbol(
    c: canvas.Canvas, key: str, box: tuple[float, float, float, float], page_height: float
) -> None:
    """Shapes only, no text (ADR-038): the picture can only be judged from the pixels."""
    c.saveState()
    c.setLineCap(1)
    c.setLineJoin(1)
    for s in outline(key, box):
        path = c.beginPath()
        path.moveTo(s.points[0][0], page_height - s.points[0][1])
        for x, y in s.points[1:]:
            path.lineTo(x, page_height - y)
        if s.closed:
            path.close()
        if s.stroke is not None:
            c.setLineWidth(s.stroke)
        c.drawPath(path, stroke=int(s.stroke is not None), fill=int(s.stroke is None))
    c.restoreState()


def render_label(
    plan: SlotPlan,
    template: LabelTemplate,
    prominent: bool = False,
    header_extra_pt: int = 3,
    spec: LayoutSpec | None = None,
) -> RenderedLabel:
    """Deterministic: ReportLab invariant mode (no timestamps or random IDs) and fixed fonts."""
    layout = layout_label(plan, template, prominent, header_extra_pt, spec)
    by_key = {s.element_key: s for s in plan.slots}
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(layout.width, layout.height), invariant=1)
    c.setTitle("LabelTwin prototype label")
    c.setLineWidth(0.5)
    c.rect(1, 1, layout.width - 2, layout.height - 2)

    def flip(top: float) -> float:  # top-left origin -> ReportLab bottom-left origin
        return layout.height - top

    for p in layout.placed:
        slot = by_key[p.element_key]
        x0, top, _, bottom = p.bbox
        leading = p.size * 1.25
        if p.kind == "barcode":
            assert layout.barcode_bbox is not None and slot.text
            bx0, btop, bx1, bbot = layout.barcode_bbox
            image = render_gs1_datamatrix(slot.text, px_per_module=8)
            c.drawImage(ImageReader(io.BytesIO(image.png)), bx0, flip(bbot), bx1 - bx0, bbot - btop)
        x_text = x0
        if p.symbol_bbox is not None and slot.symbol_key is not None:
            _draw_symbol(c, slot.symbol_key, p.symbol_bbox, layout.height)
            x_text = p.symbol_bbox[2] + CAPTION_GAP
        if p.kind != "barcode":  # centred on the row; a plain text block fills its own box
            top += (bottom - top - len(p.lines) * leading) / 2
        c.setFont(p.font, p.size)
        for i, line in enumerate(p.lines):
            baseline = flip(top + (i + 1) * leading - p.size * 0.25)
            if prominent and header_extra_pt == 5 and p.element_key == "DEVICE_IDENTIFICATION":
                c.drawCentredString((p.bbox[0] + p.bbox[2]) / 2, baseline, line)
            else:
                c.drawString(x_text, baseline, line)
    c.setFont(FONT, 4.5)
    c.drawString(4 * MM, 2.2 * MM, FOOTER)
    c.showPage()
    c.save()
    pdf = buf.getvalue()
    png = pdf_to_png(pdf)
    template_spec = template.model_dump(mode="json")
    if prominent:
        template_spec["identity_header_extra_pt"] = header_extra_pt
    if spec is not None:
        template_spec["layout_choice"] = spec.model_dump(mode="json")
    return RenderedLabel(
        pdf=pdf,
        png=png,
        layout=layout,
        artifact_hash=bytes_hash(pdf),
        preview_hash=bytes_hash(png),
        template_hash=content_hash(template_spec),
    )


def pdf_to_png(pdf: bytes, dpi: int = PREVIEW_DPI) -> bytes:
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        png: bytes = doc[0].get_pixmap(dpi=dpi).tobytes("png")
    return png
