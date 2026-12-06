"""Engine 2, steps 3–6: lay out slots on the pack template and render a deterministic PDF + PNG
(system_design §3.4; FR-31…FR-35; ADR-003).

Layout rule (FR-31): try the template's max font size, step down by 0.5 pt, and if the content
still does not fit at min_font_pt, BLOCK. Text is never shrunk below the approved minimum.
Coordinates in the layout manifest are PDF points with a TOP-LEFT origin (as PyMuPDF reads them).
"""

import io
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pymupdf
import reportlab
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from labeltwin.authoring.barcode import render_gs1_datamatrix
from labeltwin.authoring.slots import Slot, SlotPlan
from labeltwin.authoring.symbols import SYMBOL_BOX_MM, cell_rect, symbol_pattern
from labeltwin.domain.catalog import LabelTemplate
from labeltwin.domain.hashing import bytes_hash, content_hash

RENDERER_VERSION = "render-0.2.0"  # 0.2.0: distinct schematic symbol patterns (ADR-022)
MM = 72 / 25.4
FONT, FONT_BOLD = "Vera", "VeraBd"  # Bitstream Vera, bundled with ReportLab (proposed ADR-016)
BARCODE_MM = {"unit": 18.0, "shelf": 24.0}
FOOTER = "Prototype - synthetic data - schematic placeholder symbols - not for clinical use"
PREVIEW_DPI = 300

_fonts_ready = False


def _register_fonts() -> None:
    global _fonts_ready
    if _fonts_ready:
        return
    base = Path(reportlab.__file__).parent / "fonts"
    pdfmetrics.registerFont(TTFont(FONT, str(base / "Vera.ttf")))
    pdfmetrics.registerFont(TTFont(FONT_BOLD, str(base / "VeraBd.ttf")))
    _fonts_ready = True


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
    plan: SlotPlan, template: LabelTemplate, prominent: bool = False, header_extra_pt: int = 3
) -> Layout:
    _register_fonts()
    w, h = template.width_mm * MM, template.height_mm * MM
    m = template.margin_mm * MM
    content_w = w - 2 * m
    text_slots = [s for s in plan.slots if s.kind != "barcode"]
    barcode = next((s for s in plan.slots if s.kind == "barcode"), None)
    bc = BARCODE_MM.get(template.pack_level.value, 18.0) * MM if barcode else 0.0
    footer_h = 6.0
    size = template.max_font_pt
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
                footer_h,
                prominent,
                header_extra_pt,
            )
        except LayoutBlocked:
            size = round(size - 0.5, 2)
    raise LayoutBlocked(
        f"content does not fit on {template.key} at the minimum {template.min_font_pt} pt; "
        "shrinking further is not allowed (FR-31)"
    )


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
) -> Layout:
    leading = size * 1.25
    gap = size * 0.45
    y = m  # running top (top-left origin)
    placed: list[Placed] = []
    for s in text_slots:
        font = FONT_BOLD if s.element_key == "DEVICE_IDENTIFICATION" else FONT
        indent = (SYMBOL_BOX_MM * MM + 2) if s.kind == "symbol" else 0.0
        text_size = (
            size + header_extra_pt
            if prominent and s.element_key == "DEVICE_IDENTIFICATION"
            else size
        )
        lines = _wrap(s.text, font, text_size, content_w - indent) or [""]
        block_h = max(
            len(lines) * text_size * 1.25, SYMBOL_BOX_MM * MM if s.kind == "symbol" else 0.0
        )
        placed.append(
            Placed(
                s.element_key,
                s.kind,
                tuple(lines),
                (m, y, m + content_w, y + block_h),
                font,
                text_size,
            )
        )
        y += block_h + gap
    barcode_bbox = hri_bbox = None
    if barcode is not None:
        hri_w = content_w - bc - 3 * MM
        # Allow a line break before each AI "(nn)"; the verifier ignores whitespace in the HRI.
        hri_lines = _wrap(re.sub(r"(?<!^)\(", " (", barcode.text), FONT, size, hri_w)
        hri_h = len(hri_lines) * leading
        block_h = max(bc, hri_h)
        top = y + gap
        barcode_bbox = (m, top, m + bc, top + bc)
        hri_bbox = (m + bc + 3 * MM, top, m + content_w, top + hri_h)
        placed.append(
            Placed(barcode.element_key, "barcode", tuple(hri_lines), hri_bbox, FONT, size)
        )
        y = top + block_h
    if y > h - m - footer_h:
        raise LayoutBlocked(f"needs {y:.1f} pt of {h - m - footer_h:.1f} pt at {size} pt")
    return Layout(w, h, size, tuple(placed), barcode_bbox, hri_bbox)


def render_label(
    plan: SlotPlan, template: LabelTemplate, prominent: bool = False, header_extra_pt: int = 3
) -> RenderedLabel:
    """Deterministic: ReportLab invariant mode (no timestamps or random IDs) and fixed fonts."""
    layout = layout_label(plan, template, prominent, header_extra_pt)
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
        x0, top, _, _ = p.bbox
        leading = p.size * 1.25
        if p.kind == "barcode":
            assert layout.barcode_bbox is not None and slot.text
            bx0, btop, bx1, bbot = layout.barcode_bbox
            image = render_gs1_datamatrix(slot.text, px_per_module=8)
            c.drawImage(ImageReader(io.BytesIO(image.png)), bx0, flip(bbot), bx1 - bx0, bbot - btop)
        x_text = x0
        if p.kind == "symbol":
            box = SYMBOL_BOX_MM * MM
            c.setDash(1, 1)
            c.rect(x0, flip(top + box), box, box)
            c.setDash()
            # Schematic placeholder pattern, one per symbol (ADR-022): shapes only, no text.
            for cell in sorted(symbol_pattern(slot.symbol_key)) if slot.symbol_key else []:
                cx0, ctop, cx1, cbot = cell_rect(x0, top, cell)
                c.rect(cx0, flip(cbot), cx1 - cx0, cbot - ctop, stroke=0, fill=1)
            x_text = x0 + box + 2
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
