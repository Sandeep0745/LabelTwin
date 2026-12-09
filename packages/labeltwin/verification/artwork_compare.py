"""Compare an APPROVED and a REVISED label PDF (FR-46, ADR-030; case study approach #4).

Descriptive, not a verdict on acceptability: it lists what differs between the two files, in four
categories, and draws each difference on both pages.

- text: the words of both text layers are aligned with a sequence diff (TEXT_ADDED / _REMOVED /
  _CHANGED). A removed and an added run with the same words are one move, not a delete and an add.
- layout: text present in both whose position moved more than the tolerance (TEXT_MOVED), and a
  barcode that moved (BARCODE_MOVED), with the shift in mm.
- barcode: the GS1 DataMatrix decoded from each page's pixels, compared by application identifier.
- graphic: pixels that differ outside the text boxes and the barcode (already compared), grouped
  into areas; this catches a swapped symbol picture.

What cannot be compared is stated as a note and the verdict is INCOMPLETE, never "no differences":
pages of different size (no positions or pixels), a page without a text layer (no OCR), more than
one page (page 1 only). Deterministic: no AI, no network.
"""

import io
import math
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Any, Literal

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFont

from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification.barcode import BarcodeNotFound, DecodedSymbol, decode_gs1_datamatrix
from labeltwin.verification.upload_check import normalise, open_pdf

COMPARER_VERSION = "artwork-compare-0.1.0"
Category = Literal["text", "layout", "barcode", "graphic"]
Box = tuple[float, float, float, float]  # x0, y0, x1, y1 in points, top-left origin

MOVE_TOLERANCE_MM = 0.5
PAGE_SIZE_TOLERANCE_PT = 0.5
BARCODE_DPI = 300
PIXEL_DPI = 150  # graphic comparison and overlays
PIXEL_LEVEL = 48  # grey-level difference (0-255) that counts as a changed pixel
CELL_MM = 1.0  # changed pixels are counted per cell of this size ...
CELL_MIN_PIXELS = 3  # ... and a cell with at least this many is a changed area
MASK_PAD_PT = 1.0  # text boxes are widened by this much before they are masked out
MAX_PIXELS = 40_000_000
PT_PER_MM = 72 / 25.4

_ORDER: dict[Category, int] = {"text": 0, "layout": 1, "barcode": 2, "graphic": 3}
_AI_ORDER = {"01": 0, "11": 1, "17": 2, "10": 3, "21": 4}
_AI_NAME = {
    "01": "GTIN",
    "11": "production date",
    "17": "expiry date",
    "10": "lot",
    "21": "serial",
}


@dataclass(frozen=True)
class ArtworkChange:
    category: Category
    code: str
    message: str
    approved: str | None = None
    revised: str | None = None
    approved_box: Box | None = None
    revised_box: Box | None = None
    shift_mm: float | None = None
    ai: str | None = None  # barcode application identifier, for BARCODE_CHANGED

    def as_dict(self) -> dict[str, Any]:
        return {
            "category": self.category,
            "code": self.code,
            "message": self.message,
            "approved": self.approved,
            "revised": self.revised,
            "approved_box": list(self.approved_box) if self.approved_box else None,
            "revised_box": list(self.revised_box) if self.revised_box else None,
            "shift_mm": self.shift_mm,
            "ai": self.ai,
        }


@dataclass(frozen=True)
class Note:
    code: str
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message}


@dataclass(frozen=True)
class ComparisonReport:
    approved_sha256: str
    revised_sha256: str
    approved_page_mm: tuple[float, float]
    revised_page_mm: tuple[float, float]
    text_compared: bool
    layout_compared: bool
    changes: tuple[ArtworkChange, ...]
    notes: tuple[Note, ...]
    approved_overlay_png: bytes
    revised_overlay_png: bytes
    comparer_version: str = COMPARER_VERSION
    # The pages without marks, for a before/after view; they travel separately like the overlays.
    approved_page_png: bytes = b""
    revised_page_png: bytes = b""
    move_tolerance_mm: float = MOVE_TOLERANCE_MM

    @property
    def verdict(self) -> str:
        if self.changes:
            return "DIFFERENCES_FOUND"
        return "INCOMPLETE" if self.notes else "NO_DIFFERENCES_FOUND"

    def as_dict(self) -> dict[str, Any]:
        """The report without the two overlay images (they travel separately)."""
        return {
            "approved_sha256": self.approved_sha256,
            "revised_sha256": self.revised_sha256,
            "verdict": self.verdict,
            "comparer_version": self.comparer_version,
            "approved_page_mm": list(self.approved_page_mm),
            "revised_page_mm": list(self.revised_page_mm),
            "text_compared": self.text_compared,
            "layout_compared": self.layout_compared,
            "move_tolerance_mm": self.move_tolerance_mm,
            "counts": {c: sum(x.category == c for x in self.changes) for c in _ORDER},
            "changes": [c.as_dict() for c in self.changes],
            "notes": [n.as_dict() for n in self.notes],
        }


# ---- reading a page ----


@dataclass(frozen=True)
class _Word:
    text: str
    box: Box
    line: tuple[int, int]  # (block, line) in its own file


@dataclass(frozen=True)
class _Page:
    sha256: str
    pages: int
    width: float
    height: float
    words: tuple[_Word, ...]
    barcode: DecodedSymbol | None
    barcode_box: Box | None
    barcode_error: str | None
    grey: np.ndarray[Any, np.dtype[np.uint8]]  # PIXEL_DPI rendering
    rgb: Image.Image


def _dpi(page: pymupdf.Page, wanted: int) -> int:
    inches = (page.rect.width / 72) * (page.rect.height / 72)
    return max(72, min(wanted, int((MAX_PIXELS / max(inches, 1e-6)) ** 0.5)))


def _read(pdf: bytes) -> _Page:
    with open_pdf(pdf) as doc:
        page = doc[0]
        words = []
        for x0, y0, x1, y1, w, block, line, _ in page.get_text("words", sort=True):
            text = normalise(w)
            if text:
                words.append(_Word(text, (x0, y0, x1, y1), (block, line)))
        dpi = _dpi(page, BARCODE_DPI)
        png = page.get_pixmap(dpi=dpi).tobytes("png")
        sym: DecodedSymbol | None = None
        box: Box | None = None
        error: str | None = None
        try:
            sym = decode_gs1_datamatrix(png)
            if sym.position is not None:
                box = _scale(sym.position, 72 / dpi)
        except BarcodeNotFound as exc:
            error = str(exc)
        pix_dpi = _dpi(page, PIXEL_DPI)
        gray = page.get_pixmap(dpi=pix_dpi, colorspace=pymupdf.csGRAY, alpha=False)
        grey = np.frombuffer(gray.samples, dtype=np.uint8).reshape(gray.height, gray.stride)
        rgb = Image.open(io.BytesIO(page.get_pixmap(dpi=pix_dpi, alpha=False).tobytes("png")))
        return _Page(
            bytes_hash(pdf),
            doc.page_count,
            page.rect.width,
            page.rect.height,
            tuple(words),
            sym,
            box,
            error,
            grey[:, : gray.width].copy(),
            rgb.convert("RGB"),
        )


def _scale(box: tuple[float, float, float, float], k: float) -> Box:
    return (box[0] * k, box[1] * k, box[2] * k, box[3] * k)


def _union(boxes: Sequence[Box]) -> Box:
    return (
        round(min(b[0] for b in boxes), 1),
        round(min(b[1] for b in boxes), 1),
        round(max(b[2] for b in boxes), 1),
        round(max(b[3] for b in boxes), 1),
    )


def _shift_mm(a: Box, b: Box) -> float:
    return math.hypot(b[0] - a[0], b[1] - a[1]) / PT_PER_MM


def _centre_shift_mm(a: Box, b: Box) -> float:
    """For the barcode: a symbol with less data is smaller but sits in the same place."""
    dx = (b[0] + b[2]) / 2 - (a[0] + a[2]) / 2
    dy = (b[1] + b[3]) / 2 - (a[1] + a[3]) / 2
    return math.hypot(dx, dy) / PT_PER_MM


def _mm(v: float) -> float:
    return round(v / PT_PER_MM, 1)


# ---- the comparison ----


def compare_artwork(
    approved: bytes, revised: bytes, *, move_tolerance_mm: float = MOVE_TOLERANCE_MM
) -> ComparisonReport:
    """Compare page 1 of each file. Raises UploadError for a file that is not a readable PDF."""
    a, b = _read(approved), _read(revised)
    notes: list[Note] = []
    if a.pages > 1 or b.pages > 1:
        notes.append(
            Note(
                "MULTI_PAGE",
                f"only page 1 was compared (approved has {a.pages}, revised has {b.pages} pages)",
            )
        )
    same_size = (
        abs(a.width - b.width) <= PAGE_SIZE_TOLERANCE_PT
        and abs(a.height - b.height) <= PAGE_SIZE_TOLERANCE_PT
    )
    if not same_size:
        notes.append(
            Note(
                "PAGE_SIZE_DIFFERS",
                f"the pages differ in size ({_mm(a.width)} x {_mm(a.height)} mm vs "
                f"{_mm(b.width)} x {_mm(b.height)} mm): text and barcode were compared, "
                "positions and graphics were not",
            )
        )
    text_compared = bool(a.words) and bool(b.words)
    if not text_compared:
        which = " and ".join(n for n, p in (("approved", a), ("revised", b)) if not p.words)
        notes.append(
            Note(
                "NO_TEXT_LAYER",
                f"the {which} page has no text layer (a scan or outlined text): text was not "
                "compared word by word (no OCR); any text difference shows only as a graphic one",
            )
        )
    changes: list[ArtworkChange] = []
    if text_compared:
        changes += _text_changes(a.words, b.words, same_size, move_tolerance_mm)
    changes += _barcode_changes(a, b, same_size, move_tolerance_mm)
    if same_size:
        changes += _graphic_changes(a, b, text_compared)
    changes.sort(key=_sort_key)
    return ComparisonReport(
        a.sha256,
        b.sha256,
        (_mm(a.width), _mm(a.height)),
        (_mm(b.width), _mm(b.height)),
        text_compared,
        same_size,
        tuple(changes),
        tuple(notes),
        _overlay(a, changes, "approved"),
        _overlay(b, changes, "revised"),
        approved_page_png=_png(a.rgb),
        revised_page_png=_png(b.rgb),
        move_tolerance_mm=move_tolerance_mm,
    )


def _sort_key(c: ArtworkChange) -> tuple[int, float, float, str, tuple[int, str]]:
    box = c.revised_box or c.approved_box or (0.0, 0.0, 0.0, 0.0)
    return (_ORDER[c.category], box[1], box[0], c.code, _ai_key(c.ai or ""))


# ---- text and text moves ----


@dataclass
class _Segment:
    words: list[_Word]
    paired: bool = False

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)


def _text_changes(
    a: Sequence[_Word], b: Sequence[_Word], same_size: bool, tol: float
) -> list[ArtworkChange]:
    sm = SequenceMatcher(None, [w.text for w in a], [w.text for w in b], autojunk=False)
    equal: list[tuple[_Word, _Word]] = []
    edits: list[tuple[_Segment | None, _Segment | None]] = []  # (removed, added)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            equal += zip(a[i1:i2], b[j1:j2], strict=True)
        else:
            edits.append(
                (
                    _Segment(list(a[i1:i2])) if i2 > i1 else None,
                    _Segment(list(b[j1:j2])) if j2 > j1 else None,
                )
            )
    out: list[ArtworkChange] = []
    # The same words removed in one place and added in another: one move.
    removed = [r for r, _ in edits if r is not None]
    added = [s for _, s in edits if s is not None]
    for r in removed:
        s = next((s for s in added if not s.paired and s.text == r.text), None)
        if s is None:
            continue
        r.paired = s.paired = True
        ra, sb = _union([w.box for w in r.words]), _union([w.box for w in s.words])
        if same_size and _shift_mm(ra, sb) > tol:
            out.append(_moved(r.text, ra, sb))
    touched_a: set[tuple[int, int]] = set()
    touched_b: set[tuple[int, int]] = set()
    for old, new in edits:
        rm = old if old is not None and not old.paired else None
        ad = new if new is not None and not new.paired else None
        if rm is not None:
            touched_a |= {w.line for w in rm.words}
        if ad is not None:
            touched_b |= {w.line for w in ad.words}
        if rm is not None and ad is not None:
            case_only = rm.text.casefold() == ad.text.casefold()
            out.append(
                ArtworkChange(
                    "text",
                    "TEXT_CHANGED",
                    "capitalisation only" if case_only else "the text was changed",
                    rm.text,
                    ad.text,
                    _union([w.box for w in rm.words]),
                    _union([w.box for w in ad.words]),
                )
            )
        elif rm is not None:
            out.append(
                ArtworkChange(
                    "text",
                    "TEXT_REMOVED",
                    "the text is not in the revised artwork",
                    rm.text,
                    None,
                    _union([w.box for w in rm.words]),
                )
            )
        elif ad is not None:
            out.append(
                ArtworkChange(
                    "text",
                    "TEXT_ADDED",
                    "the text is new in the revised artwork",
                    None,
                    ad.text,
                    None,
                    _union([w.box for w in ad.words]),
                )
            )
    if same_size:
        out += _equal_moves(equal, touched_a, touched_b, tol)
    return out


def _moved(text: str, a: Box, b: Box) -> ArtworkChange:
    shift = round(_shift_mm(a, b), 2)
    return ArtworkChange(
        "layout",
        "TEXT_MOVED",
        f"the text moved {shift} mm",
        text,
        text,
        a,
        b,
        shift,
    )


def _equal_moves(
    pairs: Sequence[tuple[_Word, _Word]],
    touched_a: set[tuple[int, int]],
    touched_b: set[tuple[int, int]],
    tol: float,
) -> list[ArtworkChange]:
    """Unchanged words that moved, one entry per line (approved line -> revised line), measured
    at the start of the run. Re-set text (another font or spacing) moves each word by a slightly
    different amount, so words are grouped by line, not by an identical shift. Words on a line
    that also has a text edit are left out: they reflowed because of that edit, already shown."""
    groups: list[list[tuple[_Word, _Word]]] = []
    for wa, wb in pairs:
        if wa.line in touched_a or wb.line in touched_b:
            continue
        if _shift_mm(wa.box, wb.box) <= tol:
            continue
        if groups:
            pa, pb = groups[-1][-1]
            if pa.line == wa.line and pb.line == wb.line:
                groups[-1].append((wa, wb))
                continue
        groups.append([(wa, wb)])
    return [
        _moved(
            " ".join(wa.text for wa, _ in g),
            _union([wa.box for wa, _ in g]),
            _union([wb.box for _, wb in g]),
        )
        for g in groups
    ]


# ---- barcode ----


def _ai_key(ai: str) -> tuple[int, str]:
    return (_AI_ORDER.get(ai, 9), ai)


def _barcode_changes(a: _Page, b: _Page, same_size: bool, tol: float) -> list[ArtworkChange]:
    sa, sb = a.barcode, b.barcode
    if sa is None and sb is None:
        return []
    if sb is None:
        return [
            ArtworkChange(
                "barcode",
                "BARCODE_UNREADABLE",
                "the approved artwork's DataMatrix could not be decoded in the revised artwork "
                f"(removed or damaged: {b.barcode_error})",
                sa.decoder_hri if sa else None,
                None,
                a.barcode_box,
            )
        ]
    if sa is None:
        return [
            ArtworkChange(
                "barcode",
                "BARCODE_ADDED",
                "the revised artwork has a DataMatrix the approved one does not "
                f"(none decoded: {a.barcode_error})",
                None,
                sb.decoder_hri,
                None,
                b.barcode_box,
            )
        ]
    out: list[ArtworkChange] = []
    if sa.is_gs1 != sb.is_gs1:
        out.append(
            ArtworkChange(
                "barcode",
                "BARCODE_CHANGED",
                "GS1 DataMatrix became a plain DataMatrix (no FNC1)"
                if sa.is_gs1
                else "plain DataMatrix became a GS1 DataMatrix",
                sa.decoder_hri,
                sb.decoder_hri,
                approved_box=a.barcode_box,
                revised_box=b.barcode_box,
            )
        )
    elif sa.elements is not None and sb.elements is not None:
        for ai in sorted(set(sa.elements) | set(sb.elements), key=_ai_key):
            old, new = sa.elements.get(ai), sb.elements.get(ai)
            if old != new:
                name = _AI_NAME.get(ai, "data")
                what = "removed" if new is None else "added" if old is None else "changed"
                out.append(
                    ArtworkChange(
                        "barcode",
                        "BARCODE_CHANGED",
                        f"barcode {name} ({ai}) {what}",
                        old,
                        new,
                        ai=ai,
                        approved_box=a.barcode_box,
                        revised_box=b.barcode_box,
                    )
                )
    elif sa.raw != sb.raw:
        out.append(
            ArtworkChange(
                "barcode",
                "BARCODE_CHANGED",
                "the barcode data changed",
                sa.decoder_hri,
                sb.decoder_hri,
                approved_box=a.barcode_box,
                revised_box=b.barcode_box,
            )
        )
    if same_size and a.barcode_box and b.barcode_box:
        shift = _centre_shift_mm(a.barcode_box, b.barcode_box)
        if shift > tol:
            out.append(
                ArtworkChange(
                    "layout",
                    "BARCODE_MOVED",
                    f"the barcode moved {round(shift, 2)} mm",
                    None,
                    None,
                    shift_mm=round(shift, 2),
                    approved_box=a.barcode_box,
                    revised_box=b.barcode_box,
                )
            )
    return out


# ---- graphics ----


def _graphic_changes(a: _Page, b: _Page, mask_text: bool) -> list[ArtworkChange]:
    h = min(a.grey.shape[0], b.grey.shape[0])
    w = min(a.grey.shape[1], b.grey.shape[1])
    diff = np.abs(a.grey[:h, :w].astype(np.int16) - b.grey[:h, :w].astype(np.int16)) > PIXEL_LEVEL
    px_per_pt = w / a.width
    masks: list[Box] = [x for x in (a.barcode_box, b.barcode_box) if x is not None]
    if mask_text:
        masks += [wd.box for wd in (*a.words, *b.words)]
    for x0, y0, x1, y1 in masks:
        p = MASK_PAD_PT
        diff[
            max(0, int((y0 - p) * px_per_pt)) : int(math.ceil((y1 + p) * px_per_pt)),
            max(0, int((x0 - p) * px_per_pt)) : int(math.ceil((x1 + p) * px_per_pt)),
        ] = False
    cell = max(2, round(CELL_MM * PT_PER_MM * px_per_pt))
    rows, cols = math.ceil(h / cell), math.ceil(w / cell)
    padded = np.zeros((rows * cell, cols * cell), dtype=np.int32)
    padded[:h, :w] = diff
    counts = padded.reshape(rows, cell, cols, cell).sum(axis=(1, 3))
    hot = counts >= CELL_MIN_PIXELS
    seen = np.zeros_like(hot)
    out = []
    for r0, c0 in zip(*np.nonzero(hot), strict=True):
        if seen[r0, c0]:
            continue
        stack, cells = [(int(r0), int(c0))], []
        seen[r0, c0] = True
        while stack:
            r, c = stack.pop()
            cells.append((r, c))
            for dr in (-1, 0, 1):
                for dc in (-1, 0, 1):
                    nr, nc = r + dr, c + dc
                    if 0 <= nr < rows and 0 <= nc < cols and hot[nr, nc] and not seen[nr, nc]:
                        seen[nr, nc] = True
                        stack.append((nr, nc))
        k = cell / px_per_pt
        box = _union(
            [
                (
                    min(c for _, c in cells) * k,
                    min(r for r, _ in cells) * k,
                    min((max(c for _, c in cells) + 1) * k, a.width),
                    min((max(r for r, _ in cells) + 1) * k, a.height),
                )
            ]
        )
        area = round((box[2] - box[0]) * (box[3] - box[1]) / PT_PER_MM**2, 1)
        out.append(
            ArtworkChange(
                "graphic",
                "GRAPHIC_CHANGED",
                f"non-text artwork differs in this area (about {area} mm²)",
                None,
                None,
                box,
                box,
            )
        )
    return out


# ---- overlays ----

COLOURS: dict[str, tuple[int, int, int]] = {
    "TEXT_ADDED": (22, 163, 74),
    "TEXT_REMOVED": (185, 28, 28),
    "TEXT_CHANGED": (234, 88, 12),
    "TEXT_MOVED": (37, 99, 235),
    "BARCODE_MOVED": (37, 99, 235),
    "BARCODE_CHANGED": (147, 51, 234),
    "BARCODE_ADDED": (147, 51, 234),
    "BARCODE_UNREADABLE": (147, 51, 234),
    "GRAPHIC_CHANGED": (219, 39, 119),
}


def _overlay(p: _Page, changes: Sequence[ArtworkChange], side: str) -> bytes:
    """The page with every change drawn where it is on this side, numbered as in the list.
    Changes sharing a box (several barcode fields) share one outline and one tag ('2,3')."""
    img = p.rgb.copy().convert("RGBA")
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    k = img.width / p.width
    size = max(14, round(img.width / 35))
    font = ImageFont.load_default(size=size)
    boxes: dict[Box, list[tuple[int, ArtworkChange]]] = {}
    for n, c in enumerate(changes, 1):
        box = c.approved_box if side == "approved" else c.revised_box
        if box is not None:
            boxes.setdefault(box, []).append((n, c))
    pad = 2
    for box, items in boxes.items():
        r, g, b = COLOURS[items[0][1].code]
        x0, y0, x1, y1 = (v * k for v in box)
        draw.rectangle(
            (x0 - pad, y0 - pad, x1 + pad, y1 + pad),
            outline=(r, g, b, 255),
            fill=(r, g, b, 40),
            width=3,
        )
        tag = ",".join(str(n) for n, _ in items)
        tx, ty = x0 - pad, max(0.0, y0 - pad - size - 4)
        left, top, right, bottom = draw.textbbox((tx, ty), tag, font=font)
        draw.rectangle((left - 2, top - 1, right + 2, bottom + 1), fill=(255, 255, 255, 230))
        draw.text((tx, ty), tag, fill=(r, g, b, 255), font=font)
    return _png(Image.alpha_composite(img, layer).convert("RGB"))


def _png(image: Image.Image) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG", optimize=False)
    return buf.getvalue()
