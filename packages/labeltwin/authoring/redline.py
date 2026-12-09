"""Redline: element-level differences between a rendered draft and the approved label, drawn as an
overlay on the preview (FR-32). Supporting evidence for reviewers, never a compliance verdict."""

import io
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from labeltwin.authoring.render import PREVIEW_DPI, Layout
from labeltwin.compiler.model import values_equal

COLORS = {"added": (22, 163, 74), "changed": (234, 88, 12), "removed": (185, 28, 28)}
LEGEND_FONT_PX = 30


@dataclass(frozen=True)
class Redline:
    added: tuple[str, ...]
    removed: tuple[str, ...]
    changed: tuple[str, ...]
    unchanged: tuple[str, ...]

    def as_dict(self) -> dict[str, list[str]]:
        return {
            "added": list(self.added),
            "removed": list(self.removed),
            "changed": list(self.changed),
            "unchanged": list(self.unchanged),
        }


def diff_elements(new: Mapping[str, Any], old: Mapping[str, Any]) -> Redline:
    """`new`/`old` map element key -> value (rendered draft vs previously approved label)."""
    both = set(new) & set(old)
    changed = {k for k in both if not values_equal(new[k], old[k])}
    return Redline(
        tuple(sorted(set(new) - set(old))),
        tuple(sorted(set(old) - set(new))),
        tuple(sorted(changed)),
        tuple(sorted(both - changed)),
    )


def _wrap(text: str, font: ImageFont.FreeTypeFont | ImageFont.ImageFont, width: float) -> list[str]:
    """Greedy word wrap on spaces (element keys contain no spaces, so they never split)."""
    lines: list[str] = []
    line = ""
    for word in text.split(" "):
        candidate = f"{line} {word}" if line else word
        if line and font.getlength(candidate) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return [*lines, line]


def overlay(preview_png: bytes, layout: Layout, redline: Redline) -> bytes:
    """Draw added/changed boxes on the preview. The legend (and the list of removed elements,
    which have no box) goes in a band ABOVE the artwork so it never covers label content."""
    art = Image.open(io.BytesIO(preview_png)).convert("RGB")
    font = ImageFont.load_default(size=LEGEND_FONT_PX)
    pad, line_h = 14, LEGEND_FONT_PX + 8
    legend: list[tuple[str, tuple[int, int, int]]] = [
        ("added", COLORS["added"]),
        ("changed", COLORS["changed"]),
    ]
    removed_lines = (
        _wrap("removed: " + ", ".join(redline.removed), font, art.width - 2 * pad)
        if redline.removed
        else []
    )
    band = pad + line_h * (1 + len(removed_lines)) + pad
    img = Image.new("RGB", (art.width, art.height + band), (255, 255, 255))
    img.paste(art, (0, band))
    draw = ImageDraw.Draw(img)
    x = pad
    for name, color in legend:
        draw.rectangle([x, pad + 4, x + 28, pad + LEGEND_FONT_PX], outline=color, width=5)
        draw.text((x + 38, pad), name, fill=(0, 0, 0), font=font)
        x += 38 + int(font.getlength(name)) + 32
    for i, text in enumerate(removed_lines):
        draw.text((pad, pad + line_h * (1 + i)), text, fill=COLORS["removed"], font=font)
    draw.rectangle([0, band - 3, img.width, band - 2], fill=(160, 160, 160))  # stays in the band
    scale = PREVIEW_DPI / 72
    for p in layout.placed:
        kind = (
            "added"
            if p.element_key in redline.added
            else "changed"
            if p.element_key in redline.changed
            else None
        )
        if kind is None:
            continue
        boxes = [p.bbox]  # of a barcode this is only the text beside it
        if p.kind == "barcode" and layout.barcode_bbox:
            boxes.append(layout.barcode_bbox)
        for x0, top, x1, bot in boxes:
            draw.rectangle(
                [x0 * scale - 4, band + top * scale - 4, x1 * scale + 4, band + bot * scale + 4],
                outline=COLORS[kind],
                width=6,
            )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()
