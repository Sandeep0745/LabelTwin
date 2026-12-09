"""Phase 6 (ADR-057): the blind symbol finder on a clean EU label, and with a symbol gone."""

import io
from datetime import date

import pytest
from PIL import Image, ImageDraw

from labeltwin.authoring.render import PREVIEW_DPI, render_label
from labeltwin.authoring.slots import plan_variant
from labeltwin.compiler.model import RuleSet, VariantContext
from labeltwin.compiler.simulate import compile_variant
from labeltwin.rules.loader import load_dataset
from labeltwin.verification.symbol_find import find, template

K = PREVIEW_DPI / 72
EXPECTED = {
    "STERILE_INDICATION": "STERILE_EO",
    "DO_NOT_REUSE_SYMBOL": "DO_NOT_REUSE",
    "LOT_NUMBER": "LOT",
    "CE_MARK": "CE_MARK",
}


@pytest.fixture(scope="module")
def label() -> tuple[Image.Image, dict[str, tuple[float, float, float, float]]]:
    ds = load_dataset()
    rev = ds.baseline.revision
    ctx = VariantContext("CVC-7020-15-1L", "unit", "EU", "de")
    compiled = compile_variant(ds.family, rev, ctx, RuleSet.active(ds.rules), date(2026, 12, 9))
    plan = plan_variant(ds, ds.family, compiled, ds.family.fact_view(ctx.sku, rev, "unit"))
    r = render_label(plan, ds.templates["unit"])
    boxes = {
        p.element_key: tuple(v * K for v in p.symbol_bbox) for p in r.layout.placed if p.symbol_bbox
    }
    return Image.open(io.BytesIO(r.png)).convert("RGB"), boxes  # type: ignore[return-value]


def centre_hit(hits, image, box):  # type: ignore[no-untyped-def]
    cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    return [
        h
        for h in hits
        if abs((h.box[0] + h.box[2]) / 2 * image.width - cx) < (box[2] - box[0]) * 0.6
        and abs((h.box[1] + h.box[3]) / 2 * image.height - cy) < (box[3] - box[1]) * 0.8
    ]


def test_every_placed_symbol_is_found_as_the_right_symbol_and_nothing_else(label) -> None:  # type: ignore[no-untyped-def]
    image, boxes = label
    hits = find(image)
    for element, symbol in EXPECTED.items():
        near = centre_hit(hits, image, boxes[element])
        assert [h.symbol for h in near] == [symbol], (element, hits)
    assert len(hits) == len(EXPECTED), hits  # no false hit on the text


def test_a_symbol_painted_out_is_no_longer_reported(label) -> None:  # type: ignore[no-untyped-def]
    image, boxes = label
    box = boxes["CE_MARK"]
    blanked = image.copy()
    ImageDraw.Draw(blanked).rectangle(
        [box[0] - 3, box[1] - 3, box[2] + 3, box[3] + 3], fill=(255, 255, 255)
    )
    symbols = {h.symbol for h in find(blanked)}
    assert "CE_MARK" not in symbols and {"LOT", "DO_NOT_REUSE", "STERILE_EO"} <= symbols


def test_templates_are_deterministic_and_have_ink() -> None:
    a, b = template("LOT", 30), template("LOT", 30)
    assert (a == b).all() and a.max() > 0.5 and a.shape[0] >= 30
