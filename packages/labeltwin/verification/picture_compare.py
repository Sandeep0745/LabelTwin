"""Compare two artworks of which at least one is a PICTURE (PNG, JPEG) (FR-79, ADR-049).

Two PDFs go to `artwork_compare` unchanged. With a picture, the revised side is laid exactly over
the approved page first. Then one idea keeps reading mistakes out of the result: **where the print
looks the same, the text is the same.** OCR only says what stands at the places that look different.

What cannot be judged is a note, so the verdict is INCOMPLETE and never "no differences".
"""

import io
import math
from collections.abc import Sequence
from dataclasses import dataclass, fields, replace
from difflib import SequenceMatcher

import numpy as np
from PIL import Image, ImageFilter

from labeltwin.authoring.render import PREVIEW_DPI
from labeltwin.domain.hashing import bytes_hash
from labeltwin.verification import artwork_compare as ac
from labeltwin.verification import live_scan as ls
from labeltwin.verification.artwork_compare import ArtworkChange, Box, ComparisonReport, Note
from labeltwin.verification.picture import (
    Rgb,
    is_picture,
    lay_over,
    open_picture,
    own_size,
    page_pdf,
    png,
)
from labeltwin.verification.upload_check import OCR_DPI, TESSDATA, normalise, open_pdf

COMPARER_VERSION = "picture-compare-0.1.0"
MOVE_TOLERANCE_MM = 1.0  # positions read from a picture are less exact than in a PDF
SAME_SHAPE = 0.02  # difference in width : height up to which a picture counts as the whole page
K = ls.FINE_DPI / 72
WORD_PAD = 2.0  # pt around a word
MISREAD = 0.6  # an unclear word this similar to the approved one is called unclear, not changed
INK = 0.35  # darker than this is print (0 white, 1 black)
UNREADABLE = "(not readable)"
REACH = 5  # pixels (0.6 mm) print may be displaced before it counts as another graphic
PRINT_GAP = 0.45  # ... and how different it must be, as a share of full black

Grey = ls.Grey


def compare_files(approved: bytes, revised: bytes) -> ComparisonReport:
    if not is_picture(approved) and not is_picture(revised):
        return ac.compare_artwork(approved, revised)
    return _compare(approved, revised)


@dataclass(frozen=True)
class _Side:
    sha256: str
    image: Rgb  # page 1, straight
    size: tuple[float, float]  # pt
    pages: int
    words: tuple[ac._Word, ...] | None  # from the text layer; None: only OCR can tell


def _pdf_side(pdf: bytes) -> _Side:
    page = ac._read(pdf)
    with open_pdf(pdf) as doc:
        dpi = ac._dpi(doc[0], PREVIEW_DPI)
        data = doc[0].get_pixmap(dpi=dpi, alpha=False).tobytes("png")
    image = Image.open(io.BytesIO(data)).convert("RGB")
    size = (page.width, page.height)
    return _Side(page.sha256, image, size, page.pages, page.words or None)


def _side(data: bytes) -> _Side:
    if not is_picture(data):
        return _pdf_side(data)
    image = open_picture(data)
    return _Side(bytes_hash(data), image, own_size(image), 1, None)


def _preview(side: _Side) -> bytes:
    """The page at PREVIEW_DPI, as the scanner's reference wants it."""
    w, h = (max(1, round(v * PREVIEW_DPI / 72)) for v in side.size)
    buf = io.BytesIO()
    side.image.resize((w, h), Image.Resampling.LANCZOS).save(buf, format="PNG")
    return buf.getvalue()


def _laid_over(picture: _Side, base: _Side) -> _Side | None:
    """`picture` as a page of the size of `base`, or None if the two cannot be laid together."""
    flat: Rgb | None = None
    try:
        flat = lay_over(picture.image, ls.prepare(_preview(base), None), base.size)
    except ValueError:  # no barcode to hold on to
        flat = None
    if flat is None:
        a, b = base.size[0] / base.size[1], picture.image.width / picture.image.height
        if abs(a / b - 1) > SAME_SHAPE:
            return None
        flat = picture.image
    return replace(picture, image=flat, size=base.size)


def _compare(approved: bytes, revised: bytes) -> ComparisonReport:
    a, b = _side(approved), _side(revised)
    notes: list[Note] = [
        Note(
            "PICTURE_COMPARED",
            "at least one file is a picture. It was laid over the other page and compared as a "
            "picture; text was read by OCR only where the print differs. Very small differences "
            "can be missed, and a word can be misread",
        )
    ]
    if a.pages > 1 or b.pages > 1:
        notes.append(Note("MULTI_PAGE", "only page 1 was compared"))
    if a.words is None and b.words is not None:  # the PDF gives the exact page
        moved = _laid_over(a, b)
        a = moved or a
    else:
        moved = _laid_over(b, a)
        b = moved or b
    together = moved is not None
    pa, pb = _page(a), _page(b)
    changes: list[ArtworkChange] = []
    if together:
        found = _Prints(pa, pb)
        changes += found.text(MOVE_TOLERANCE_MM)
        if found.level < ls.CLEAR:
            notes.append(
                Note("PICTURE_UNCLEAR", "the picture is not sharp enough to judge small print")
            )
        if found.unclear:
            notes.append(
                Note(
                    "PRINT_UNCLEAR",
                    "not clear enough to say whether it is the same, check by eye: "
                    + "; ".join(found.unclear[:8])
                    + (" ..." if len(found.unclear) > 8 else ""),
                )
            )
        changes += ac._barcode_changes(pa, pb, True, MOVE_TOLERANCE_MM)
        changes += found.graphics(changes)
    else:
        notes.append(
            Note(
                "NOT_ALIGNED",
                "the two labels could not be laid over each other, so only the barcode was "
                "compared: the layout is another one, or the picture does not show the whole label",
            )
        )
        changes += ac._barcode_changes(pa, pb, False, MOVE_TOLERANCE_MM)
    changes.sort(key=ac._sort_key)
    return ComparisonReport(
        a.sha256,
        b.sha256,
        (ac._mm(a.size[0]), ac._mm(a.size[1])),
        (ac._mm(b.size[0]), ac._mm(b.size[1])),
        together,
        together,
        tuple(changes),
        tuple(notes),
        ac._overlay(pa, changes, "approved"),
        ac._overlay(pb, changes, "revised"),
        COMPARER_VERSION,
        png(a.image),
        png(b.image),
        MOVE_TOLERANCE_MM,
    )


@dataclass(frozen=True)
class _Read(ac._Page):
    has_text_layer: bool = False


def _page(side: _Side) -> _Read:
    page = ac._read(page_pdf(side.image, side.size))
    words = side.words if side.words is not None else _ocr(side)
    values = {f.name: getattr(page, f.name) for f in fields(page)}
    return _Read(**{**values, "words": words}, has_text_layer=side.words is not None)


def _ocr(side: _Side) -> tuple[ac._Word, ...]:
    out = []
    with open_pdf(page_pdf(side.image, side.size)) as doc:
        page = doc[0]
        try:
            tp = page.get_textpage_ocr(
                language="eng", dpi=OCR_DPI, full=True, tessdata=str(TESSDATA)
            )
        except (RuntimeError, ValueError):  # no usable Tesseract: the pictures still speak
            return ()
        for x0, y0, x1, y1, w, block, line, _ in page.get_text("words", textpage=tp):
            text = normalise(w)
            if text:
                out.append(ac._Word(text, (x0, y0, x1, y1), (block, line)))
    return tuple(out)


# ---- the two pages as pictures ----


def _ink(image: Rgb, size: tuple[float, float]) -> Grey:
    """Print from 0 (paper) to 1 (black) at FINE_DPI, with uneven light taken out."""
    w, h = (max(8, round(v * K)) for v in size)
    by = Image.Resampling.BOX if image.width >= w else Image.Resampling.BICUBIC
    grey = image.convert("L").resize((w, h), by)
    cell = 24
    tiny = (max(2, math.ceil(w / cell)), max(2, math.ceil(h / cell)))
    paper = grey.filter(ImageFilter.MaxFilter(9)).resize(tiny, Image.Resampling.BOX)
    light = np.asarray(paper.filter(ImageFilter.MaxFilter(3)).resize((w, h)), dtype=np.float32)
    part = 1 - np.asarray(grey, dtype=np.float32) / np.maximum(light, 1)
    black = float(np.percentile(part[part > 0.25], 75)) if (part > 0.25).any() else 1.0
    out: Grey = np.clip(part / max(black, 0.2), 0, 1).astype(np.float32)
    return out


def _blurred(ink: Grey, radius: float) -> Grey:
    image = Image.fromarray((ink * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius))
    out: Grey = np.asarray(image, dtype=np.float32) / np.float32(255)
    return out


def _around(p: Grey, pick: np.ufunc) -> Grey:
    """The largest (np.maximum) or smallest value within REACH pixels."""
    out = p
    for axis in (0, 1):
        line = np.moveaxis(out, axis, 0)
        wide = np.pad(line, ((REACH, REACH), (0, 0)), mode="edge")
        best = wide[: len(line)].copy()
        for i in range(1, 2 * REACH + 1):
            pick(best, wide[i : i + len(line)], out=best)
        out = np.moveaxis(best, 0, axis)
    return out


class _Prints:
    """Page a and page b laid over each other, equally blurred."""

    def __init__(self, a: _Read, b: _Read) -> None:
        self.page_a, self.page_b = a, b
        self.a, self.b = _ink(a.rgb, (a.width, a.height)), _ink(b.rgb, (a.width, a.height))
        self._match_blur()
        self.unclear: list[str] = []

    def _match_blur(self) -> None:
        """Blur the sharper page until both are equally soft."""
        long = [w.box for w in self.page_a.words if len(w.text) >= 4]
        rows = [r for r in map(self._row, long) if r is not None]
        rows = rows[:: max(1, len(rows) // 24)]
        best, level = (0.5, 0.5), -1.0
        options = [(x, 0.5) for x in (0.5, *ls.BLURS[2:])] + [(0.5, x) for x in ls.BLURS[2:]]
        for ra, rb in options if rows else ():
            a, b = _blurred(self.a, ra), _blurred(self.b, rb)
            got = float(np.median([ls._compare_row(a, b, r, n)[0] for r, n in rows]))
            if got > level:
                best, level = (ra, rb), got
        self.level = max(level, 0.0) if rows else 1.0
        self.blur = max(best)
        self.a, self.b = _blurred(self.a, best[0]), _blurred(self.b, best[1])

    def _row(self, box: Box) -> tuple[tuple[int, int, int, int], int] | None:
        h, w = self.a.shape
        s = ls.SHIFT
        x0, y0 = max(s, round((box[0] - WORD_PAD / 2) * K)), max(s, round(box[1] * K))
        x1 = min(w - s, round((box[2] + WORD_PAD / 2) * K))
        y1 = min(h - s, round(box[3] * K))
        if x1 - x0 < 6 or y1 - y0 < 6:
            return None
        return (x0, y0, x1, y1), max(6, round((box[3] - box[1]) * 0.75 * ls.LETTER_PT * K))

    def state(self, box: Box) -> str:
        """SAME, DIFFERENT or UNCLEAR: the print of both pages at one place."""
        at = self._row(box)
        if at is None:
            return "UNCLEAR"
        (x0, y0, x1, y1), letter = at
        dark = [float((p[y0:y1, x0:x1] > INK).mean()) for p in (self.a, self.b)]
        if max(dark) < 0.01:
            return "SAME"
        if min(dark) < 0.15 * max(dark):
            return "DIFFERENT"  # print on one page only
        # Both ways: a letter added on page b is print that page a does not have.
        one, two = (ls._compare_row(p, q, at[0], letter) for p, q in self._pairs())
        word, rest = min(one[0], two[0]), max(one[1], two[1])
        if self.level < ls.CLEAR:
            return "UNCLEAR"
        if word <= ls.WORD_DIFFERENT or rest >= ls.LETTER_DIFFERENT * 1.3:
            return "DIFFERENT"
        return "SAME" if word >= ls.WORD_SAME and rest <= ls.LETTER_DIFFERENT else "UNCLEAR"

    def _pairs(self) -> tuple[tuple[Grey, Grey], tuple[Grey, Grey]]:
        return (self.a, self.b), (self.b, self.a)

    # ---- text ----

    def text(self, tol: float) -> list[ArtworkChange]:
        words_a, words_b = self._readable(self.page_a), self._readable(self.page_b)
        a = [replace(w, box=self._tight(self.a, w.box)) for w in words_a]
        b = [replace(w, box=self._tight(self.b, w.box)) for w in words_b]
        # OCR also "reads" symbols. Where the other page has print but no text, it is a graphic.
        a = [w for w in a if self.page_a.has_text_layer or not _graphic(w, b, self.b)]
        b = [w for w in b if self.page_b.has_text_layer or not _graphic(w, a, self.a)]
        states = [self.state(w.box) for w in a]
        alike_b = {id(w) for w in b if self.state(w.box) == "SAME"}
        same: list[ac._Word] = []
        read: list[ac._Word] = []  # words of page b that count as read there
        used: set[int] = set()
        for w, s in zip(a, states, strict=True):
            near = [x for x in b if _covered(x.box, [w.box]) > 0.5]
            if s != "SAME" and near and all(id(x) in alike_b for x in near):
                s = "SAME"
            text = " ".join(x.text for x in near)
            if s == "UNCLEAR":
                # Print on both pages that OCR reads almost alike, or not at all: not a change.
                alike = SequenceMatcher(None, w.text, text, autojunk=False).ratio()
                if near and alike < MISREAD:
                    continue
                if text != w.text:
                    self.unclear.append(w.text)
            elif s == "DIFFERENT":
                if not near and self._printed(w.box) and not self._read_at(b, w.box):
                    read.append(replace(w, text=UNREADABLE))
                continue
            same.append(w)
            used |= {id(x) for x in near}
        places = [w.box for w in same]
        for w in b:
            if id(w) not in used | alike_b and _covered(w.box, places) < 0.5:
                read.append(w)
        rest = read
        left, right = _in_order(a), _in_order([*same, *rest])
        self.page_a = replace(self.page_a, words=tuple(left))
        self.page_b = replace(self.page_b, words=tuple(right))
        return ac._text_changes(left, right, True, tol)

    def _printed(self, box: Box) -> bool:
        """Is there as much print on page b as on page a?"""
        x0, y0, x1, y1 = (max(0, round(v * K)) for v in box)
        a, b = (float((p[y0:y1, x0:x1] > INK).mean()) for p in (self.a, self.b))
        return b > 0.5 * a

    @staticmethod
    def _read_at(words: Sequence[ac._Word], box: Box) -> bool:
        return any(_covered(box, [x.box]) > 0.2 for x in words)

    def _readable(self, page: _Read) -> list[ac._Word]:
        """Words with a letter or digit, not at the rim and not inside the barcode. Single dots and
        dashes are left to the comparison of the graphics."""
        rim = 1.5 * ac.PT_PER_MM
        codes = [x for x in (self.page_a.barcode_box, self.page_b.barcode_box) if x]
        out = []
        for w in page.words:
            x0, y0, x1, y1 = w.box
            inside = x1 > rim and y1 > rim and x0 < page.width - rim and y0 < page.height - rim
            if not any(c.isalnum() for c in w.text) or not inside or _covered(w.box, codes) > 0.3:
                continue
            out.append(w)
        return out

    def _tight(self, ink: Grey, box: Box) -> Box:
        """The box around the print itself: a text layer and OCR draw different boxes."""
        x0, y0, x1, y1 = (round(v * K) for v in box)
        y0, x0 = max(0, y0), max(0, x0)
        rows, cols = np.nonzero(ink[y0:y1, x0:x1] > INK)
        if not len(rows):
            return box
        top, left = (y0 + int(rows.min())) / K, (x0 + int(cols.min())) / K
        return (left, top, (x0 + int(cols.max()) + 1) / K, (y0 + int(rows.max()) + 1) / K)

    # ---- graphics ----

    def graphics(self, known: Sequence[ArtworkChange]) -> list[ArtworkChange]:
        """Print on one page with nothing like it nearby on the other, outside what is listed."""
        gap = np.zeros(self.a.shape, dtype=bool)
        for p, q in self._pairs():
            gap |= p - _around(q, np.maximum) > PRINT_GAP
            gap |= _around(q, np.minimum) - p > PRINT_GAP
        listed = [x for c in known for x in (c.approved_box, c.revised_box) if x]
        # OCR may end a box too early, and letters after a changed word move a little.
        boxes: list[Box] = [(x0 - 3, y0, x1 + 3, y1) for x0, y0, x1, y1 in listed]
        boxes += [x for x in (self.page_a.barcode_box, self.page_b.barcode_box) if x]
        boxes += [w.box for w in (*self.page_a.words, *self.page_b.words)]
        for x0, y0, x1, y1 in boxes:
            pad = 1.5
            gap[
                max(0, int((y0 - pad) * K)) : math.ceil((y1 + pad) * K),
                max(0, int((x0 - pad) * K)) : math.ceil((x1 + pad) * K),
            ] = False
        edge = round(1.2 * ac.PT_PER_MM * K)  # the rim of a photo shows the table
        gap[:edge] = gap[-edge:] = False
        gap[:, :edge] = gap[:, -edge:] = False
        grey_a = np.where(gap, 255, 0).astype(np.uint8)
        blank = np.zeros_like(grey_a)
        pa = replace(self.page_a, grey=grey_a, barcode_box=None)
        pb = replace(self.page_b, grey=blank, barcode_box=None)
        return _merged(ac._graphic_changes(pa, pb, False))


def _merged(changes: Sequence[ArtworkChange]) -> list[ArtworkChange]:
    """Pieces of one symbol, which is wider than high, are one change."""
    gap = 3 * ac.PT_PER_MM
    boxes: list[Box] = [c.approved_box for c in changes if c.approved_box]
    joined = True
    while joined:
        joined = False
        for i, p in enumerate(boxes):
            for q in boxes[i + 1 :]:
                wide, high = max(q[0] - p[2], p[0] - q[2]), max(q[1] - p[3], p[1] - q[3])
                lines = min(p[3], q[3]) - max(p[1], q[1]) > 0.5 * min(p[3] - p[1], q[3] - q[1])
                if max(wide, high) < gap or (lines and wide < 4 * gap):
                    boxes = [x for x in boxes if x is not p and x is not q] + [ac._union([p, q])]
                    joined = True
                    break
            if joined:
                break
    text = "a symbol, line or other graphic looks different here"
    return [
        ArtworkChange("graphic", "GRAPHIC_CHANGED", text, approved_box=b, revised_box=b)
        for b in boxes
    ]


def _graphic(word: ac._Word, others: Sequence[ac._Word], ink: Grey) -> bool:
    if any(_covered(word.box, [o.box]) > 0.2 for o in others):
        return False
    x0, y0, x1, y1 = (max(0, round(v * K)) for v in word.box)
    area = ink[y0:y1, x0:x1]
    return bool(area.size) and float((area > INK).mean()) > 0.08


def _covered(box: Box, by: Sequence[Box]) -> float:
    """Largest share of `box` under one of the other boxes."""
    area = max((box[2] - box[0]) * (box[3] - box[1]), 1e-6)
    best = 0.0
    for x0, y0, x1, y1 in by:
        w = min(box[2], x1 + 1) - max(box[0], x0 - 1)
        h = min(box[3], y1 + 1) - max(box[1], y0 - 1)
        best = max(best, max(w, 0) * max(h, 0) / area)
    return best


def _in_order(words: Sequence[ac._Word]) -> list[ac._Word]:
    """Line by line from left to right, by position only, so that both pages use one order."""
    out: list[ac._Word] = []
    line: list[ac._Word] = []
    number = 0

    def middle(w: ac._Word) -> float:
        return (w.box[1] + w.box[3]) / 2

    def close() -> None:
        out.extend(replace(w, line=(0, number)) for w in sorted(line, key=lambda w: w.box[0]))

    for w in sorted(words, key=middle):
        if line and middle(w) - middle(line[0]) > 2.5:
            close()
            line, number = [], number + 1
        line.append(w)
    close()
    return out
