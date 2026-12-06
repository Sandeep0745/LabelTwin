"""Rendered identity measurements and a deterministic full-page image baseline."""

import math
import re
from collections.abc import Iterator, Sequence
from difflib import SequenceMatcher
from itertools import combinations
from typing import Any

import numpy as np
import pymupdf
from numpy.typing import ArrayLike, NDArray
from PIL import Image

from labeltwin.domain.hashing import bytes_hash
from labeltwin.domain.perception import Artwork, Features

VERSION = "rendered-identity-v1"
# Machado et al. (2009), severity 1.0 matrices applied to linear sRGB.
VISION = {
    "normal": np.eye(3),
    "protan": [
        [0.152286, 1.052583, -0.204868],
        [0.114503, 0.786281, 0.099216],
        [-0.003882, -0.048116, 1.051998],
    ],
    "deutan": [
        [0.367322, 0.860646, -0.227968],
        [0.280085, 0.672501, 0.047413],
        [-0.011820, 0.042940, 0.968881],
    ],
}


def linear(rgb: ArrayLike) -> NDArray[np.float64]:
    rgb = np.asarray(rgb, dtype=float) / 255
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


def lab(rgb: ArrayLike, vision: str) -> tuple[float, float, float]:
    r, g, b = np.clip(np.asarray(VISION[vision]) @ linear(rgb), 0, 1)
    xyz = np.array(
        [
            0.4124564 * r + 0.3575761 * g + 0.1804375 * b,
            0.2126729 * r + 0.7151522 * g + 0.072175 * b,
            0.0193339 * r + 0.119192 * g + 0.9503041 * b,
        ]
    ) / [0.95047, 1, 1.08883]
    x, y, z = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return 116 * y - 16, 500 * (x - y), 200 * (y - z)


def delta_e00(first: Sequence[float], second: Sequence[float]) -> float:
    """CIEDE2000 with unit parametric factors (Sharma, Wu and Dalal)."""
    l1, a1, b1 = first
    l2, a2, b2 = second
    c = (math.hypot(a1, b1) + math.hypot(a2, b2)) / 2
    gain = (1 - math.sqrt(c**7 / (c**7 + 25**7))) / 2
    a1, a2 = a1 * (1 + gain), a2 * (1 + gain)
    c1, c2 = math.hypot(a1, b1), math.hypot(a2, b2)
    h1, h2 = math.atan2(b1, a1) % math.tau, math.atan2(b2, a2) % math.tau
    dh = h2 - h1
    hue = (h1 + h2) / 2
    if c1 * c2 == 0:
        dh, hue = 0, h1 + h2
    elif abs(dh) > math.pi:
        dh -= math.copysign(math.tau, dh)
        hue += math.pi if hue < math.pi else -math.pi
    c = (c1 + c2) / 2
    angle = math.radians
    t = (
        1
        - 0.17 * math.cos(hue - angle(30))
        + 0.24 * math.cos(2 * hue)
        + 0.32 * math.cos(3 * hue + angle(6))
        - 0.20 * math.cos(4 * hue - angle(63))
    )
    offset = ((l1 + l2) / 2 - 50) ** 2
    dl = (l2 - l1) / (1 + 0.015 * offset / math.sqrt(20 + offset))
    dc = (c2 - c1) / (1 + 0.045 * c)
    dist_h = 2 * math.sqrt(c1 * c2) * math.sin(dh / 2) / (1 + 0.015 * c * t)
    rotation = (
        -2
        * math.sqrt(c**7 / (c**7 + 25**7))
        * math.sin(angle(60) * math.exp(-(((math.degrees(hue) - 275) / 25) ** 2)))
    )
    return math.sqrt(max(0, dl**2 + dc**2 + dist_h**2 + rotation * dc * dist_h))


Measurement = tuple[Features, str, NDArray[np.float64]]


def extract(
    pdf: bytes,
    artwork: Artwork,
    family_hash: str,
    anchor: str,
    swatch: Sequence[float] | None = None,
) -> Measurement:
    if bytes_hash(pdf) != artwork.pdf_hash:
        raise ValueError("artwork hash mismatch")
    if not anchor.strip():
        raise ValueError("empty identity anchor")
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        if len(doc) != 1 or doc.needs_pass:
            raise ValueError("requires one readable page")
        page = doc[0]
        rect = page.rect
        if page.rotation or rect.width * rect.height * 9 > 24_000_000:
            raise ValueError("unsupported rotation or page dimensions")
        matches = []
        pattern = re.compile(r"(?<!\w)" + re.escape(anchor) + r"(?!\w)", re.IGNORECASE)
        for block in page.get_text("rawdict", flags=0)["blocks"]:
            for line in block.get("lines", []):
                for span in line["spans"]:
                    chars = span["chars"]
                    for m in pattern.finditer("".join(c["c"] for c in chars)):
                        bbox = pymupdf.Rect()
                        for char in chars[m.start() : m.end()]:
                            bbox |= pymupdf.Rect(char["bbox"])
                        matches.append((span, bbox, m.group()))
        if len(matches) != 1:
            raise ValueError(f"expected one identity text match, found {len(matches)}")
        span, bbox, identity = matches[0]
        if not rect.contains(bbox) or not span.get("alpha", 255):
            raise ValueError("identity clipped or invisible")
        matrix = pymupdf.Matrix(3, 3)
        pix = page.get_pixmap(matrix=matrix, colorspace=pymupdf.csRGB, alpha=False)
        pixels = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, 3)

        def crop(box: pymupdf.Rect) -> NDArray[np.uint8]:
            region = (box * matrix).irect
            return pixels[region.y0 : region.y1, region.x0 : region.x1]

        region = crop(bbox)
        declared = np.array([(span["color"] >> shift) & 255 for shift in (16, 8, 0)])
        # Sample solid glyph pixels and the modal local background.
        near = np.max(np.abs(region.astype(int) - declared), axis=2) <= 12
        if not np.any(near):
            raise ValueError("identity ink absent in rendered region")
        ink = np.median(region[near], axis=0)
        colors, counts = np.unique(region.reshape(-1, 3), axis=0, return_counts=True)
        background = colors[counts.argmax()]
        lum = sorted(float(linear(c) @ [0.2126, 0.7152, 0.0722]) for c in [ink, background])
        if lum[1] - lum[0] < 1e-6:
            raise ValueError("identity ink indistinguishable from local background")
        cue = ink
        if swatch is not None:
            x0, y0, x1, y1 = swatch
            if not (0 <= x0 < x1 <= 1 and 0 <= y0 < y1 <= 1):
                raise ValueError("colour swatch must be inside the page")
            cue = np.median(
                crop(
                    pymupdf.Rect(
                        x0 * rect.width, y0 * rect.height, x1 * rect.width, y1 * rect.height
                    )
                ),
                axis=(0, 1),
            )
        values = dict(
            font_pt=span["size"],
            ink_height_pt=float(np.count_nonzero(near.any(axis=1))) / 3,
            center_x=(bbox.x0 + bbox.x1) / (2 * rect.width),
            center_y=(bbox.y0 + bbox.y1) / (2 * rect.height),
            contrast_ratio=(lum[1] + 0.05) / (lum[0] + 0.05),
        )
        values.update({f"cue_{k}": float(v) for k, v in zip("rgb", cue, strict=True)})
        record = Features(
            schema_version="1",
            family_hash=family_hash,
            artwork=artwork,
            extractor_version=VERSION,
            values=values,
        )
        thumb = (
            np.asarray(Image.fromarray(pixels).resize((64, 64), Image.Resampling.BOX)).astype(float)
            / 255
        )
    return record, identity, thumb


def compare(items: Sequence[Measurement]) -> Iterator[dict[str, Any]]:
    for (left, text_a, image_a), (right, text_b, image_b) in combinations(items, 2):
        a, b = left.values, right.values
        rgb_a, rgb_b = ([values["cue_" + k] for k in "rgb"] for values in [a, b])
        distances = {v: delta_e00(lab(rgb_a, v), lab(rgb_b, v)) for v in VISION}
        yield dict(
            left_hash=left.digest(),
            right_hash=right.digest(),
            delta_e00=distances,
            min_delta_e00=min(distances.values()),
            position_distance=math.hypot(
                a["center_x"] - b["center_x"], a["center_y"] - b["center_y"]
            ),
            text_similarity=SequenceMatcher(None, text_a.casefold(), text_b.casefold()).ratio(),
            image_rgb_rms=float(np.sqrt(np.mean((image_a - image_b) ** 2))),
        )
