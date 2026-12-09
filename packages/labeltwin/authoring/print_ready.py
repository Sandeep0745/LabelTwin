"""Print-ready export of a released label (scorecard phase 4, FR-81, ADR-053).

The released artwork is placed UNCHANGED (as a vector page, not a picture) on a larger sheet with
what a printer needs: a TrimBox at the label's edge, a BleedBox 3 mm outside it, crop marks outside
the bleed, and a slug line naming the revision, the artwork hash and the signatures. A preflight
runs on the artwork first: one page, every font that text uses embedded, live text, pictures at
MIN_IMAGE_DPI, and barcode modules drawn with whole pixels and printed wide enough. No step
changes the label.

The artwork has no element closer than its margin to the edge, so the bleed is plain paper; this is
said on the sheet. No colour management (CMYK, ICC output intent) and no PDF/X claim.
"""

from dataclasses import dataclass
from pathlib import Path

import pymupdf
import reportlab

MM = 72 / 25.4
BLEED_MM = 3.0
MARK_MM = 5.0  # length of a crop mark
MARK_GAP_MM = 1.0  # between the bleed edge and a crop mark
SLUG_PT, SLUG_LEADING = 5.5, 8.0
MIN_IMAGE_DPI = 300  # continuous-tone pictures
# Black-and-white barcode pictures: each module drawn with whole image pixels, and printed at least
# as wide as the smallest X-dimension the GS1 General Specifications allow for a healthcare Data
# Matrix (0.254 mm; check against the current edition before relying on it).
MIN_MODULE_PX = 4
MIN_MODULE_MM = 0.254
MARK_PT = 0.25
_FONT = Path(reportlab.__file__).parent / "fonts" / "Vera.ttf"  # embedded, as on the label


@dataclass(frozen=True)
class PreflightCheck:
    code: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class Preflight:
    checks: tuple[PreflightCheck, ...]

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def as_list(self) -> list[dict[str, object]]:
        return [{"code": c.code, "passed": c.passed, "detail": c.detail} for c in self.checks]


def _module_px(pix: pymupdf.Pixmap) -> int:
    """Narrowest run of one colour along sampled rows: the pixels per barcode module."""
    data, n, w = pix.samples, pix.n, pix.width
    narrowest = w
    for y in range(0, pix.height, max(1, pix.height // 40)):
        row = data[y * w * n : (y + 1) * w * n : n]
        run = 1
        for a, b in zip(row, row[1:], strict=False):
            if a == b:
                run += 1
            else:
                narrowest, run = min(narrowest, run), 1
    return int(narrowest)


def _font_key(name: str) -> str:
    """'AAAAAA+BitstreamVeraSans-Roman' and 'Bitstream Vera Sans Roman' are the same font."""
    return "".join(ch for ch in name.split("+")[-1].lower() if ch.isalnum())


def preflight(pdf: bytes) -> Preflight:
    """Checks a printer would run on the artwork before plating."""
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        checks = [PreflightCheck("ONE_PAGE", doc.page_count == 1, f"{doc.page_count} page(s)")]
        page = doc[0]
        spans = [
            span
            for block in page.get_text("dict")["blocks"]
            for line in block.get("lines", [])
            for span in line["spans"]
        ]
        used = {_font_key(span["font"]): span["font"] for span in spans}
        fonts = page.get_fonts(full=True)  # (xref, ext, type, basefont, ...); "n/a": not embedded
        embedded = {_font_key(f[3]) for f in fonts if f[1] not in ("", "n/a")}
        unused = sorted({f[3] for f in fonts if _font_key(f[3]) not in used})
        loose = sorted(name for key, name in used.items() if key not in embedded)
        detail = (
            f"not embedded: {', '.join(loose)}"
            if loose
            else f"used: {', '.join(sorted(used.values()))}"
        )
        if unused:
            detail += f"; listed but used by no text: {', '.join(unused)}"
        checks.append(PreflightCheck("FONTS_EMBEDDED", bool(used) and not loose, detail))
        checks.append(
            PreflightCheck("LIVE_TEXT", bool(spans), f"{len(spans)} text runs" if spans else "none")
        )
        photo_dpi: list[float] = []
        modules: list[tuple[int, float]] = []  # (pixels per module, printed module mm)
        for img in page.get_images(full=True):
            pix = pymupdf.Pixmap(doc, img[0])
            for rect in page.get_image_rects(img[0]):
                dpi = min(pix.width / (rect.width / 72), pix.height / (rect.height / 72))
                if len(set(pix.samples[:: pix.n])) <= 2:  # black and white: a barcode
                    px = _module_px(pix)
                    modules.append((px, px / dpi * 25.4))
                else:
                    photo_dpi.append(dpi)
        checks.append(
            PreflightCheck(
                "IMAGE_RESOLUTION",
                all(d >= MIN_IMAGE_DPI for d in photo_dpi),
                f"lowest {min(photo_dpi):.0f} dpi (need {MIN_IMAGE_DPI})"
                if photo_dpi
                else "no continuous-tone images",
            )
        )
        checks.append(
            PreflightCheck(
                "BARCODE_MODULES",
                all(px >= MIN_MODULE_PX and mm >= MIN_MODULE_MM for px, mm in modules),
                "; ".join(f"{px} px and {mm:.2f} mm per module" for px, mm in modules)
                + f" (need whole pixels, at least {MIN_MODULE_PX} px and {MIN_MODULE_MM} mm)"
                if modules
                else "no barcode images",
            )
        )
    return Preflight(tuple(checks))


def _wrap(slug: list[str], width: float) -> list[str]:
    """Every slug line inside the sheet: long ones break between words."""
    font, out = pymupdf.Font(fontfile=str(_FONT)), []
    for text in slug:
        line = ""
        for word in text.split(" "):
            trial = f"{line} {word}" if line else word
            if line and font.text_length(trial, fontsize=SLUG_PT) > width:
                out.append(line)
                line = "  " + word
            else:
                line = trial
        out.append(line)
    return out


def trim_offset() -> float:
    """Distance from the sheet edge to the label's edge, in pt."""
    return (BLEED_MM + MARK_GAP_MM + MARK_MM + 2) * MM


def build_print_ready(label_pdf: bytes, slug: list[str]) -> bytes:
    with pymupdf.open(stream=label_pdf, filetype="pdf") as src:
        w, h = src[0].rect.width, src[0].rect.height
        off, bleed = trim_offset(), BLEED_MM * MM
        width = w + 2 * off
        lines = _wrap(slug, width - 2 * off)
        out = pymupdf.open()
        page = out.new_page(width=width, height=h + 2 * off + len(lines) * SLUG_LEADING + 6)
        trim = pymupdf.Rect(off, off, off + w, off + h)
        page.show_pdf_page(trim, src, 0)
    page.set_bleedbox(
        pymupdf.Rect(trim.x0 - bleed, trim.y0 - bleed, trim.x1 + bleed, trim.y1 + bleed)
    )
    page.set_trimbox(trim)
    near, far = bleed + MARK_GAP_MM * MM, bleed + (MARK_GAP_MM + MARK_MM) * MM
    shape = page.new_shape()
    for x, sx in ((trim.x0, -1), (trim.x1, 1)):
        for y, sy in ((trim.y0, -1), (trim.y1, 1)):
            shape.draw_line((x + sx * near, y), (x + sx * far, y))  # horizontal, on the trim line
            shape.draw_line((x, y + sy * near), (x, y + sy * far))  # vertical
    shape.finish(color=(0, 0, 0), width=MARK_PT, closePath=False)
    shape.commit()
    top = trim.y1 + off
    for i, line in enumerate(lines):
        page.insert_text(
            (trim.x0, top + i * SLUG_LEADING),
            line,
            fontsize=SLUG_PT,
            fontname="vera",
            fontfile=str(_FONT),
        )
    data: bytes = out.tobytes(garbage=3, deflate=True, no_new_id=True)
    out.close()
    return data
