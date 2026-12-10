"""The symbol finder straightens a turned picture before searching (10 Dec 2026)."""

from PIL import Image, ImageDraw

from labeltwin.verification.symbol_find import _turn_point, estimate_skew


def lines_picture() -> Image.Image:
    img = Image.new("RGB", (600, 400), "white")
    d = ImageDraw.Draw(img)
    for y in range(40, 380, 30):
        d.rectangle((40, y, 560, y + 8), fill="black")
    return img


def test_skew_is_measured_both_ways() -> None:
    img = lines_picture()
    assert estimate_skew(img) == 0.0
    for a in (3.0, -5.0, 8.0):
        turned = img.rotate(a, fillcolor=(255, 255, 255))
        assert abs(estimate_skew(turned) - a) <= 0.25, a


def test_turn_point_matches_pil_direction() -> None:
    # a point right of centre moves up under a counter-clockwise turn
    x, y = _turn_point(400, 200, 90, 600, 400)
    assert round(x) == 300 and round(y) == 100
