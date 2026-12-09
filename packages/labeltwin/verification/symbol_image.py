"""Judge a symbol picture from rendered pixels (ADR-038; FR-40, FR-43 symbol part).

The expected drawing is rasterised by the same engine, at the same place and resolution, and the
two images are compared. Two numbers decide: the overall overlap of ink, and the worst local
difference, so a small missing part (the bar of a prohibition sign, one letter) is not averaged
away by the rest of the picture. Nothing here reads the PDF's text layer.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import numpy as np
import pymupdf

from labeltwin.authoring.symbols import Rect, drawable, outline, symbol_size

Image = np.ndarray[Any, np.dtype[np.float32]]

READ_DPI = 600
MIN_OVERLAP = 0.90  # shared ink / total ink for "this is the expected picture"
MAX_LOCAL_GAP = 0.35  # largest allowed difference in mean ink over one local cell
NAME_OVERLAP = 0.75  # enough to say what a wrong picture looks like (message only)
_CELL = 10  # pixels: 0.42 mm at 600 dpi

# Search on an uploaded page: a coarse scan proposes places, the fine comparison decides.
SCAN_DPI = 144
_SCAN_OVERLAP = 0.45
_MAX_CANDIDATES = 12
_JITTER = 0.75  # pt searched around a coarse hit
FOUND_OVERLAP = 0.85  # fine comparison on an uploaded page (position known to 1 pixel only)


def paint(page: pymupdf.Page, symbol_key: str, box: Rect) -> None:
    """Draw a symbol with PyMuPDF (expected pictures here; wrong ones in the fault injector)."""
    for s in outline(symbol_key, box):
        shape = page.new_shape()
        shape.draw_polyline([pymupdf.Point(*p) for p in s.points])
        black = (0, 0, 0)
        shape.finish(
            color=black if s.stroke else None,
            fill=None if s.stroke else black,
            width=s.stroke or 0,
            closePath=s.closed,
            lineCap=1,
            lineJoin=1,
        )
        shape.commit()


def _ink(page: pymupdf.Page, clip: Rect | None, dpi: int) -> Image:
    """0 = paper, 1 = black."""
    pix = page.get_pixmap(
        dpi=dpi,
        clip=pymupdf.Rect(*clip) if clip else None,
        colorspace=pymupdf.csGRAY,
        alpha=False,
    )
    grey = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.h, pix.stride)[:, : pix.w]
    ink: Image = 1 - grey.astype(np.float32) / np.float32(255)
    return ink


def _expected(symbol_key: str, box: Rect, width: float, height: float, dpi: int) -> Image:
    with pymupdf.open() as doc:
        page = doc.new_page(width=width, height=height)
        paint(page, symbol_key, box)
        return _ink(page, box, dpi)


def _overlap(a: Image, b: Image) -> float:
    union = float(np.maximum(a, b).sum())
    return float(np.minimum(a, b).sum()) / union if union else 0.0


def _local_gap(a: Image, b: Image) -> float:
    h, w = (n - n % _CELL for n in a.shape)
    diff = (a - b)[:h, :w].reshape(h // _CELL, _CELL, w // _CELL, _CELL)
    return float(np.abs(diff.mean(axis=(1, 3))).max())


@dataclass(frozen=True)
class SymbolReading:
    matches: bool
    looks_like: str | None  # best known symbol, if any is close enough to name
    overlap: float


def read_symbol(
    page: pymupdf.Page, symbol_key: str, box: Rect, known: Iterable[str] = ()
) -> SymbolReading:
    """Is the picture in `box` the expected symbol? If not, which known symbol does it look like?"""
    seen = _ink(page, box, READ_DPI)
    size = (page.rect.width, page.rect.height)

    def compare(key: str) -> tuple[float, float]:
        want = _expected(key, box, *size, READ_DPI)
        return _overlap(seen, want), _local_gap(seen, want)

    overlap, gap = compare(symbol_key)
    if overlap >= MIN_OVERLAP and gap <= MAX_LOCAL_GAP:
        return SymbolReading(True, symbol_key, overlap)
    others = sorted((set(known) & drawable()) - {symbol_key})
    scored = [(compare(k)[0], k) for k in others]
    best = max(scored, default=(0.0, None))
    return SymbolReading(False, best[1] if best[0] >= NAME_OVERLAP else None, overlap)


# ---- finding symbols on an uploaded page ----


@lru_cache(maxsize=64)
def _template(symbol_key: str, dpi: int) -> Image:
    w, h = symbol_size(symbol_key)
    return _expected(symbol_key, (0, 0, w, h), w, h, dpi)


class SymbolFinder:
    """Finds this project's symbols, at their printed size, anywhere on a page."""

    def __init__(self, page: pymupdf.Page) -> None:
        self._page = page
        self._image = _ink(page, None, SCAN_DPI)
        self._found: dict[str, list[Rect]] = {}
        # Room for the largest template, so a window may touch the page edge.
        self._shape = tuple(int(n) + 160 for n in self._image.shape)
        self._fft = np.fft.rfft2(self._image, self._shape)
        self._sums = np.pad(self._image, ((1, 0), (1, 0))).cumsum(0, np.float64).cumsum(1)

    def find(self, symbol_key: str) -> list[Rect]:
        if symbol_key not in self._found:
            self._found[symbol_key] = self._search(symbol_key)
        return self._found[symbol_key]

    def _search(self, key: str) -> list[Rect]:
        tpl = _template(key, SCAN_DPI)
        th, tw = tpl.shape
        ih, iw = self._image.shape
        if ih < th or iw < tw:
            return []
        rows, cols = ih - th + 1, iw - tw + 1
        shared = np.fft.irfft2(self._fft * np.conj(np.fft.rfft2(tpl, self._shape)), self._shape)
        shared = shared[:rows, :cols]
        s = self._sums
        window = s[th:, tw:] - s[:-th, tw:] - s[th:, :-tw] + s[:-th, :-tw]
        score = shared / np.maximum(window + float(tpl.sum()) - shared, 1e-6)
        hits: list[Rect] = []
        for _ in range(_MAX_CANDIDATES):
            r, c = np.unravel_index(int(np.argmax(score)), score.shape)
            if score[r, c] < _SCAN_OVERLAP:
                break
            box = self._refine(key, float(c) * 72 / SCAN_DPI, float(r) * 72 / SCAN_DPI)
            if box is not None:
                hits.append(box)
            score[max(0, r - th // 2) : r + th // 2 + 1, max(0, c - tw // 2) : c + tw // 2 + 1] = 0
        return hits

    def _refine(self, key: str, x0: float, top: float) -> Rect | None:
        tpl = _template(key, READ_DPI)
        th, tw = tpl.shape
        w, h = symbol_size(key)
        area = (x0 - _JITTER, top - _JITTER, x0 + w + _JITTER, top + h + _JITTER)
        clip = pymupdf.Rect(*area) & self._page.rect
        seen = _ink(self._page, tuple(clip), READ_DPI)
        # Positions left or above the page edge need white margin around the picture.
        seen = np.pad(seen, 4)
        best, where = 0.0, (0, 0)
        for r in range(seen.shape[0] - th + 1):
            for c in range(seen.shape[1] - tw + 1):
                got = _overlap(seen[r : r + th, c : c + tw], tpl)
                if got > best:
                    best, where = got, (r, c)
        r, c = where
        if best < FOUND_OVERLAP:
            return None
        if _local_gap(seen[r : r + th, c : c + tw], tpl) > MAX_LOCAL_GAP:
            return None
        left, upper = clip.x0 + (c - 4) * 72 / READ_DPI, clip.y0 + (r - 4) * 72 / READ_DPI
        return (left, upper, left + w, upper + h)
