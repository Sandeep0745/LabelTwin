"""Simulated camera pictures of a label, for tests and for a demonstration without a camera."""

import io
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
import pymupdf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from labeltwin.authoring.render import MM
from labeltwin.verification.live_scan import Grey, Points, fit_homography, warp

FOCAL = 0.86  # of the picture width, as in a usual laptop camera


@dataclass(frozen=True)
class Pose:
    width: float = 900  # pixels the label is wide when held straight
    yaw: float = 0  # degrees
    pitch: float = 0
    roll: float = 0
    blur: float = 0.7
    noise: float = 0.012
    shade: float = 0.25  # how much darker the right side is
    quality: int = 85
    seed: int = 0


def _corners(w: int, h: int, pose: Pose, size: tuple[int, int]) -> Points:
    y, p, r = np.radians([pose.yaw, pose.pitch, pose.roll])
    turn = (
        np.array([[np.cos(r), -np.sin(r), 0], [np.sin(r), np.cos(r), 0], [0, 0, 1]])
        @ np.array([[1, 0, 0], [0, np.cos(p), -np.sin(p)], [0, np.sin(p), np.cos(p)]])
        @ np.array([[np.cos(y), 0, np.sin(y)], [0, 1, 0], [-np.sin(y), 0, np.cos(y)]])
    )
    flat = np.array([[-w, -h, 0], [w, -h, 0], [w, h, 0], [-w, h, 0]]) / 2 * pose.width / w
    space = flat @ turn.T
    focal = FOCAL * size[0]
    out: Points = space[:, :2] * focal / (focal + space[:, 2:]) + np.array(size) / 2
    return out


def take(
    label_png: bytes, pose: Pose, size: tuple[int, int] = (1280, 720), note: str | None = None
) -> tuple[bytes, Points]:
    """A JPEG of the label in front of a plain background, and where its corners are."""
    rng = np.random.default_rng(pose.seed)
    label = Image.open(io.BytesIO(label_png)).convert("L")
    soft = label.filter(ImageFilter.GaussianBlur(0.5 * label.width / pose.width))
    source: Grey = np.asarray(soft, dtype=np.float32) / np.float32(255)
    w, h = label.size
    corners = _corners(w, h, pose, size)
    edge = np.array([[0, 0], [w - 1, 0], [w - 1, h - 1], [0, h - 1]], dtype=np.float64)
    seen = warp(source, fit_homography(corners, edge), *size, fill=-1)
    across = np.linspace(0, 1, size[0])[None, :]
    back = 0.30 + 0.06 * np.sin(across * 9) + np.zeros(size[::-1])
    light = np.where(seen < 0, back, 0.08 + 0.82 * seen) * (1 - pose.shade * across)
    soft = Image.fromarray((np.clip(light, 0, 1) * 255).astype(np.uint8))
    soft = soft.filter(ImageFilter.GaussianBlur(pose.blur))
    grain = np.asarray(soft, dtype=np.float64) / 255 + rng.normal(0, pose.noise, size[::-1])
    out = Image.fromarray((np.clip(grain, 0, 1) * 255).astype(np.uint8))
    if note:
        font = ImageFont.load_default(size=size[0] // 64)
        ImageDraw.Draw(out).text((size[0] // 80, size[0] // 100), note, fill=235, font=font)
    buf = io.BytesIO()
    out.save(buf, format="JPEG", quality=pose.quality)
    return buf.getvalue(), corners


def print_sheet(labels: Sequence[tuple[str, bytes]], name: str) -> bytes:
    """A4 pages with test labels (title, PDF) in their real size. The label itself stays as it is:
    the letter is above it, and what each letter means is in the last line of the page."""
    width, height, margin, caption = 210 * MM, 297 * MM, 12 * MM, 5 * MM
    key = "  ".join(f"{chr(65 + i)} = {title}." for i, (title, _) in enumerate(labels))
    with pymupdf.open() as out:
        top = height
        for i, (_, pdf) in enumerate(labels):
            with pymupdf.open(stream=pdf, filetype="pdf") as src:
                w, h = src[0].rect.width, src[0].rect.height
                if top + caption + h > height - margin - caption:
                    page, top = out.new_page(width=width, height=height), margin
                    page.insert_text(
                        (margin, height - margin), f"Print at 100 %.  {key}", fontsize=7
                    )
                title = f"TEST LABEL {chr(65 + i)}   not for use   {name}"
                page.insert_text((margin, top + 9), title, fontsize=8)
                box = pymupdf.Rect(margin, top + caption, margin + w, top + caption + h)
                page.show_pdf_page(box, src, 0)
                top += caption + h + 6 * MM
        data: bytes = out.tobytes(garbage=3, deflate=True)
    return data
