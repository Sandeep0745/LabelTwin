"""Label symbols as this project's own vector drawings (ADR-038, replaces the ADR-022 patterns).

The licensed ISO 15223-1 / ASTM F2503 artwork is not included and not copied. Each symbol is drawn
here from simple shapes so that a reader recognises it; the drawings have NOT been compared with
the licensed standards (backlog H-4), which is why the library still marks them
`schematic_placeholder: true`. The CE mark uses the commonly published circle proportions of
Regulation (EU) 2017/745 Annex V, at its 5 mm minimum height (Annex V, point 3).

A symbol is a list of filled or stroked polygons, never text: letters such as "LOT" are strokes
too. The text layer of the PDF therefore says nothing about the picture, and the verifier can only
judge it from the rendered pixels. The renderer, the verifier and the fault injector share this
module. Coordinates are PDF points with a top-left origin, like the layout manifest.
"""

import math
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache

MM = 72 / 25.4
SYMBOL_HEIGHT_MM = 5.0  # CE marking: at least 5 mm (MDR Annex V, point 3)
CAPTION_GAP = 2.5  # pt between a symbol and the text that belongs to it

Point = tuple[float, float]
Rect = tuple[float, float, float, float]  # x0, top, x1, bottom


@dataclass(frozen=True)
class Shape:
    """One black polygon: filled, or stroked with round joins when `stroke` is a line width."""

    points: tuple[Point, ...]
    stroke: float | None = None
    closed: bool = True


@dataclass(frozen=True)
class Glyph:
    """A symbol in its own units: 100 high, `width` wide."""

    width: float
    shapes: tuple[Shape, ...]


UNIT_HEIGHT = 100.0


# ---- drawing helpers (glyph units, y down) ----


def _arc(cx: float, cy: float, rx: float, ry: float, start: float, end: float) -> list[Point]:
    """Points on an ellipse, angles in degrees, 0 = right, 90 = down."""
    n = max(4, int(abs(end - start) / 6))
    return [
        (
            cx + rx * math.cos(math.radians(start + (end - start) * i / n)),
            cy + ry * math.sin(math.radians(start + (end - start) * i / n)),
        )
        for i in range(n + 1)
    ]


# Upper-case stroke letters and one digit: cap height 1, (advance width, polylines).
_LETTERS: dict[str, tuple[float, list[list[Point]]]] = {
    "C": (0.72, [_arc(0.38, 0.5, 0.38, 0.5, -50, -310)]),
    "D": (0.7, [[(0, 0), (0, 1), (0.3, 1), *_arc(0.3, 0.5, 0.4, 0.5, 90, -90), (0, 0)]]),
    "E": (0.58, [[(0.58, 0), (0, 0), (0, 1), (0.58, 1)], [(0, 0.5), (0.5, 0.5)]]),
    "I": (0.0, [[(0, 0), (0, 1)]]),
    "L": (0.54, [[(0, 0), (0, 1), (0.54, 1)]]),
    "M": (0.8, [[(0, 1), (0, 0), (0.4, 0.72), (0.8, 0), (0.8, 1)]]),
    "O": (0.8, [_arc(0.4, 0.5, 0.4, 0.5, 0, 360)]),
    "P": (0.6, [[(0, 1), (0, 0), (0.33, 0), *_arc(0.33, 0.27, 0.27, 0.27, -90, 90), (0, 0.54)]]),
    "R": (
        0.62,
        [
            [(0, 1), (0, 0), (0.33, 0), *_arc(0.33, 0.27, 0.27, 0.27, -90, 90), (0, 0.54)],
            [(0.3, 0.54), (0.62, 1)],
        ],
    ),
    "S": (
        0.58,
        [[*_arc(0.29, 0.26, 0.28, 0.26, -20, -270), *_arc(0.29, 0.76, 0.29, 0.24, -90, 160)]],
    ),
    "T": (0.62, [[(0, 0), (0.62, 0)], [(0.31, 0), (0.31, 1)]]),
    "2": (
        0.6,
        [[*_arc(0.3, 0.29, 0.29, 0.29, -170, 35), (0.0, 1.0), (0.6, 1.0)]],
    ),
}
_SPACING = 0.3  # between letters, in cap heights


def _word_width(word: str, cap: float) -> float:
    return cap * (sum(_LETTERS[ch][0] for ch in word) + _SPACING * (len(word) - 1))


def _word(word: str, cx: float, cy: float, cap: float, weight: float) -> list[Shape]:
    """A word of stroke letters centred on (cx, cy)."""
    x, top = cx - _word_width(word, cap) / 2, cy - cap / 2
    out: list[Shape] = []
    for ch in word:
        advance, lines = _LETTERS[ch]
        out += [
            Shape(tuple((x + cap * px, top + cap * py) for px, py in line), weight, closed=False)
            for line in lines
        ]
        x += cap * (advance + _SPACING)
    return out


_FRAME = 6.0  # line width of boxes


def _boxed(*words: str) -> Glyph:
    """Words in a row of framed compartments, e.g. STERILE | EO."""
    cap, weight, pad, half = 50.0, 9.0, 17.0, _FRAME / 2
    shapes: list[Shape] = []
    x = 0.0
    for word in words:
        width = _word_width(word, cap) + 2 * pad + _FRAME
        left, right = x + half, x + width - half
        shapes.append(
            Shape(
                (
                    (left, half),
                    (right, half),
                    (right, UNIT_HEIGHT - half),
                    (left, UNIT_HEIGHT - half),
                ),
                _FRAME,
            )
        )
        shapes += _word(word, (left + right) / 2, UNIT_HEIGHT / 2, cap, weight)
        x = right - half  # neighbours share their dividing line
    return Glyph(x + _FRAME, tuple(shapes))


def _sterile_steam() -> Glyph:
    """STERILE and a thermometer: steam or dry heat."""
    word = _boxed("STERILE")
    left, right = word.width - _FRAME / 2, word.width + 46
    half, mid = _FRAME / 2, (left + right) / 2
    box = ((left, half), (right, half), (right, UNIT_HEIGHT - half), (left, UNIT_HEIGHT - half))
    stem = ((mid - 5, 62), (mid - 5, 16), (mid + 5, 16), (mid + 5, 62))
    return Glyph(
        right + half,
        (
            *word.shapes,
            Shape(box, _FRAME),
            Shape(stem),
            Shape(tuple(_arc(mid, 72, 14, 14, 0, 360)[:-1])),
        ),
    )


def _circle(width: float) -> Shape:
    r = 50 - width / 2
    return Shape(tuple(_arc(50, 50, r, r, 0, 360)[:-1]), width)


def _slash(width: float) -> Shape:
    """The prohibition bar, upper left to lower right, ending on the circle."""
    d = (50 - width / 2) * math.sqrt(0.5)
    return Shape(((50 - d, 50 - d), (50 + d, 50 + d)), width, closed=False)


def _do_not_reuse() -> Glyph:
    return Glyph(100, (_circle(8), *_word("2", 50, 50, 52, 9), _slash(8)))


def _use_by() -> Glyph:
    """Hourglass."""
    return Glyph(70, (Shape(((4, 4), (66, 4), (4, 96), (66, 96)), 8),))


def _mr_unsafe() -> Glyph:
    return Glyph(100, (_circle(9), *_word("MR", 50, 50, 30, 7), _slash(9)))


def _mr_conditional() -> Glyph:
    return Glyph(114, (Shape(((57, 6), (108, 95), (6, 95)), 9), *_word("MR", 57, 69, 25, 6.5)))


def _manufacturer() -> Glyph:
    """Solid factory outline: chimney and saw-tooth roof."""
    points = ((2, 98), (2, 4), (20, 4), (24, 52), (50, 34), (50, 52), (76, 34), (76, 52))
    return Glyph(104, (Shape((*points, (102, 34), (102, 98))),))


def _ce_mark() -> Glyph:
    """Two rings of outer radius 100 and inner radius 70 (units of 1/200 of the height), cut at
    x = 110 and x = 280; the bar of the E is 30 high."""
    cut_outer = math.degrees(math.acos(10 / 100))
    cut_inner = math.degrees(math.acos(10 / 70))
    bar = math.degrees(math.asin(15 / 70))
    c = [
        *_arc(100, 100, 100, 100, cut_outer, 360 - cut_outer),
        *_arc(100, 100, 70, 70, 360 - cut_inner, cut_inner),
    ]
    e = [
        *_arc(270, 100, 100, 100, cut_outer, 360 - cut_outer),
        *_arc(270, 100, 70, 70, 360 - cut_inner, 180 + bar),
        (260, 85),
        (260, 115),
        *_arc(270, 100, 70, 70, 180 - bar, cut_inner),
    ]
    return Glyph(140, tuple(Shape(tuple((x / 2, y / 2) for x, y in part)) for part in (c, e)))


_GLYPHS: dict[str, Callable[[], Glyph]] = {
    "AUTHORISED_REP": lambda: _boxed("EC", "REP"),
    "CE_MARK": _ce_mark,
    "DO_NOT_REUSE": _do_not_reuse,
    "LOT": lambda: _boxed("LOT"),
    "MANUFACTURER": _manufacturer,
    "MEDICAL_DEVICE": lambda: _boxed("MD"),
    "MR_CONDITIONAL": _mr_conditional,
    "MR_UNSAFE": _mr_unsafe,
    "STERILE_EO": lambda: _boxed("STERILE", "EO"),
    "STERILE_R": lambda: _boxed("STERILE", "R"),
    "STERILE_STEAM": _sterile_steam,
    "USE_BY": _use_by,
}


# ---- public geometry ----


def drawable() -> frozenset[str]:
    """Symbol keys this module can draw."""
    return frozenset(_GLYPHS)


@lru_cache(maxsize=64)
def glyph(symbol_key: str) -> Glyph:
    """Raises KeyError for a symbol with no drawing: it must be added, never improvised."""
    return _GLYPHS[symbol_key]()


def symbol_size(symbol_key: str) -> tuple[float, float]:
    """(width, height) in points as printed on a label."""
    height = SYMBOL_HEIGHT_MM * MM
    return glyph(symbol_key).width * height / UNIT_HEIGHT, height


def fit(symbol_key: str, box: Rect) -> Rect:
    """The largest rectangle with the symbol's proportions, centred in `box`."""
    g = glyph(symbol_key)
    x0, top, x1, bottom = box
    scale = min((x1 - x0) / g.width, (bottom - top) / UNIT_HEIGHT)
    w, h = g.width * scale, UNIT_HEIGHT * scale
    left, upper = x0 + (x1 - x0 - w) / 2, top + (bottom - top - h) / 2
    return (left, upper, left + w, upper + h)


def outline(symbol_key: str, box: Rect) -> Iterable[Shape]:
    """The symbol's shapes in page coordinates, fitted into `box`."""
    x0, top, x1, _ = fit(symbol_key, box)
    g = glyph(symbol_key)
    k = (x1 - x0) / g.width
    for s in g.shapes:
        yield Shape(
            tuple((x0 + k * x, top + k * y) for x, y in s.points),
            None if s.stroke is None else s.stroke * k,
            s.closed,
        )
