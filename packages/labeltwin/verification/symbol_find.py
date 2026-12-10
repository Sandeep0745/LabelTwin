"""Blind symbol finder: which of the project's own symbols are in a picture, and where
(scorecard phase 6, ADR-057).

The live scanner needs the label's layout; this does not. Every symbol the renderer can draw
(`authoring/symbols.py`) is turned into a template and matched over the picture at several sizes
with normalised cross-correlation. Classical and deterministic: no model, no network, no training
data, so a result can be reproduced exactly and a failure explained.

Honest limits: it finds the project's OWN schematic drawings, not the licensed ISO 15223-1 artwork;
it tolerates blur, noise, small turns and JPEG, not perspective or a photographed curved pouch.
A picture turned by a few degrees is straightened first (`estimate_skew`: the angle at which the
rows of ink are most uneven, i.e. text lines lie flat), and boxes are mapped back to the picture as
given. Added 10 Dec 2026 after the study found 17/26 at 3 degrees; the earlier result is kept.
`scripts/symbol_detection_study.py` measures where it stops working.
"""

import math
from dataclasses import dataclass
from typing import Any

import numpy as np
from PIL import Image, ImageDraw

from labeltwin.authoring.symbols import UNIT_HEIGHT, drawable, glyph

Grey = np.ndarray[Any, np.dtype[np.float64]]

WORK_LONG_SIDE = 480  # pixels: the picture is scaled to this before searching
HEIGHTS = (12, 14, 16, 19, 22, 26, 30, 35, 41, 48)  # symbol heights searched, in work pixels
MIN_SCORE = 0.88  # true symbols score 0.91 to 0.99 on clean exports; text and shading less
MIN_SPREAD = 0.04  # a window flatter than this (std of ink) is blank, not a match
BLUR = 1.0  # pixels, on picture and templates alike: a size a few percent off still matches
LOOSE = 0.06  # a look-alike may score a little low before the best of its family is picked
COARSE = 0.40  # a coarse hit worth refining
MAX_REFINE = 12  # per symbol
FILL = (0.7, 1.45)  # ink in the window / ink in the template: text lines and shading fall outside
FINE = (0.86, 0.92, 0.97, 1.0, 1.03, 1.08, 1.14, 1.2)  # sizes tried around it
OVERLAP = 0.35  # two hits overlapping more than this are the same place: the best one wins


@dataclass(frozen=True)
class Hit:
    symbol: str
    score: float
    box: tuple[float, float, float, float]  # x0, y0, x1, y1 as a fraction of the picture


def _blur(a: Grey, sigma: float) -> Grey:
    """Gaussian blur, zero outside the picture; separable, plain numpy."""
    r = max(1, int(np.ceil(3 * sigma)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    out: Grey = a
    for axis in (0, 1):
        padded = np.pad(out, [(r, r) if i == axis else (0, 0) for i in (0, 1)])
        n = out.shape[axis]
        acc = np.zeros_like(out)
        for i, w in enumerate(k):
            acc += w * (padded[i : i + n, :] if axis == 0 else padded[:, i : i + n])
        out = acc
    return out


def _window_sums(a: Grey, h: int, w: int) -> Grey:
    """sum of a[i:i+h, j:j+w] for every place the window fits (integral image)."""
    c = np.pad(np.cumsum(np.cumsum(a, axis=0), axis=1), ((1, 0), (1, 0)))
    out: Grey = c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]
    return out


def _correlate(a: Grey, t: Grey, spectrum: Any = None) -> Grey:
    """sum of a[i:i+h, j:j+w] * t for every place t fits (FFT; wrap-around never reaches them)."""
    shape = a.shape
    fa = np.fft.rfft2(a) if spectrum is None else spectrum
    spec = fa * np.conj(np.fft.rfft2(t, s=shape))
    full: Grey = np.fft.irfft2(spec, s=shape)
    return full[: shape[0] - t.shape[0] + 1, : shape[1] - t.shape[1] + 1]


def template(symbol_key: str, height: int) -> Grey:
    """The symbol as ink (1) on paper (0), `height` pixels high."""
    g = glyph(symbol_key)
    k = height / UNIT_HEIGHT
    width = max(4, round(g.width * k))
    pad = 2
    scale = 4  # draw large, then shrink: smooth edges like a scan
    canvas = Image.new("L", ((width + 2 * pad) * scale, (height + 2 * pad) * scale), 0)
    draw = ImageDraw.Draw(canvas)
    for s in g.shapes:
        pts = [((x * k + pad) * scale, (y * k + pad) * scale) for x, y in s.points]
        if s.stroke is None:
            draw.polygon(pts, fill=255)
        else:
            w = max(1, round(s.stroke * k * scale))
            line = pts + [pts[0]] if s.closed else pts
            draw.line(line, fill=255, width=w, joint="curve")
    small = canvas.resize((width + 2 * pad, height + 2 * pad), Image.Resampling.LANCZOS)
    return _blur(np.asarray(small, dtype=np.float64) / 255.0, BLUR)


def ink(image: Image.Image) -> Grey:
    """Dark = 1. Scaled so the long side is WORK_LONG_SIDE; contrast stretched, so a faint scan
    and a crisp export look alike."""
    grey = image.convert("L")
    k = WORK_LONG_SIDE / max(grey.size)
    grey = grey.resize((max(1, round(grey.width * k)), max(1, round(grey.height * k))))
    a = 1.0 - np.asarray(grey, dtype=np.float64) / 255.0
    lo, hi = np.percentile(a, 1), np.percentile(a, 99)
    a = np.clip((a - lo) / (hi - lo), 0, 1) if hi - lo > 1e-6 else np.zeros_like(a)
    return _blur(a, BLUR)


def _scores(img: Grey, tpl: Grey, spectrum: Any = None) -> Grey:
    """Normalised cross-correlation of `tpl` at every place it fits inside `img`."""
    t = tpl - tpl.mean()
    norm_t = float(np.sqrt((t * t).sum()))
    h, w = tpl.shape
    n = h * w
    corr = _correlate(img, t, spectrum)
    mean = _window_sums(img, h, w) / n
    mean_sq = _window_sums(img * img, h, w) / n
    std = np.sqrt(np.maximum(mean_sq - mean**2, 0.0))
    out = corr / (np.sqrt(n) * np.maximum(std, 1e-9) * norm_t)
    out[std < MIN_SPREAD] = 0.0
    scores: Grey = np.clip(out, -1.0, 1.0)
    return scores


def _overlap(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    return w * h / min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1]))


def _refine(
    img: Grey, key: str, cy: float, cx: float, h: int
) -> tuple[float, float, float, float, float]:
    """Best score, and its box in pixels, over finer sizes in a small window around a coarse hit."""
    best = (-1.0, 0.0, 0.0, 0.0, 0.0)
    height, width = img.shape
    for f in FINE:
        th = max(6, round(h * f))
        tpl = template(key, th)
        th_, tw_ = tpl.shape
        y0, x0 = max(0, int(cy - th_ * 0.8)), max(0, int(cx - tw_ * 0.8))
        y1, x1 = min(height, int(cy + th_ * 0.8)), min(width, int(cx + tw_ * 0.8))
        crop = img[y0:y1, x0:x1]
        if crop.shape[0] < th_ or crop.shape[1] < tw_:
            continue
        sc = _scores(crop, tpl)
        yy, xx = np.unravel_index(int(np.argmax(sc)), sc.shape)
        window = crop[yy : yy + th_, xx : xx + tw_]
        fill = float(window.mean()) / max(float(tpl.mean()), 1e-9)
        if not FILL[0] <= fill <= FILL[1]:
            continue
        if sc[yy, xx] > best[0]:
            left, top = float(x0 + xx), float(y0 + yy)
            best = (float(sc[yy, xx]), left, top, left + tw_, top + th_)
    return best


SKEW_RANGE = 8.0  # degrees searched either way
SKEW_STEP = 0.25
SKEW_MIN = 0.5  # below this the picture is searched as given


def estimate_skew(image: Image.Image) -> float:
    """Angle (degrees, PIL counter-clockwise) by which the picture is turned, from -8 to 8.

    Text lines and borders make the row sums of ink most uneven when they lie flat: the angle that
    maximises the variance of the row profile, after turning back, is the skew. Coarse then fine."""
    grey = image.convert("L")
    k = 360 / max(grey.size)
    grey = grey.resize((max(1, round(grey.width * k)), max(1, round(grey.height * k))))

    def spread(a: float) -> float:
        turned = grey.rotate(-a, resample=Image.Resampling.BILINEAR, fillcolor=255)
        rows = (255.0 - np.asarray(turned, dtype=np.float64)).sum(axis=1)
        return float(np.var(rows))

    coarse = np.arange(-SKEW_RANGE, SKEW_RANGE + 1e-9, 1.0)
    best = float(max(coarse, key=spread))
    fine = np.arange(best - 1.0, best + 1.0 + 1e-9, SKEW_STEP)
    return round(float(max(fine, key=spread)), 2)


def _turn_point(x: float, y: float, angle: float, w: float, h: float) -> tuple[float, float]:
    """Where (x, y) goes under PIL's counter-clockwise turn by `angle` about the picture centre."""
    t = math.radians(angle)
    cx, cy = w / 2, h / 2
    dx, dy = x - cx, y - cy
    return cx + dx * math.cos(t) + dy * math.sin(t), cy - dx * math.sin(t) + dy * math.cos(t)


def find(
    image: Image.Image,
    symbols: frozenset[str] | None = None,
    min_score: float = MIN_SCORE,
    deskew: bool = True,
) -> list[Hit]:
    """Every symbol found, best first; one hit per place. Boxes are fractions of `image`."""
    angle = estimate_skew(image) if deskew else 0.0
    if abs(angle) < SKEW_MIN:
        return _find(image, symbols, min_score)
    straight = image.convert("RGB").rotate(
        -angle, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255)
    )
    w, h = image.size
    out = []
    for hit in _find(straight, symbols, min_score):
        x0, y0, x1, y1 = hit.box
        cx, cy = _turn_point((x0 + x1) / 2 * w, (y0 + y1) / 2 * h, angle, w, h)
        hw, hh = (x1 - x0) / 2, (y1 - y0) / 2
        out.append(Hit(hit.symbol, hit.score, (cx / w - hw, cy / h - hh, cx / w + hw, cy / h + hh)))
    return out


def _find(
    image: Image.Image, symbols: frozenset[str] | None = None, min_score: float = MIN_SCORE
) -> list[Hit]:
    img = ink(image)
    height, width = img.shape
    candidates: list[Hit] = []
    spectrum = np.fft.rfft2(img)  # once per picture, not once per template
    for key in sorted(symbols or drawable()):
        coarse: list[tuple[float, int, int, int]] = []
        for h in HEIGHTS:
            tpl = template(key, h)
            if tpl.shape[0] >= height or tpl.shape[1] >= width:
                continue
            s = _scores(img, tpl, spectrum)
            ys, xs = np.nonzero(s >= COARSE)
            picked: list[tuple[int, int]] = []
            for i in np.argsort(-s[ys, xs])[:MAX_REFINE]:
                y, x = int(ys[i]), int(xs[i])
                if all(
                    abs(y - py) >= max(3, tpl.shape[0] // 2)
                    or abs(x - px) >= max(3, tpl.shape[1] // 2)
                    for py, px in picked
                ):
                    picked.append((y, x))
                    coarse.append((float(s[y, x]), h, y + tpl.shape[0] // 2, x + tpl.shape[1] // 2))
        for _, h, cy, cx in sorted(coarse, reverse=True)[:MAX_REFINE]:
            score, bx0, by0, bx1, by1 = _refine(img, key, cy, cx, h)
            if score >= min_score - LOOSE:
                box = (bx0 / width, by0 / height, bx1 / width, by1 / height)
                candidates.append(Hit(key, round(score, 3), box))
    hits: list[Hit] = []
    for c in sorted(candidates, key=lambda c: (-c.score, c.symbol, c.box)):
        if all(_overlap(c.box, k.box) < OVERLAP for k in hits):
            hits.append(c)
    reread = [_reclassify(img, h) for h in hits]
    return [h for h in reread if h.score >= min_score]


def _reclassify(img: Grey, hit: Hit) -> Hit:
    """Some symbols look alike (STERILE EO / R / STEAM): at the place found, the best one wins."""
    height, width = img.shape
    x0, y0, x1, y1 = hit.box
    cy, cx = (y0 + y1) / 2 * height, (x0 + x1) / 2 * width
    size = round((y1 - y0) * height)
    best = hit
    for key in sorted(drawable()):
        score, bx0, by0, bx1, by1 = _refine(img, key, cy, cx, size)
        if score > best.score:
            best = Hit(key, round(score, 3), (bx0 / width, by0 / height, bx1 / width, by1 / height))
    return best
