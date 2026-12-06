import pymupdf
import pytest

from labeltwin.domain.hashing import bytes_hash
from labeltwin.domain.perception import Artwork
from labeltwin.evaluation.artwork_features import compare, delta_e00, extract


def sample(size=12, x=10, color=(0, 0, 0)):
    with pymupdf.open() as doc:
        page = doc.new_page(width=200, height=90)
        page.insert_text((x, 40), "Size 7 Fr", fontsize=size, color=color)
        pdf = doc.tobytes(no_new_id=True)
    art = Artwork(sku="A", variant_id="A:unit", pdf_hash=bytes_hash(pdf))
    return pdf, art


def test_controlled_changes():
    pdf, art = sample()
    a = extract(pdf, art, art.pdf_hash, "7 Fr")
    b = extract(pdf, art, art.pdf_hash, "7 Fr")
    changed, other = sample(18, 35, (0.65, 0.1, 0.1))
    c = extract(changed, other, other.pdf_hash, "7 Fr")
    assert a[0].digest() == b[0].digest()
    assert list(compare([a, b]))[0]["image_rgb_rms"] == 0
    for key in ("font_pt", "ink_height_pt", "center_x"):
        assert c[0].values[key] > a[0].values[key]
    assert c[0].values["contrast_ratio"] < a[0].values["contrast_ratio"]
    pair = list(compare([a, c]))[0]
    assert pair["image_rgb_rms"] > 0 and min(pair["delta_e00"].values()) > 0
    assert len(set(pair["delta_e00"].values())) == 3
    with pytest.raises(ValueError, match="text match"):
        extract(pdf, art, art.pdf_hash, "9 Fr")
    with pytest.raises(ValueError, match="hash mismatch"):
        extract(changed, art, art.pdf_hash, "7 Fr")


def test_reference_colour_difference():
    assert delta_e00((50, 2.6772, -79.7751), (50, 0, -82.7485)) == pytest.approx(
        2.0425, abs=0.00005
    )
