"""Live label scanner (AR): where is the label in a camera frame, and which parts of it differ from
the approved artwork? Fixed image comparison, no AI. A help for a person, never line clearance.

1. The barcode is decoded from the frame. Its four corners give a first position and tilt.
2. Small patches of the artwork are searched near their expected place, from the barcode outwards,
   and the position is fitted again. So the far side of the label is in place as well.
3. The frame is straightened and every element is compared with the artwork, in pieces about two
   letters wide, so that one wrong digit is not averaged away by the rest of its line.

The barcode verdict is a real reading. The verdict on text and symbols is a picture comparison. It
says UNCLEAR when the picture is not good enough to decide.
"""

import io
from dataclasses import dataclass
from typing import Any

import numpy as np
import zxingcpp
from PIL import Image, ImageFilter

from labeltwin.authoring.render import PREVIEW_DPI, Layout
from labeltwin.domain.gs1 import GS1Error, parse_element_string

Grey = np.ndarray[Any, np.dtype[np.float32]]
Points = np.ndarray[Any, np.dtype[np.float64]]
Box = tuple[float, float, float, float]

PRINTED_CODE = "BARCODE_TEXT"  # the readable line beside the barcode
MAX_SIDE = 2000  # pixels; larger frames are refused before they are decoded
WIDTH = 600  # pixels: width of the straightened label while its position is searched
FINE_DPI = 200  # resolution of the comparison
PATCH = 40  # pixels (6.8 mm): pieces used to find the position
SEARCH = 12  # pixels searched around the expected place, and in the last round
SEARCH_FINE = 3
RINGS = (140, 260, 430)  # pixels from the barcode, searched one after the other
MAX_SPOTS = 36
MIN_PATCH = 0.55  # correlation that counts as "this patch was found"
MIN_FOUND = 0.35  # share of patches needed before the print is judged at all
# An uploaded picture is bent to fit the artwork, so it must really be this artwork: 40 % of its
# patches have to look at least this alike. In simulated photos of 12 labels, all 60 of the same
# label had 0.92 or more and all 246 wrong positions on another label 0.78 or less. Of 144 photos of
# heavily edited labels, 96 pass; 18 of those have a corner 13 to 58 pixels off, which can show
# extra differences.
MIN_ALIKE, ALIKE_SHARE, ALIKE_SPOTS = 0.83, 0.4, 60
MIN_VISIBLE = 12  # patches inside the picture before "this is another label" may be said
CODE_SHARP = 0.80  # correlation of the barcode picture itself, for the same statement
BLURS = (0.3, 0.6, 1.0, 1.5, 2.1, 2.8, 3.6)  # added to the artwork, to compare like with like
MAX_BLUR = 0.1  # of a letter's width: with more, one wrong digit could be overlooked
LETTER_PT, WORD_LETTERS = 0.66, 4  # width of a letter (share of the font size) and of a word
SHIFT = 3  # fine pixels a piece may move (paper is not perfectly flat)
CLEAR = 0.85  # typical word correlation needed to judge text and symbols
WORD_SAME, WORD_DIFFERENT = 0.87, 0.72
LETTER_SAME, LETTER_DIFFERENT = 0.10, 0.135  # share of the print contrast


@dataclass(frozen=True)
class Element:
    key: str
    kind: str
    box: Box  # pt
    line: float  # height of one line, pt
    size: float  # font size, pt


@dataclass(frozen=True)
class Reference:
    """The approved artwork, prepared once per label."""

    scale: float  # working pixels per pt
    full: Grey
    half: Grey  # half size, for the rough search
    fine: tuple[Grey, ...]  # at FINE_DPI, one per entry of BLURS
    corners: Points  # of the barcode, in working pixels
    codes: dict[str, str]
    elements: tuple["Element", ...]
    patches: Points  # centres, nearest to the barcode first


@dataclass(frozen=True)
class ElementSeen:
    key: str
    kind: str
    state: str  # OK, DIFFERENT, UNCLEAR
    quad: tuple[tuple[float, float], ...]  # corners in the frame, in pixels
    word: float | None = None  # worst correlation of a word-sized piece
    letter: float | None = None  # worst difference of a letter-sized piece


@dataclass(frozen=True)
class Scan:
    # SEARCHING: no barcode. ALIGNING: only the barcode can be judged. OTHER_LABEL: the picture is
    # sharp, but the print around the barcode is not this artwork. CHECKED: every element judged.
    step: str
    frame: tuple[int, int]
    codes: dict[str, str] | None = None
    code_differences: tuple[tuple[str, str | None, str | None], ...] = ()  # AI, expected, seen
    outline: tuple[tuple[float, float], ...] = ()
    elements: tuple[ElementSeen, ...] = ()
    quality: float = 0.0  # 0 to 1: how well the print can be compared
    blur: float = 0.0  # fine pixels


class FrameError(ValueError):
    """The upload is not a usable picture."""


# ---- geometry ----


def fit_homography(src: Points, dst: Points) -> Points:
    """Least squares (normalised DLT) for dst ~ H src."""

    def norm(p: Points) -> tuple[Points, Points]:
        c = p.mean(0)
        s = np.sqrt(2) / max(float(np.linalg.norm(p - c, axis=1).mean()), 1e-9)
        t = np.array([[s, 0, -s * c[0]], [0, s, -s * c[1]], [0, 0, 1.0]])
        return (p - c) * s, t

    a, ta = norm(src)
    b, tb = norm(dst)
    one, zero = np.ones(len(a)), np.zeros((len(a), 3))
    left = np.column_stack([a, one])
    top = np.hstack([left, zero, -b[:, :1] * left])
    bottom = np.hstack([zero, left, -b[:, 1:] * left])
    h = np.linalg.svd(np.vstack([top, bottom]))[2][-1].reshape(3, 3)
    full = np.linalg.inv(tb) @ h @ ta
    out: Points = full / full[2, 2]
    return out


def project(h: Points, p: Points) -> Points:
    q = np.column_stack([p, np.ones(len(p))]) @ h.T
    out: Points = q[:, :2] / q[:, 2:]
    return out


def warp(img: Grey, h: Points, width: int, height: int, fill: float = 0.5) -> Grey:
    """The picture whose pixel (x, y) is `img` at H(x, y), bilinear."""
    xs = np.arange(width, dtype=np.float32)[None, :]
    ys = np.arange(height, dtype=np.float32)[:, None]
    m = h.astype(np.float32)
    d = m[2, 0] * xs + m[2, 1] * ys + m[2, 2]
    d = np.where(np.abs(d) < 1e-6, np.float32(1e-6), d)
    u = (m[0, 0] * xs + m[0, 1] * ys + m[0, 2]) / d
    v = (m[1, 0] * xs + m[1, 1] * ys + m[1, 2]) / d
    ih, iw = img.shape
    inside = (u >= 0) & (v >= 0) & (u < iw - 1) & (v < ih - 1)
    u, v = np.where(inside, u, 0), np.where(inside, v, 0)
    x0, y0 = u.astype(np.int32), v.astype(np.int32)
    fx, fy = (u - x0).astype(np.float32), (v - y0).astype(np.float32)
    top = img[y0, x0] * (1 - fx) + img[y0, x0 + 1] * fx
    bot = img[y0 + 1, x0] * (1 - fx) + img[y0 + 1, x0 + 1] * fx
    out: Grey = np.where(inside, top * (1 - fy) + bot * fy, np.float32(fill)).astype(np.float32)
    return out


def _rect(x0: float, y0: float, x1: float, y1: float) -> Points:
    return np.array([[x0, y0], [x1, y0], [x1, y1], [x0, y1]], dtype=np.float64)


# ---- barcode ----


def _to_grey(image: Image.Image) -> Grey:
    out: Grey = np.asarray(image.convert("L"), dtype=np.float32) / np.float32(255)
    return out


def _find_code(image: Image.Image) -> tuple[Points, dict[str, str] | None] | None:
    """Corners and GS1 fields of the DataMatrix; the fields are None if it is not valid GS1."""
    found = zxingcpp.read_barcodes(
        image.convert("L"), formats=zxingcpp.barcode_formats_from_str("DataMatrix")
    )
    if not found:  # a soft picture: once more with sharper edges
        found = zxingcpp.read_barcodes(
            image.convert("L").filter(ImageFilter.UnsharpMask(3, 250, 0)),
            formats=zxingcpp.barcode_formats_from_str("DataMatrix"),
        )
    if not found:
        return None
    r = max(found, key=lambda x: x.content_type == zxingcpp.ContentType.GS1)
    p = r.position
    corners = np.array(
        [[float(c.x), float(c.y)] for c in (p.top_left, p.top_right, p.bottom_right, p.bottom_left)]
    )
    codes: dict[str, str] | None = None
    if r.content_type == zxingcpp.ContentType.GS1:
        try:
            codes = parse_element_string(bytes(r.bytes).decode("latin-1"), validate=False)
        except GS1Error:
            codes = None
    return corners, codes


# ---- comparison ----


def _correlate(piece: Grey, area: Grey) -> tuple[float, int, int]:
    """Best correlation of `piece` over all positions in `area`, and where (x, y)."""
    ph, pw = piece.shape
    windows = np.lib.stride_tricks.sliding_window_view(area, (ph, pw))
    p = piece - piece.mean()
    p_norm = float(np.sqrt((p * p).sum()))
    n = ph * pw
    mean = windows.mean(axis=(2, 3))
    power = np.einsum("ijkl,ijkl->ij", windows, windows) - n * mean * mean
    # A nearly even area has no print to compare: the floor keeps noise from looking like print.
    norm = np.sqrt(np.maximum(power, n * 0.02**2))
    score = np.einsum("ijkl,kl->ij", windows, p) / (norm * max(p_norm, 1e-6))
    y, x = np.unravel_index(int(np.argmax(score)), score.shape)
    return float(score[y, x]), int(x), int(y)


def prepare(preview_png: bytes, layout: Layout | None) -> Reference:
    """`layout` None: any page at PREVIEW_DPI, only to find its place in a picture (`place`)."""
    image = Image.open(io.BytesIO(preview_png)).convert("L")
    found = _find_code(image)
    if found is None or found[1] is None:
        raise ValueError("the artwork has no readable GS1 DataMatrix")
    k = min(1.0, WIDTH / image.width)
    w, h = round(image.width * k), round(image.height * k)
    small = image.resize((w, h), Image.Resampling.BOX)
    full = _to_grey(small.filter(ImageFilter.GaussianBlur(1.2)))
    f = FINE_DPI / PREVIEW_DPI
    sharp = image.resize((round(image.width * f), round(image.height * f)), Image.Resampling.BOX)
    fine = tuple(_to_grey(sharp.filter(ImageFilter.GaussianBlur(b))) for b in BLURS)
    corners = found[0] * k
    half = PATCH // 2
    centre = corners.mean(0)
    spots = [
        (x, y)
        for y in range(half, h - half, PATCH // 2)
        for x in range(half, w - half, PATCH // 2)
        if full[y - half : y + half, x - half : x + half].std() > 0.10
    ]
    spots.sort(key=lambda s: (s[0] - centre[0]) ** 2 + (s[1] - centre[1]) ** 2)
    elements = []
    for p in layout.placed if layout else ():
        if p.kind == "barcode" and layout and layout.barcode_bbox and layout.hri_bbox:
            elements.append(Element(p.element_key, p.kind, layout.barcode_bbox, 0, 0))
            elements.append(Element(PRINTED_CODE, "text", layout.hri_bbox, p.size * 1.25, p.size))
        else:
            # A symbol may be higher than its line of text: then the row is compared as one.
            line = p.size * 1.25 if p.symbol_bbox is None else p.bbox[3] - p.bbox[1]
            elements.append(Element(p.element_key, p.kind, p.bbox, line, p.size))
    return Reference(
        k * PREVIEW_DPI / 72,
        full,
        _halve(full),
        fine,
        corners,
        found[1],
        tuple(elements),
        np.array(spots, dtype=np.float64),
    )


def _code_picture(frame: Grey, ref: Reference, corners: Points) -> float:
    """How well the barcode itself can be seen: the same barcode, so only sharpness counts."""
    x0, y0 = ref.corners.min(0).astype(int)
    x1, y1 = ref.corners.max(0).astype(int)
    flat = warp(frame, fit_homography(ref.corners, corners), ref.full.shape[1], ref.full.shape[0])
    s = SHIFT
    return _correlate(ref.full[y0:y1, x0:x1], flat[y0 - s : y1 + s, x0 - s : x1 + s])[0]


def _halve(img: Grey) -> Grey:
    h, w = (n - n % 2 for n in img.shape)
    out: Grey = img[:h, :w].reshape(h // 2, 2, w // 2, 2).mean(axis=(1, 3))
    return out


def _align(frame: Grey, ref: Reference, corners: Points) -> tuple[Points, float, int]:
    """Working pixels of the label -> frame pixels, the share of patches that were found, and how
    many of them lie inside the picture."""
    h = fit_homography(ref.corners, corners)
    reach = np.linalg.norm(ref.patches - ref.corners.mean(0), axis=1)
    share, visible = 0.0, 0
    size = np.array(frame.shape[::-1])
    # The rough search runs at half size, outwards from the barcode; the last round at full size.
    rounds = [(r, 2) for r in RINGS if r < reach.max()] + [(float("inf"), 2), (float("inf"), 1)]
    for limit, k in rounds:
        art = ref.half if k == 2 else ref.full
        to_full = np.array([[k, 0, (k - 1) / 2], [0, k, (k - 1) / 2], [0, 0, 1.0]])
        flat = warp(frame, h @ to_full, art.shape[1], art.shape[0])
        half, around = PATCH // 2 // k, SEARCH // k if k == 2 else SEARCH_FINE
        spots = ref.patches[reach <= limit]
        spots = spots[:: max(1, len(spots) // MAX_SPOTS)]
        where = project(h, spots)
        spots = spots[((where >= 0) & (where < size)).all(axis=1)]
        visible = len(spots)
        src, dst = [ref.corners], [corners]
        hits = 0
        for x, y in (spots / k).astype(int):
            x0, y0 = max(0, x - half - around), max(0, y - half - around)
            area = flat[y0 : y + half + around, x0 : x + half + around]
            piece = art[y - half : y + half, x - half : x + half]
            if area.shape[0] < piece.shape[0] or area.shape[1] < piece.shape[1]:
                continue
            score, dx, dy = _correlate(piece, area)
            if score < MIN_PATCH:
                continue
            hits += 1
            here = np.array([[x, y], [x0 + dx + half, y0 + dy + half]], dtype=np.float64)
            here = project(to_full, here)
            src.append(here[:1])
            dst.append(project(h, here[1:]))
        share = hits / max(visible, 1)
        h = _robust_fit(np.vstack(src), np.vstack(dst), h)
    return h, share, visible


def _robust_fit(src: Points, dst: Points, start: Points) -> Points:
    """Fit, drop the points that do not agree with the rest, fit again."""
    if len(src) < 6:
        return start
    keep = np.ones(len(src), dtype=bool)
    h = start
    for _ in range(4):
        h = fit_homography(src[keep], dst[keep])
        error = np.linalg.norm(project(h, src) - dst, axis=1)
        limit = max(1.5, 2.5 * float(np.median(error[keep])))
        new = error <= limit
        if new.sum() < 6 or (new == keep).all():
            break
        keep = new
    return h


def _rows(art: Grey, box: Box, line: float, scale: float) -> list[tuple[int, int, int, int]]:
    """The lines of an element (a symbol row is one line), in working pixels."""
    x0, y0, x1, y1 = (v * scale for v in box)
    n = max(1, round((y1 - y0) / (line * scale)))
    edges = np.linspace(y0, y1, n + 1).round().astype(int)
    left, right = max(round(x0) - 2, SHIFT), min(round(x1) + 2, art.shape[1] - SHIFT)
    out = []
    for top, bottom in zip(edges[:-1], edges[1:], strict=True):
        t, b = max(int(top), SHIFT), min(int(bottom), art.shape[0] - SHIFT)
        if b - t >= 6 and right - left >= 12 and art[t:b, left:right].std() > 0.03:
            out.append((left, t, right, b))
    return out


def _sliding(columns: Grey, width: int) -> Points:
    """Sums over `width` neighbouring columns (last axis)."""
    c = np.cumsum(columns, axis=-1, dtype=np.float64)
    c = np.concatenate([np.zeros((*c.shape[:-1], 1)), c], axis=-1)
    out: Points = c[..., width:] - c[..., :-width]
    return out


_SHIFTS = [(dy, dx) for dy in range(-SHIFT, SHIFT + 1) for dx in range(-SHIFT, SHIFT + 1)]
# For each shift: which shifts are at most one pixel away.
_NEAR = np.array(
    [[abs(a - c) <= 1 and abs(b - d) <= 1 for c, d in _SHIFTS] for a, b in _SHIFTS], dtype=bool
)


def _compare_row(
    art: Grey, flat: Grey, row: tuple[int, int, int, int], letter: int
) -> tuple[float, float]:
    """Worst word and worst letter of one line.

    Word: correlation with the artwork at the best small shift. Letter: what is left after the
    brightness of that word is matched, as a share of the print contrast (0 = the same)."""
    x0, y0, x1, y1 = row
    want = art[y0:y1, x0:x1]
    seen = np.stack([flat[y0 + dy : y1 + dy, x0 + dx : x1 + dx] for dy, dx in _SHIFTS])
    columns = (want.sum(0), (want * want).sum(0), seen.sum(1), (seen * seen).sum(1))
    both = (seen * want).sum(1)
    word = min(letter * WORD_LETTERS, x1 - x0)
    n = word * (y1 - y0)
    w, ww, f, ff = (_sliding(c, word) for c in columns)
    var_w = np.maximum(ww - w * w / n, 1e-6)
    var_f = np.maximum(ff - f * f / n, n * 0.02**2)
    cov = _sliding(both, word) - w * f / n
    score = cov / np.sqrt(var_w * var_f)
    best, at = score.argmax(0), np.arange(score.shape[1])
    printed = var_w > n * 0.08**2
    if not printed.any():
        return 1.0, 0.0
    worst_word = float(score[best, at][printed].min())
    gain = np.maximum(cov[best, at] / var_w, 0.15)
    offset = (f[best, at] - gain * w) / n
    # Letters: the same sums over a narrow window, with the brightness of the word around them.
    letter = min(letter, word)
    m = letter * (y1 - y0)
    w, ww, f, ff = (_sliding(c, letter) for c in columns)
    wf = _sliding(both, letter)
    around = np.clip(np.arange(f.shape[1]) + letter // 2 - word // 2, 0, len(at) - 1)
    g, o = gain[around], offset[around]
    rest = (ff - 2 * o * f + m * o * o) / (g * g) - 2 * (wf - o * w) / g + ww
    rest = np.where(_NEAR[best[around]].T, rest, np.inf).min(0)[printed[around]]
    return worst_word, float(np.sqrt(max(rest.max(initial=0.0), 0.0) / m))


def read_frame(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data), formats=("JPEG", "PNG"))
        if max(image.size) > MAX_SIDE:
            raise FrameError(f"the picture is larger than {MAX_SIDE} pixels")
        image.load()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise FrameError(str(exc) or "not a JPEG or PNG picture") from exc
    return image.convert("L")


def _alike(frame: Grey, ref: Reference, h: Points) -> float:
    """The correlation that ALIKE_SHARE of the patches reach; 0 for those outside the picture."""
    flat = warp(frame, h, ref.full.shape[1], ref.full.shape[0])
    half, reach = PATCH // 2, SEARCH_FINE
    spots = ref.patches[:: max(1, len(ref.patches) // ALIKE_SPOTS)]
    where = project(h, spots)
    inside = ((where >= 0) & (where < np.array(frame.shape[::-1]))).all(axis=1)
    scores = []
    for (x, y), seen in zip(spots.astype(int), inside, strict=True):
        if not seen:
            scores.append(0.0)
            continue
        piece = ref.full[y - half : y + half, x - half : x + half]
        top, left = max(0, y - half - reach), max(0, x - half - reach)
        area = flat[top : y + half + reach, left : x + half + reach]
        scores.append(_correlate(piece, area)[0])
    return float(np.percentile(scores, 100 * (1 - ALIKE_SHARE))) if scores else 0.0


def place(image: Image.Image, ref: Reference) -> Points | None:
    """Preview pixels of the artwork (PREVIEW_DPI) -> pixels of the picture; None if the artwork is
    not found in it. Pictures of any size."""
    k = min(1.0, MAX_SIDE / max(image.size))
    size = (max(1, round(image.width * k)), max(1, round(image.height * k)))
    small = image.convert("L").resize(size, Image.Resampling.BOX)
    found = _find_code(small)
    if found is None:
        return None
    frame = _to_grey(small)
    h, share, _ = _align(frame, ref, found[0])
    if share < MIN_FOUND or _alike(frame, ref, h) < MIN_ALIKE:
        return None
    to_work = ref.scale * 72 / PREVIEW_DPI
    back = np.diag([image.width / size[0], image.height / size[1], 1.0])
    out: Points = back @ h @ np.diag([to_work, to_work, 1.0])
    return out


def judge(
    flat: Grey, ref: Reference, *, same_code: bool
) -> tuple[float, int, dict[str, list[tuple[float, float]]]]:
    """A straight label at FINE_DPI against the artwork: how well it can be compared, the matching
    entry of BLURS, and (worst word, worst letter) of every line of every element."""
    k, fine = FINE_DPI / 72, ref.fine[0]
    rows = {
        e.key: [(r, max(6, round(e.size * LETTER_PT * k))) for r in _rows(fine, e.box, e.line, k)]
        for e in ref.elements
        if e.kind != "barcode"
    }
    # How sharp is the picture? Equal barcodes look equal, also on a label with other text, so they
    # tell. With another barcode the text has to tell.
    if not same_code:
        strips = [
            ((x, y, min(x1, x + 160), y1), n) for r in rows.values() for (x, y, x1, y1), n in r
        ]
        strips = strips[:: max(1, len(strips) // 4)]
    else:
        x0, y0 = (ref.corners.min(0) * k / ref.scale).round().astype(int)
        x1, y1 = (ref.corners.max(0) * k / ref.scale).round().astype(int)
        cuts = np.linspace(y0, y1, 6).round().astype(int)
        strips = [((int(x0), int(cuts[i]), int(x1), int(cuts[i + 1])), 18) for i in (0, 2, 4)]
    # Blur the artwork as much as this camera picture is blurred.
    fit = [float(np.median([_compare_row(g, flat, *r)[0] for r in strips])) for g in ref.fine]
    best = int(np.argmax(fit))
    level = fit[best]
    pairs = {key: [_compare_row(ref.fine[best], flat, *r) for r in rs] for key, rs in rows.items()}
    return level, best, pairs


def state_of(e: Element, rows: list[tuple[float, float]], level: float, blur: int) -> str:
    """OK, DIFFERENT or UNCLEAR for one element; a poor picture is never OK."""
    word = min((w for w, _ in rows), default=1.0)
    letter = max((x for _, x in rows), default=0.0)
    if level < CLEAR:
        return "UNCLEAR"
    if word <= WORD_DIFFERENT or letter >= LETTER_DIFFERENT:
        return "DIFFERENT"
    sharp = BLURS[blur] <= MAX_BLUR * e.size * LETTER_PT * FINE_DPI / 72
    return "OK" if sharp and word >= WORD_SAME and letter <= LETTER_SAME else "UNCLEAR"


def scan(image: Image.Image, ref: Reference) -> Scan:
    size = (image.width, image.height)
    found = _find_code(image)
    if found is None:
        return Scan("SEARCHING", size)
    corners, codes = found
    differences = tuple(
        (ai, ref.codes.get(ai), (codes or {}).get(ai))
        for ai in sorted(ref.codes.keys() | (codes or {}).keys())
        if ref.codes.get(ai) != (codes or {}).get(ai)
    )
    frame = _to_grey(image)
    h, share, visible = _align(frame, ref, corners)
    height, width = ref.full.shape

    def quad(m: Points, box: Points) -> tuple[tuple[float, float], ...]:
        return tuple((float(x), float(y)) for x, y in project(m, box))

    code_state = "DIFFERENT" if differences else "OK"
    if share < MIN_FOUND:
        code = next(e for e in ref.elements if e.kind == "barcode")
        box = ElementSeen(code.key, code.kind, code_state, quad(np.eye(3), corners))
        other = visible >= MIN_VISIBLE and _code_picture(frame, ref, corners) >= CODE_SHARP
        step = "OTHER_LABEL" if other else "ALIGNING"
        return Scan(step, size, codes, differences, (), (box,), share)
    k = FINE_DPI / 72
    zoom = np.diag([ref.scale / k, ref.scale / k, 1.0])
    fine = ref.fine[0]
    to_frame = h @ zoom
    ends = project(to_frame, _rect(0, 0, fine.shape[1], fine.shape[0]))
    ratio = float(np.linalg.norm(ends[0] - ends[2])) / float(np.hypot(*fine.shape))
    if ratio > 1.1:  # more pixels than needed: smooth them instead of skipping some
        frame = _to_grey(image.filter(ImageFilter.GaussianBlur(0.5 * ratio)))
    flat = warp(frame, to_frame, fine.shape[1], fine.shape[0])
    level, best, pairs = judge(flat, ref, same_code=not differences)
    seen = []
    for e in ref.elements:
        place = quad(h, _rect(*e.box) * ref.scale)
        if e.kind == "barcode":
            seen.append(ElementSeen(e.key, e.kind, code_state, place))
            continue
        word = min((w for w, _ in pairs[e.key]), default=1.0)
        letter = max((x for _, x in pairs[e.key]), default=0.0)
        inside = all(0 <= x < size[0] and 0 <= y < size[1] for x, y in place)
        state = state_of(e, pairs[e.key], level, best) if inside else "UNCLEAR"
        seen.append(ElementSeen(e.key, e.kind, state, place, word, letter))
    whole = quad(h, _rect(0, 0, width, height))
    return Scan("CHECKED", size, codes, differences, whole, tuple(seen), level, BLURS[best])
