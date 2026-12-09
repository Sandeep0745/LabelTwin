"""Redline overlay (FR-32): the legend must never cover label content."""

import io
from dataclasses import replace

from PIL import Image, ImageChops

from labeltwin.authoring.redline import COLORS, Redline, overlay
from labeltwin.authoring.render import PREVIEW_DPI, Layout, Placed

SCALE = PREVIEW_DPI / 72


def _preview(w: int = 1200, h: int = 800) -> bytes:
    """A white label with dark 'text' along its first line, where the old legend was drawn."""
    img = Image.new("RGB", (w, h), (255, 255, 255))
    img.paste((0, 0, 0), (20, 10, w - 20, 70))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _layout(*placed: Placed) -> Layout:
    return Layout(
        width=1200 / SCALE,
        height=800 / SCALE,
        font_size=8.0,
        placed=placed,
        barcode_bbox=None,
        hri_bbox=None,
    )


def _open(png: bytes) -> Image.Image:
    return Image.open(io.BytesIO(png)).convert("RGB")


def test_removed_legend_leaves_artwork_untouched() -> None:
    """FR-32: with only removed elements (no boxes), the artwork pixels are copied unchanged
    below the legend band, so the 'removed: ...' text cannot overlap the first line."""
    src = _preview()
    red = Redline((), ("MARKETING_TAGLINE", "MR_UNSAFE_SYMBOL"), (), ())
    out = _open(overlay(src, _layout(), red))
    art = _open(src)
    band = out.height - art.height
    assert band > 0
    assert out.width == art.width
    region = out.crop((0, band, art.width, out.height))
    assert ImageChops.difference(region, art).getbbox() is None


def test_long_removed_list_wraps_inside_the_band() -> None:
    """FR-32: a long removed list wraps onto more lines; the band grows instead of the text
    running off the image or onto the artwork."""
    src = _preview()
    keys = tuple(f"REMOVED_ELEMENT_NUMBER_{i:02d}" for i in range(12))
    short = _open(overlay(src, _layout(), Redline((), keys[:1], (), ())))
    long = _open(overlay(src, _layout(), Redline((), keys, (), ())))
    assert long.height > short.height
    art = _open(src)
    band = long.height - art.height
    region = long.crop((0, band, art.width, long.height))
    assert ImageChops.difference(region, art).getbbox() is None
    # Red legend text lies in the band only.
    red_px = [
        y
        for y in range(long.height)
        for x in range(0, long.width, 4)
        if long.getpixel((x, y)) == COLORS["removed"]
    ]
    assert red_px and max(red_px) < band


def test_change_boxes_are_shifted_below_the_band() -> None:
    """FR-32: added/changed boxes still frame their element after the artwork moves down."""
    src = _preview()
    p = Placed("MR_STATEMENT", "text", ("x",), (20.0, 60.0, 200.0, 80.0), "Vera", 8.0)
    out = _open(overlay(src, _layout(p), Redline(("MR_STATEMENT",), (), (), ())))
    band = out.height - _open(src).height
    top_edge = round(band + 60.0 * SCALE - 2)
    left_edge = round(20.0 * SCALE - 2)
    assert out.getpixel((round(100 * SCALE), top_edge)) == COLORS["added"]
    assert out.getpixel((left_edge, round(band + 70 * SCALE))) == COLORS["added"]


def test_changed_barcode_is_boxed_with_its_text() -> None:
    """FR-32: for a barcode the symbol itself is framed as well, not only the text beside it."""
    src = _preview()
    p = Placed("UDI_DI", "barcode", ("(17)290530",), (120.0, 60.0, 200.0, 80.0), "Vera", 8.0)
    layout = replace(_layout(p), barcode_bbox=(20.0, 60.0, 60.0, 100.0))
    out = _open(overlay(src, layout, Redline((), (), ("UDI_DI",), ())))
    band = out.height - _open(src).height
    top_edge = round(band + 60.0 * SCALE - 2)
    assert out.getpixel((round(160 * SCALE), top_edge)) == COLORS["changed"]
    assert out.getpixel((round(40 * SCALE), top_edge)) == COLORS["changed"]
