"""Uploaded PICTURES of a label (PNG, JPEG): exports, scans and photos (FR-79, ADR-049).

A picture is turned into a page that the existing PDF checks can read. If the artwork it should show
is known, it is first laid exactly over that artwork (the method of the live scanner), so a photo
taken at an angle becomes a straight page in the right size.
"""

import io
from typing import Any

import numpy as np
import pymupdf
from PIL import Image, ImageFilter, ImageOps

from labeltwin.authoring.render import PREVIEW_DPI
from labeltwin.verification.live_scan import Grey, Points, Reference, place, project, warp
from labeltwin.verification.upload_check import UploadError

MAX_PIXELS = 40_000_000
MIN_SIDE = 200
NO_SIZE_DPI = 300  # a picture that does not say its size
SMALLEST_MM = 100  # ... and is small: its long side is at least this, so text can be read
SOFTEN = 0.6  # pixels at the scanner's FINE_DPI
STRAIGHT = 0.01  # of the picture width: closer to the corners than this needs no straightening

Rgb = Image.Image
Grey8 = np.ndarray[Any, np.dtype[np.uint8]]


def is_picture(data: bytes) -> bool:
    return data[:3] == b"\xff\xd8\xff" or data[:8] == b"\x89PNG\r\n\x1a\n"


def open_picture(data: bytes) -> Rgb:
    """Upright (EXIF), on white where it is transparent. Raises UploadError."""
    try:
        image = Image.open(io.BytesIO(data), formats=("PNG", "JPEG"))
        if image.width * image.height > MAX_PIXELS:
            raise UploadError(f"the picture has more than {MAX_PIXELS // 10**6} million pixels")
        if min(image.size) < MIN_SIDE:
            raise UploadError(f"the picture is too small: each side needs {MIN_SIDE} pixels")
        dpi = image.info.get("dpi")
        image.load()
        upright = ImageOps.exif_transpose(image) or image
    except UploadError:
        raise
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise UploadError("the picture could not be read") from exc
    rgba = upright.convert("RGBA")
    out = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
    out.alpha_composite(rgba)
    rgb = out.convert("RGB")
    if isinstance(dpi, tuple):
        rgb.info["dpi"] = dpi
    return rgb


def own_size(image: Rgb) -> tuple[float, float]:
    """Page size in pt. Print resolutions in the file are believed, screen resolutions are not."""
    said = image.info.get("dpi")
    dpi = float(said[0]) if said else 0.0
    if not 140 <= dpi <= 2400:
        dpi = min(NO_SIZE_DPI, max(image.size) * 25.4 / SMALLEST_MM)
    return image.width * 72 / dpi, image.height * 72 / dpi


def page_pdf(image: Rgb, size: tuple[float, float]) -> bytes:
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    with pymupdf.open() as doc:  # type: ignore[no-untyped-call]
        page = doc.new_page(width=size[0], height=size[1])
        page.insert_image(page.rect, stream=buf.getvalue(), keep_proportion=False)
        data: bytes = doc.tobytes(no_new_id=True)
    return data


def flatten(image: Rgb, h: Points, width: int, height: int) -> Rgb:
    """The straight label: its pixel (x, y) is the picture at H(x, y)."""
    edge = np.array([[0, 0], [width, 0], [width, height], [0, height]], dtype=np.float64)
    ends = project(h, edge)
    frame = np.array([[0, 0], [image.width, 0], [image.width, image.height], [0, image.height]])
    if np.abs(ends - frame).max() <= STRAIGHT * image.width:
        return image  # already exactly this page: every further step would only blur it
    ratio = float(np.linalg.norm(ends[0] - ends[2])) / float(np.hypot(width, height))
    soft = image.filter(ImageFilter.GaussianBlur(0.5 * ratio)) if ratio > 1.1 else image
    bands = [
        warp(np.asarray(b, dtype=np.float32) / np.float32(255), h, width, height, fill=1.0)
        for b in soft.split()
    ]
    return Image.fromarray((np.stack(bands, axis=2) * 255).round().astype(np.uint8), "RGB")


def lay_over(image: Rgb, ref: Reference, size: tuple[float, float]) -> Rgb | None:
    """The picture as a straight page of `size` pt, or None if it does not show this artwork."""
    h = place(image, ref)
    if h is None:
        return None
    k = PREVIEW_DPI / 72
    return flatten(image, h, round(size[0] * k), round(size[1] * k))


def page_grey(flat: Rgb, ref: Reference) -> Grey:
    """The straight page as the scanner judges it. The little blur takes out the last difference in
    how two programs draw the edge of a letter; the artwork is blurred to match."""
    height, width = ref.fine[0].shape
    by = Image.Resampling.BOX if flat.width >= width else Image.Resampling.BICUBIC
    small = flat.convert("L").resize((width, height), by).filter(ImageFilter.GaussianBlur(SOFTEN))
    out: Grey = np.asarray(small, dtype=np.float32) / np.float32(255)
    return out


def png(image: Rgb, long_side: int = 1400) -> bytes:
    """A copy for the screen."""
    k = min(1.0, long_side / max(image.size))
    if k < 1:
        image = image.resize(
            (round(image.width * k), round(image.height * k)), Image.Resampling.LANCZOS
        )
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    return buf.getvalue()
